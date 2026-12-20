"""Aggregate the synthetic transcript and checked assistant metadata once per turn."""

import json
import sys
from collections import Counter
from math import ceil
from pathlib import Path
from statistics import median


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def summarize(rows, metadata, workload="holdout78.psv"):
    cases = Path(__file__).with_name(workload).read_text().splitlines()
    expected = [
        (i, n, q)
        for i, line in enumerate(cases, 1)
        for n, q in enumerate(line.split("|")[2:], 1)
    ]
    if [(r["case"], r["turn"], r["q"]) for r in rows] != expected:
        raise ValueError("Unexpected or incomplete case sequence")
    streams = {"all": [], "inference": [], "no_inference": []}
    counts = Counter()
    for row, batch in zip(rows, metadata, strict=True):
        labels = [msg.get("generation") for msg in row["messages"]]
        if not batch or labels != [record.get("generation") for record in batch]:
            raise ValueError("Mismatched message provenance")
        m = batch[0]
        counts["assistant_messages"] += len(batch)
        counts["classification"] += bool(m["classification"])
        counts["retrieval"] += bool(m["retrieval"])
        counts["cited_turns"] += bool(m.get("sections"))
        streams["all"].append(row["seconds"])
        streams["inference" if m["ollama"] else "no_inference"].append(row["seconds"])
        if m["ollama"]:
            if "ollama" in labels:
                counts["accepted"] += 1
                if m.get("exact_supports") and m.get("exact_supports") == m.get(
                    "drafted_sections"
                ):
                    counts["exact"] += 1
                elif "validation_ms" in m:
                    counts["verified_paraphrase"] += 1
                else:
                    counts["other_accepted"] += 1
            else:
                counts["fallback_" + str(labels[-1])] += 1
    for name, values in streams.items():
        if values:
            counts[name] = {
                "n": len(values),
                "median": median(values),
                "p95": sorted(values)[ceil(0.95 * len(values)) - 1],
                "maximum": max(values),
            }
    return dict(counts)


if __name__ == "__main__":
    print(json.dumps(summarize(load(sys.argv[1]), load(sys.argv[2])), indent=2))
