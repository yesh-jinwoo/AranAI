"""Prepare pinned, bounded public extracts without retaining raw text files."""
import csv
from collections import Counter
from datetime import date
from difflib import SequenceMatcher
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from urllib.request import urlopen

import pandas as pd
from app.agent.privacy import sanitize
from app.ml.classifier import LABELS
from app.ml.features import normalize
from ml.train import ROOT as LEGACY

ROOT = Path(__file__).resolve().parent
BANK = "https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/test.csv"
CLINC = "https://raw.githubusercontent.com/clinc/oos-eval/828f8093932c8fe6ca7936c3d2e52903b1c523de/data/data_full.json"
HASHES = {BANK: "d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d",
          CLINC: "36923c3705a59e08fe9c3883d8bc2dd966ef93e22cb78ac41171782a698d56e0"}
FINANCE = {"card_payment_not_recognised", "direct_debit_payment_not_recognised", "cash_withdrawal_not_recognised"}
BENIGN = {"card_arrival", "card_about_to_expire", "cancel_transfer", "exchange_rate", "card_payment_fee_charged"}
CLINC_INTENTS = {"weather", "restaurant_reservation", "calendar", "exchange_rate", "balance", "book_flight",
                 "alarm", "bill_due", "cook_time", "change_language", "meaning_of_life", "traffic"}
PII = re.compile(r"@|https?://|\b\d{4,}\b|\+\d")
FIELDS = ["case_id", "split", "language", "label", "text", "source"]


def download(url):
    with urlopen(url, timeout=30) as response:
        data = response.read(5_000_001)
    if sha256(data).hexdigest() != HASHES[url]:
        raise ValueError("Unexpected public file checksum")
    return data.decode("utf-8")


def public_rows():
    files = {}
    rows = []
    for name, url, license_id in [("clinc", CLINC, "CC-BY-3.0"), ("banking77", BANK, "CC-BY-4.0")]:
        raw = download(url)
        if name == "clinc":
            data = json.loads(raw)
            original = sum(map(len, data.values()))
            inputs = data["train"]
            allowed = CLINC_INTENTS
            split = "train"
        else:
            reader = csv.DictReader(StringIO(raw))
            assert reader.fieldnames == ["text", "category"]
            inputs = [(r["text"], r["category"]) for r in reader]
            original = len(inputs)
            allowed = FINANCE | BENIGN
            split = "external"
        selected = Counter()
        for i, (text, intent) in enumerate(inputs):
            if intent not in allowed or selected[intent] >= 10 or PII.search(text) or sanitize(text)[1]:
                continue
            selected[intent] += 1
            rows.append([f"{name}-{intent}-{i}", split, "en",
                         "financial_fraud" if intent in FINANCE else "clarify", text, name])
        files[name] = dict(url=url, revision=url.split('/')[5], licence=license_id,
                           original=original, download_date=date.today().isoformat(), sha256=HASHES[url],
                           origin="public annotated benchmark; individual examples are not verified victim reports")
    return pd.DataFrame(rows, columns=FIELDS), files


def legacy_language(text):
    # Existing corpus contains English and Romanized Tamil. For distribution only.
    return "tanglish" if re.search(r"\b(en|la|nu|naan|enna|enakku|y[a]+ro|panni|pann\w+|vandh\w+|kaasu|tamil|maath\w+|kekk\w+|irukk\w+|poiduchu|aayi\w+|kudukkala|vaang\w+|panra\w*)\b", text, re.I) else "en"


def validate(rows):
    """Stable first occurrence wins; fail closed on a conflicting label or reused case ID."""
    if set(rows.columns) != set(FIELDS) or rows.case_id.duplicated().any():
        raise ValueError("Schema or case ID conflict")
    kept, seen, reasons = [], {}, Counter()
    for row in rows.itertuples(index=False):
        if row.label not in (*LABELS, "clarify") or row.split not in {"train", "validation", "test", "external", "historical"}:
            raise ValueError("Invalid label or split")
        if not isinstance(row.text, str) or not row.text.strip():
            reasons["empty"] += 1
            continue
        clean, _ = sanitize(row.text)
        key = normalize(clean)
        duplicate = False
        for earlier, label in seen.items():
            if key != earlier:
                matcher = SequenceMatcher(None, key, earlier, autojunk=False)
                if matcher.quick_ratio() < .85 or matcher.ratio() < .85:
                    continue
            if label != row.label:
                raise ValueError(f"Conflicting duplicate involving {row.case_id}")
            reasons["duplicate"] += 1
            duplicate = True
            break
        if not duplicate:
            seen[key] = row.label
            kept.append(row._replace(text=clean))
    return pd.DataFrame(kept, columns=rows.columns), dict(reasons)


def prepare():
    external, files = public_rows()
    frames = []
    for name in ["incidents", "clarify", "cases", "probes"]:
        legacy = name in {"incidents", "clarify"}
        path = (LEGACY / "data" if legacy else ROOT) / (name + ".tsv")
        data = pd.read_csv(path, sep="\t")
        if legacy:
            data["language"] = data.text.map(legacy_language)
            data["split"] = data.split.replace({"test": "historical", "pilot": "historical"})
        if name == "clarify":
            data["case_id"] = [f"old-probe-{n}" for n in range(len(data))]
            data["label"] = "clarify"
        data["source"] = name
        files[name] = dict(url=path.relative_to(LEGACY).as_posix(), licence="Project-authored; no separate redistribution licence",
                           origin="AI-authored synthetic", revision="prototype-1" if legacy else "experiment-4.1",
                           download_date=None, original=len(data), sha256=sha256(path.read_bytes()).hexdigest())
        frames.append(data[FIELDS])
    prepared, reasons = validate(pd.concat([*frames, external], ignore_index=True))
    for name, file in files.items():
        subset = prepared[prepared.source == name]
        file.update(accepted=len(subset), rejected=file["original"] - len(subset),
                    languages=subset.language.value_counts().to_dict(), labels=subset.label.value_counts().to_dict())
    path = ROOT / "prepared.tsv"
    prepared.to_csv(path, sep="\t", index=False)
    manifest = dict(dataset_version="experiment-4.1", files=files, cleaning_exclusions=reasons,
                    sha256=sha256(path.read_bytes()).hexdigest(), splits=prepared.split.value_counts().to_dict())
    (ROOT / "dataset.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    prepare()
