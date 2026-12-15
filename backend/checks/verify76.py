"""Read synthetic Chrome JSONL from the two generation76 checks. Fail closed."""

import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path


def verify(paths):
    rows = [
        json.loads(line)
        for path in paths
        for line in Path(path).read_text().splitlines()
    ]
    expected = Counter(
        single=3, overlapA=1, overlapB=1, tamil=1, tanglish=1, checklist=1, status=1
    )
    if Counter(row[0] for row in rows) != expected:
        raise ValueError("Incomplete or duplicate benchmark cases")
    failures = []
    for case, question, answer, generation, _, seconds in rows:
        body = answer.lower()
        if case == "tamil":
            terms = ["ஒப்புகை", "நிலை", "[ncrp]"]
        elif case == "tanglish":
            terms = ["acknowledgement", "status", "paar", "[ncrp]"]
        elif "file a complaint" in question:
            terms = ["official", "[ncrp]", "[checklist]", "submit", "yourself"]
        elif re.search("evidence|documents", question):
            terms = [
                "date",
                "amount",
                "reference",
                "only",
                "official",
                "leave unknown facts unspecified",
                "[checklist]",
            ]
        else:
            terms = ["acknowledgement", "status", "[ncrp]"]
        links = re.findall(r"https?://\S+", answer)
        if (
            generation != "ollama"
            or seconds <= 0
            or not links
            or any(
                not re.match(r"^https://(?:www\.)?cybercrime\.gov\.in/", u)
                for u in links
            )
            or not all(term in body for term in terms)
            or "specify missing details" in body
        ):
            failures.append((case, generation))
    serial = [r[-1] for r in rows if r[0] == "single"]
    print("Generation labels", dict(Counter(r[3] for r in rows)))
    print("Sequential median seconds", statistics.median(serial))
    if failures:
        raise ValueError(f"Review failed cases {failures}")
    print(
        "Nine browser checks passed. Review meaning and persisted diagnostics separately."
    )


if __name__ == "__main__":
    verify(sys.argv[1:])
