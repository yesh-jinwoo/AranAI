"""Build Phase 4.2 corpus: keep Phase 4.1 test and external splits 100% frozen."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from app.agent.privacy import sanitize
from ml.phase41.optimization.data import COLUMNS, Overlap, ROOT as OPT_ROOT
from ml.phase41.prepare import PII

ROOT = Path(__file__).resolve().parent


def build():
    base_path = OPT_ROOT / "partitions.tsv"
    base_manifest = json.loads((OPT_ROOT / "manifest.json").read_text())
    if sha256(base_path.read_bytes()).hexdigest() != base_manifest["sha256"]:
        raise ValueError("Phase 4.1 optimization partitions checksum mismatch")

    base = pd.read_csv(base_path, sep="\t")
    # Screen against all existing rows (including frozen test and external) to prevent leakage.
    known = Overlap(base.text)
    extra = pd.read_csv(ROOT / "cases.tsv", sep="\t")

    accepted = []
    rejected = Counter()
    for i, row in enumerate(extra.itertuples()):
        text = str(row.text).strip()
        if not text or sanitize(text)[1] or PII.search(text):
            rejected["privacy_or_empty"] += 1
            continue
        if known.contains(text):
            rejected["overlap"] += 1
            continue
        known.add(text)
        accepted.append([f"p42-{i}", row.split, row.language, row.label, text, "phase42-authored"])

    all_rows = pd.concat([base, pd.DataFrame(accepted, columns=COLUMNS)], ignore_index=True)
    out_path = ROOT / "partitions.tsv"
    all_rows.to_csv(out_path, sep="\t", index=False)

    manifest = {
        "sha256": sha256(out_path.read_bytes()).hexdigest(),
        "base_partitions_sha256": base_manifest["sha256"],
        "added_rows": len(accepted),
        "rejected": dict(rejected),
        "splits": all_rows.groupby(["split", "source"]).size().rename("count").reset_index().to_dict("records"),
        "languages": all_rows.language.value_counts().to_dict(),
        "labels": all_rows.label.value_counts().to_dict(),
    }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Built {out_path} with {len(all_rows)} rows (+{len(accepted)} added, rejected={dict(rejected)})")


if __name__ == "__main__":
    build()
