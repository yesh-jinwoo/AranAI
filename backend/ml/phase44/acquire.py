"""Acquire permitted external datasets (CFPB MIT via HF datasets-server + CLINC150 CC BY 3.0)."""
from hashlib import sha256
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request

import pandas as pd

from app.agent.privacy import sanitize
from ml.phase41.optimization.data import fetch
from ml.phase41.prepare import CLINC, PII

ROOT = Path(__file__).resolve().parent
BASE_HF = "https://datasets-server.huggingface.co"
CRIME_TERMS = re.compile(
    r"\b(?:stolen|fraud|fraudulent|unauthori[sz]ed|hack\w*|phish\w*|scam\w*|theft|blackmail\w*|extort\w*)\b",
    re.I,
)


def hf_get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "ARAN-AI-Research/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if attempt == 2:
                raise


def clean_cfpb_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def fetch_cfpb_rows(limit: int, offset_start: int = 0) -> list[tuple[int, dict]]:
    rows = []
    for offset in range(offset_start, offset_start + limit, 100):
        length = min(100, offset_start + limit - offset)
        url = f"{BASE_HF}/rows?dataset=milesbutler%2Fconsumer_complaints&config=default&split=train&offset={offset}&length={length}"
        data = hf_get(url)
        batch = data.get("rows", [])
        if not batch:
            break
        for item in batch:
            rows.append((item["row_idx"], item["row"]))
    return rows


def fetch_cfpb_search(query: str, limit: int) -> list[dict]:
    rows = []
    q = urllib.parse.quote(query)
    for offset in range(0, limit, 100):
        length = min(100, limit - offset)
        url = f"{BASE_HF}/search?dataset=milesbutler%2Fconsumer_complaints&config=default&split=train&query={q}&offset={offset}&length={length}"
        data = hf_get(url)
        batch = data.get("rows", [])
        if not batch:
            break
        for item in batch:
            rows.append((item["row_idx"], item["row"]))
    return rows


def acquire():
    records = []
    seen_ids = set()

    def add_record(case_id: str, label: str, text: str, source: str, lic: str):
        if case_id in seen_ids:
            return
        text = clean_cfpb_text(text)
        if len(text) < 25 or len(text) > 1500:
            return
        if sanitize(text)[1] or PII.search(text):
            return
        seen_ids.add(case_id)
        records.append([case_id, "en", label, text, source, lic])

    # 1. CFPB Fraud or scam -> financial_fraud (via fast search)
    fraud_rows = fetch_cfpb_search('"Fraud or scam"', 500) + fetch_cfpb_search('"unauthorized transaction"', 500)
    for idx, row in fraud_rows:
        txt = row.get("Consumer Complaint") or ""
        issue = str(row.get("Issue") or "")
        if "fraud" in issue.lower() or re.search(r"\b(scam|fraud|unauthori[sz]ed|tricked|deceived|stolen)\b", txt, re.I):
            add_record(f"cfpb-fraud-{idx}", "financial_fraud", txt, "milesbutler/consumer_complaints", "MIT")

    # 2. CFPB Identity theft -> identity_theft
    id_rows = fetch_cfpb_search('"victim of identity theft"', 500)
    for idx, row in id_rows:
        txt = row.get("Consumer Complaint") or ""
        if re.search(r"\b(identity theft|in my name|without my knowledge|opened an account)\b", txt, re.I):
            add_record(f"cfpb-id-{idx}", "identity_theft", txt, "milesbutler/consumer_complaints", "MIT")

    # 3. CFPB Phishing -> phishing
    phish_rows = fetch_cfpb_search('"phishing"', 200)
    for idx, row in phish_rows:
        txt = row.get("Consumer Complaint") or ""
        if re.search(r"\b(phishing|fake email|spoofed|fraudulent email|verification link)\b", txt, re.I):
            add_record(f"cfpb-phish-{idx}", "phishing", txt, "milesbutler/consumer_complaints", "MIT")

    # 4. CFPB Routine non-fraud banking complaints -> clarify (via fast /rows slice)
    routine_rows = fetch_cfpb_rows(1500, offset_start=0)
    routine_count = 0
    for idx, row in routine_rows:
        if routine_count >= 500:
            break
        txt = row.get("Consumer Complaint") or ""
        issue = str(row.get("Issue") or "")
        if not CRIME_TERMS.search(txt) and not CRIME_TERMS.search(issue):
            add_record(f"cfpb-routine-{idx}", "clarify", txt, "milesbutler/consumer_complaints", "MIT")
            routine_count += 1

    # 5. CLINC150 (CC BY 3.0) -> clarify (up to 1,500 routine queries)
    upstream = json.loads(fetch(CLINC))
    clinc_rows = list(enumerate(upstream["train"]))
    clinc_rows.sort(key=lambda pair: sha256(f"aran-p44-clinc:{pair[0]}".encode()).digest())
    clinc_count = 0
    for idx, (txt, intent) in clinc_rows:
        if clinc_count >= 1500:
            break
        if CRIME_TERMS.search(txt) or sanitize(txt)[1] or PII.search(txt):
            continue
        cid = f"clinc-p44-{intent}-{idx}"
        if cid not in seen_ids:
            seen_ids.add(cid)
            records.append([cid, "en", "clarify", txt.strip(), "clinc/oos-eval", "CC-BY-3.0"])
            clinc_count += 1

    df = pd.DataFrame(records, columns=["case_id", "language", "label", "text", "source", "license"])
    out_path = ROOT / "acquired.tsv"
    df.to_csv(out_path, sep="\t", index=False)

    meta = {
        "sha256": sha256(out_path.read_bytes()).hexdigest(),
        "total_rows": len(df),
        "by_source_label": df.groupby(["source", "license", "label"]).size().rename("count").reset_index().to_dict("records"),
    }
    (ROOT / "acquired_manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(f"Acquired {len(df)} rows into {out_path}")
    print(df.groupby(["source", "label"]).size())


if __name__ == "__main__":
    acquire()
