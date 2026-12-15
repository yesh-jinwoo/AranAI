"""Offline synthetic intent evaluation. Run from backend with python -m checks.intent72."""

import sys
from collections import Counter
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns

from sklearn.metrics import precision_recall_fscore_support

from app.agent.contracts import AnswerStatus, Context, Fact
from app.agent.objective import OPERATIONS, G, recognize
from app.agent.privacy import sanitize

# Synthetic preceding messages and their authorized, materialized context.
HISTORY = {
    "-": "",
    "loss": "I lost INR 5000 to a payment scam.",
    "account": "My Instagram profile was taken over.",
    "portal": "How do I file? / Assistant cited the complaint portal and checklist.",
    "report": "I have an incident draft open for review.",
    "two": "My transaction was ₹8000 but my loss was ₹3000.",
    "events": "Gmail was accessed Monday and Instagram Tuesday.",
}


def context(key):
    ctx = Context()

    def put(k, v):
        ctx.facts[k] = Fact(v, AnswerStatus.PROVIDED, "synthetic")

    if key == "portal":
        ctx.last_topics = ["report", "evidence", "submit"]
    elif key not in {"-", "report"}:
        put("description", HISTORY[key])
        ctx.pending_question = "category"
        if key in {"two", "loss"}:
            ctx.category = "financial_fraud"
            put(
                "financialLoss",
                {"amount": 5000 if key == "loss" else 3000, "currency": "INR"},
            )
        if key == "account":
            ctx.category = "social_media_hacking"
            put("platform", "Instagram")
    return ctx


def samples(dev, path=None):
    seen = set()
    for n, line in enumerate(
        (path or Path(__file__).with_suffix(".psv")).read_text().splitlines(), 1
    ):
        key, labels, *questions = line.split("|")
        assert len(questions) == 3
        clarify = labels.endswith("!")
        expected = list(map(G, labels.strip("!").split(",")))
        for lang, q in zip(["English", "Tamil", "Tanglish"], questions):
            assert q not in seen, q
            seen.add(q)
            if path is None and (n <= 20) != dev:
                continue
            clean = sanitize(q)[0]
            ctx = context(key)
            start = perf_counter_ns()
            goal = recognize(clean, ctx, previous=key == "portal")
            elapsed = (perf_counter_ns() - start) / 1e6
            yield (
                n,
                lang,
                key,
                expected,
                [goal.primary, *goal.secondary],
                clarify,
                bool(goal.ambiguity),
                elapsed,
            )


def multilabel(rows, start):
    true = predicted = hits = 0
    for _, _, _, e, p, *_ in rows:
        true += len(e[start:])
        predicted += len(p[start:])
        hits += len(set(e[start:]) & set(p[start:]))
    return f"precision {hits}/{predicted}, recall {hits}/{true}, micro F1 {2 * hits / max(1, true + predicted):.3f}"


def rate(rows, test):
    n = sum(bool(test(r)) for r in rows)
    return f"{n}/{len(rows)} ({n / max(1, len(rows)):.1%})"


def evaluate(dev, path=None):
    rows = list(samples(dev, path))
    print("# ARAN AI intent evaluation\n")
    print(
        "Development" if dev else "Fresh" if path else "Historical",
        "results. Each row is a distinct synthetic turn. Recognition only, after filtering.",
    )
    y, p = ([str(r[i][0]) for r in rows] for i in (3, 4))
    matrix = Counter(zip(y, p))
    labels = sorted(set(y + p))
    print("\n|Slice|Primary accuracy|Macro P|Macro R|Macro F1|\n|---|---|---|---|---|")
    for name in ["All", "English", "Tamil", "Tanglish", "Context"]:
        group = [
            r
            for r in rows
            if name == "All" or r[1] == name or name == "Context" and r[2] != "-"
        ]
        metrics = precision_recall_fscore_support(
            *[[r[i][0].value for r in group] for i in (3, 4)],
            average="macro",
            zero_division=0,
        )
        print(
            f"|{name}|{rate(group, lambda r: r[3][0] == r[4][0])}|",
            *(f"{x:.3f}|" for x in metrics[:3]),
        )
    print("\nSecondary only across all turns", multilabel(rows, 1))
    print("\nAll labels across all turns", multilabel(rows, 0))
    print(
        "\nMulti-intent turns only", multilabel([r for r in rows if len(r[3]) > 1], 0)
    )
    print(
        "\nCorrect goal and clarification on ambiguous turns",
        rate([r for r in rows if r[5]], lambda r: r[6] and r[3][0] == r[4][0]),
    )
    print(
        "\nAppropriate clarification among clarification proposals",
        rate([r for r in rows if r[6]], lambda r: r[5]),
    )
    print(
        "\nIncorrect operation proposals among all turns",
        rate(rows, lambda r: bool(OPERATIONS.intersection(r[4]) - set(r[3]))),
    )
    print(
        "\nIncorrect boundary on contextual in-domain turns",
        rate(
            [r for r in rows if r[2] != "-" and r[3][0] != G.OUTSIDE],
            lambda r: r[4][0] == G.OUTSIDE,
        ),
    )
    times = [r[-1] for r in rows]
    print(
        f"\nRecognition milliseconds including cold first call, excluding DB, sanitization and generation. Median {median(times):.3f}, p95 {quantiles(times, n=100, method='inclusive')[94]:.3f}. Additional intent LLM calls 0/{len(rows)}."
    )
    print(
        "\n## Sparse confusion matrix\n\nRows are expected primary goals. Omitted predicted cells are zero. Macro averages include the union of observed and predicted classes with undefined scores set to zero.\n"
    )
    print("|Goal|N|P|R|F1|Predictions with counts|\n|---|---|---|---|---|---|")
    for label, *metrics in zip(
        labels, *precision_recall_fscore_support(y, p, labels=labels, zero_division=0)
    ):
        print(
            f"|{label}|{metrics[-1]}|",
            *(f"{m:.3f}|" for m in metrics[:3]),
            ", ".join(f"{k} {matrix[label, k]}" for k in labels if matrix[label, k]),
            "|",
        )
    print("\n## Label errors by source line\n")
    for n, lang, key, e, a, *_ in rows:
        if e != a:
            print(f"- {n} {lang} ({key}) expected {', '.join(e)}, got {', '.join(a)}")


if __name__ == "__main__":
    evaluate("--dev" in sys.argv)
