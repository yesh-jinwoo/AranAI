"""Build frozen partitions. Previously viewed evaluation rows are diagnostics only."""
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess

import pandas as pd
from app.agent.privacy import sanitize
from app.ml.features import normalize
from ml.phase41.prepare import BANK, BENIGN, CLINC, FINANCE, HASHES, PII, ROOT as PREVIOUS

ROOT = Path(__file__).resolve().parent
BANK_TRAIN = BANK.replace("test.csv", "train.csv")
CHECKSUMS = {**HASHES, BANK_TRAIN: "b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b"}
REMOVE = {
    "fake_website-09": "Delayed clothing delivery alone gives no evidence of a bogus seller.",
    "financial_fraud-08": "A balance falling after a QR payment does not establish deception.",
    "email_hacking-06": "Read/deleted mail lacks attribution to an unauthorized person.",
    "phishing-07": "A QR sign-in page by itself does not establish a lure.",
}
INTENTS = {"international_fees", "new_card", "replacement_card_duration", "expiration_date", "credit_limit",
           "interest_rate", "order_status", "min_payment", "rewards_balance", "order_checks", "damaged_card"}
COLUMNS = ["case_id", "split", "language", "label", "text", "source"]


def fetch(url):
    data = subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--location",
                                    "--max-time", "60", url])
    if sha256(data).hexdigest() != CHECKSUMS[url]:
        raise ValueError("Pinned source changed")
    return data


def canonical(text):
    return " ".join(re.findall(r"[^\W_]+", normalize(text))) if text.isascii() else normalize(text)


class Overlap:
    """Block normalized duplicates, rearrangements and very similar strings."""
    def __init__(self, texts):
        self.rows = []
        self.keys = set()
        for text in texts:
            self.add(text)

    def add(self, text):
        key = canonical(text)
        self.keys.add(tuple(sorted(key.split())))
        self.rows.append((key, Counter(key)))

    def contains(self, text):
        key = canonical(text)
        if tuple(sorted(key.split())) in self.keys:
            return True
        chars = Counter(key)
        for other, hist in self.rows:
            total = len(key) + len(other)
            if 2 * min(len(key), len(other)) < .85 * total:
                continue
            if 2 * sum(min(n, hist[c]) for c, n in chars.items()) < .85 * total:
                continue
            if SequenceMatcher(None, key, other, autojunk=False).ratio() >= .85:
                return True
        return False


def build():
    baseline_path = PREVIOUS / "prepared.tsv"
    if sha256(baseline_path.read_bytes()).hexdigest() != json.loads((PREVIOUS/"dataset.json").read_text())["sha256"]:
        raise ValueError("Baseline data changed")
    old = pd.read_csv(baseline_path, sep="\t")
    known = Overlap(old.text)
    dev = old[old.split.isin(["train", "validation"]) & ~old.case_id.isin(REMOVE)].copy()
    # Cap easy assistant intents to avoid swamping incident-adjacent negatives.
    easy = dev[(dev.source == "clinc") & ~dev.case_id.str.contains("balance|bill_due|exchange_rate")]
    retained = easy.groupby(easy.case_id.str.rsplit("-", n=1).str[0], sort=False).head(3)
    dev = dev.drop(easy.index.difference(retained.index))
    new = []
    rejected = Counter()
    def accept(case_id, split, lang, label, text, source):
        if not text.strip() or sanitize(text)[1] or PII.search(text):
            rejected[source+" privacy/empty"] += 1
            return False
        if known.contains(text):
            rejected[source+" overlap"] += 1
            return False
        known.add(text)
        new.append([case_id, split, lang, label, text, source])
        return True
    support = pd.read_csv(ROOT / "support.tsv", sep="\t")
    for i, row in enumerate(support.itertuples()):
        lang = "ta" if re.search("[\u0b80-\u0bff]", row.text) else "tanglish" if row.text.startswith(("Card request","Naan","En mail","Order correct")) else "en"
        accept(f"support-{i}", row.split, lang, "clarify", row.text, "support")
    upstream = json.loads(fetch(CLINC))
    for split, part, limit in [("train", "train", 16), ("validation", "val", 4)]:
        count = Counter()
        for i, (text, intent) in enumerate(upstream[part]):
            if intent in INTENTS and count[intent] < limit:
                if accept(f"clinc-{part}-{intent}-{i}", split, "en", "clarify", text, "clinc-finance"):
                    count[intent] += 1

    for i, row in enumerate(pd.read_csv(ROOT / "holdout.tsv", sep="\t").itertuples()):
        if not accept(f"fresh-{i}", "test", row.language, row.label, row.text, "fresh"):
            raise ValueError(f"Fresh case failed integrity review: {i}")
    bank = pd.read_csv(BytesIO(fetch(BANK_TRAIN)))
    assert list(bank.columns) == ["text","category"]
    # Sample across upstream order, independently of both systems' outputs.
    selection = Counter()
    for i in sorted(bank.index, key=lambda i: sha256(f"aran-opt-41:{i}".encode()).digest()):
        intent = bank.at[i,"category"]
        if intent in BENIGN | FINANCE and selection[intent] < 32:
            if accept(f"bank-train-{intent}-{i}", "external", "en",
                      "financial_fraud" if intent in FINANCE else "clarify", bank.at[i,"text"], "bank-fresh"):
                selection[intent] += 1
    all_rows = pd.concat([dev, pd.DataFrame(new, columns=COLUMNS)], ignore_index=True)
    mixed = ((all_rows.source == "clinc-finance") &
             all_rows.text.str.contains(r"\b(?:stolen|fraud|fraudulent|unauthori[sz]ed)\b", case=False))
    mixed_ids = all_rows.loc[mixed, "case_id"].tolist()
    all_rows = all_rows[~mixed].copy()
    # Reconcile the earlier public extracts with original upstream rows. Do not
    # expose raw queries or count a source as training merely because it was fetched.
    original_bank = pd.read_csv(BytesIO(fetch(BANK)))
    for row in old[old.source.isin(["clinc","banking77"])].itertuples():
        index = int(row.case_id.rsplit("-", 1)[1])
        original = (upstream["train"][index][0] if row.source == "clinc"
                    else original_bank.at[index, "text"])
        if row.text != original:
            raise ValueError(f"Upstream row mismatch at {row.case_id}")
    path = ROOT / "partitions.tsv"
    all_rows.to_csv(path, sep="\t", index=False)
    manifest = dict(sha256=sha256(path.read_bytes()).hexdigest(), sources=CHECKSUMS,
                    baseline_rows=len(old), retired=int((~old.split.isin(["train","validation"])).sum()),
                    exclusions=REMOVE, easy_negatives_removed=len(easy)-len(retained),
                    mixed_intent_exclusions=mixed_ids, filtered=dict(rejected), external_intents=dict(selection),
                    splits=all_rows.groupby(["split","source"]).size().rename("count").reset_index().to_dict("records"),
                    languages=all_rows.language.value_counts().to_dict(), labels=all_rows.label.value_counts().to_dict())
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


if __name__ == "__main__":
    build()
