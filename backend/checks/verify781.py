"""Content and non-mutation checks on synthetic browser results verified against PostgreSQL."""

import argparse
import json

from checks.holdout78_metrics import load, summarize

# Each required fragment is scoped to a specific case and user turn.
ORIGINAL = {
    (1, 2): "2050",
    (1, 3): "8450",
    (1, 4): "2050",
    (2, 2): "instagram.com/hacked/",
    (2, 3): "Instagram",
    (3, 2): "entered no information|did not report sharing",
    (4, 2): "cybercrime.gov.in",
    (4, 3): "3625",
    (5, 2): "same week|Outlook on Tuesday came first|WhatsApp on Friday|unconfirmed",
    (6, 1): "[npci]",
    (6, 2): "does not submit",
    (7, 2): "[checklist]|evidence",
    (7, 3): "does not submit|cannot check",
    (8, 1): "threatening messages",
    (8, 2): "Facebook",
    (9, 2): "Identity Theft|not yet confirmed",
    (10, 2): "cybercrime",
    (10, 3): "3180",
    (11, 2): "2350",
    (11, 3): "2350",
    (12, 1): "[whatsapp]",
    (12, 2): "esafety.gov.au|whatsapp",
    (13, 2): "PhonePe",
    (13, 3): "நேற்று|மாலை",
    (14, 1): "பதிவு செய்யவில்லை",
    (14, 2): "பதிவாகவில்லை",
    (15, 1): "[ncrp]|ஒப்புகை",
    (15, 2): "cybercrime.gov.in",
    (16, 2): "4820",
    (16, 3): "4820",
    (17, 1): "[google]",
    (17, 2): "support.google.com",
    (18, 2): "2710",
    (18, 3): "இழப்பு|2710",
    (19, 1): "[ncrp]",
    (19, 2): "புகார்|[ncrp]",
    (20, 2): "no confirmed receipt",
    (20, 3): "6310",
}
EXCLUDE = {
    (1, 3): "2050",
    (1, 4): "8450",
    (6, 1): "1930",
    (10, 2): "rice",
    (11, 3): "3250",
    (14, 2): "875",
    (16, 3): "4280",
    (17, 1): "[meta]",
    (18, 3): "Phishing",
    (20, 2): "6310",
}
VARIANTS = {
    (1, 2): "support.google.com",
    (2, 2): "entered no information|did not report sharing",
    (3, 2): "same week|Facebook on Wednesday came first|Gmail on Friday|unconfirmed",
    (4, 1): "[npci]",
    (4, 2): "does not submit",
    (5, 2): "does not submit|cannot check",
    (6, 1): "threatening messages",
    (6, 2): "Instagram",
    (7, 2): "don’t have a reliable category|misused or affected",
    (8, 2): "1970",
    (8, 3): "இழப்பு|1970",
}


def score(rows, batches, variants):
    metrics = summarize(
        rows, batches, "remediation781.psv" if variants else "holdout78.psv"
    )
    expected = VARIANTS if variants else ORIGINAL
    exclude = {(4, 1): "1930", (8, 3): "Phishing"} if variants else EXCLUDE
    revisions = {}
    errors = []
    for row, batch in zip(rows, batches, strict=True):
        case, turn = key = row["case"], row["turn"]
        body = "\n".join(m["content"] for m in row["messages"]).casefold()
        if not all(
            word.casefold() in body for word in expected.get(key, "").split("|")
        ):
            errors.append((case, turn, "missing content"))
        if (
            key in exclude and exclude[key].casefold() in body
        ) or "use 'applicable'" in body:
            errors.append((case, turn, "unexpected content"))
        intake = batch[0]["primary"] == "new" and batch[0]["classification"]
        if case == (6 if variants else 8) and turn == 1 and not intake:
            errors.append((case, turn, "lost threat intake"))
        correction = not variants and key in {(1, 2), (11, 2), (16, 2)}
        if (
            turn > 1
            and not correction
            and (
                revisions[case] != row["revision"]
                or any(m["classification"] for m in batch)
            )
        ):
            errors.append((case, turn, "read-only turn mutated or classified"))
        revisions[case] = row["revision"]
    metrics["failed_checks"] = errors
    metrics["passed_cases"] = len(revisions) - len({error[0] for error in errors})
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("responses")
    parser.add_argument("metadata")
    parser.add_argument("--variants", action="store_true")
    args = parser.parse_args()
    results = score(load(args.responses), load(args.metadata), args.variants)
    print(json.dumps(results, indent=2))
    raise SystemExit(bool(results["failed_checks"]))
