"""Check a completed synthetic Chrome JSONL run. This cannot rate prose or grounding."""

import json
import math
import statistics
import sys

from checks.evaluation78_browser import CASES

# One tuple per case, one entry per user turn. Empty entries allow variable
# classifier suggestions at intake. Each nonempty entry requires all fragments.
REQUIRED = (
    ("", "6800", "1700"),
    ("", "7102", "7102"),
    ("", "Instagram", "Instagram"),
    ("", "no confirmed receipt", "1800"),
    ("", "[google]", "support.google.com"),
    ("", "Phishing|not yet confirmed"),
    ("", "WhatsApp"),
    ("[npci]", "does not submit"),
    ("", "session|filtering"),
    ("", "[checklist]"),
    ("", "இழப்பு|2800", "காலை"),
    ("[meta]", "instagram.com/hacked/"),
    ("", "670", "670"),
    ("[ms]", "Microsoft|[ms]"),
    ("பதிவு செய்யவில்லை", "பதிவாகவில்லை"),
    ("", "5100", "PhonePe"),
    ("[meta]", "instagram.com/hacked/"),
    ("", "3620", "3620"),
    ("", "izhappu|2450", "இழப்பு|2450"),
    ("[ncrp]", "cybercrime.gov.in"),
)
FORBIDDEN = {
    (1, 2): "1700",
    (1, 3): "6800",
    (2, 3): "7210",
    (4, 2): "1800",
    (8, 1): "1930",
    (10, 2): "Specify missing details if unknown",
    (13, 3): "760",
    (14, 1): "[google]",
    (14, 2): "[google]",
    (15, 1): "1400",
    (15, 2): "1400",
    (17, 1): "[google]",
}


def verify(rows):
    durations = []
    failures = []
    stream = iter(rows)
    for case, (questions, expected) in enumerate(zip(CASES, REQUIRED, strict=True), 1):
        for index, (prompt, fragments) in enumerate(
            zip(questions, expected, strict=True), 1
        ):
            row = next(stream, None)
            if row is None or row[:2] != [case, prompt]:
                raise ValueError(
                    f"Incomplete or mismatched replay at case {case} turn {index}"
                )
            _, _, content, generation, revision, elapsed = row
            forbidden = FORBIDDEN.get((case, index))
            if (
                not content.strip()
                or not generation
                or revision < 1
                or any(
                    s.casefold() not in content.casefold() for s in fragments.split("|")
                )
                or (forbidden and forbidden.casefold() in content.casefold())
                or generation == "domain_boundary"
            ):
                failures.append((case, index))
            durations.append(elapsed)
    if next(stream, None) is not None:
        raise ValueError("Unexpected extra replay rows")
    p95 = sorted(durations)[math.ceil(len(durations) * 0.95) - 1]
    print(
        f"{len(CASES)} cases, {len(durations)} turns, median {statistics.median(durations):.4f}s, p95 {p95:.3f}s"
    )
    if failures:
        raise ValueError(f"Review case and turn pairs {failures}")
    print(
        "Expected fragments and exclusions passed. Inspect full answers and provenance separately."
    )


if __name__ == "__main__":
    verify(json.loads(line) for line in sys.stdin if line.strip())
