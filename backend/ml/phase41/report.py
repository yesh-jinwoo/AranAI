"""Render the evidence that supports the candidate decision from comparison.json."""
import json
from ml.phase41.prepare import ROOT


def render(report):
    lines = ["# Phase 4.1 model comparison", "",
             "The final incident set contains 48 independently held-out synthetic texts, six per family. "
             "The eight separate synthetic clarification probes and 80 source-held-out banking queries measure rejection. "
             "All project samples share an authoring process.", "",
             "| Validation candidate | CV macro-F1 | Accuracy | Macro P | Macro R | Macro-F1 | Weighted F1 | Threshold |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, entry in report["candidates"].items():
        m = entry["validation"]
        macro = m["classes"]["macro avg"]
        values = [entry["config"]["cv_macro_f1"], m["accuracy"], macro["precision"], macro["recall"],
                  macro["f1-score"], m["classes"]["weighted avg"]["f1-score"], entry["threshold"]]
        lines.append(f"| {name} | " + " | ".join(f"{v:.3f}" for v in values) + " |")
    lines += ["", f"**Validation winner: {report['winner']}.** Selection maximizes macro-F1 with log loss as the tie-breaker. "
              "Every candidate selected combined word and character features.", "",
              "| Final synthetic cases | Accuracy | Macro P | Macro R | Macro-F1 | Weighted F1 | Brier | Log loss | Median / p95 ms¹ |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, m in report["evaluation"].items():
        macro = m["classes"]["macro avg"]
        values = [m["accuracy"], macro["precision"], macro["recall"], macro["f1-score"],
                  m["classes"]["weighted avg"]["f1-score"], m["brier"], m["log_loss"]]
        lines.append(f"| {name} | " + " | ".join(f"{v:.3f}" for v in values) +
                     f" | {m['median_ms']:.2f} / {m['p95_ms']:.2f} |")
    lines += ["", "¹ Single-case family prediction, including text transformation and sigmoid calibration. "
              "Timing excludes the binary scope check, HTTP and storage.", "",
              "## Independent operating-point results", "",
              "| System and sample | Correct suggestions | Wrong family | Abstained incidents | Admitted probes / total |",
              "|---|---:|---:|---:|---:|"]
    for name, m in report["evaluation"].items():
        for group in ["decisions", "banking77"]:
            s = m[group]
            lines.append(f"| {name}, {group} | {s['correct']} | {s['wrong']} | {s['abstained']} | {s['false_accept']} / {s['probes']} |")
    lines += ["", "## Candidate confusion matrix", "", "Rows are actual families. Columns are top predictions before abstention.", "",
              "| Actual | Email | Shop | Financial | Identity | Harassment | Other | Phishing | Social | Precision | Recall | F1 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    m = report["evaluation"]["challenger"]
    for label, row in zip(report["labels"], m["matrix"]):
        c = m["classes"][label]
        lines.append(f"| {label} | " + " | ".join(map(str, row)) + f" | {c['precision']:.3f} | {c['recall']:.3f} | {c['f1-score']:.3f} |")
    lines += ["", "## Language checks", "",
              "| System | Language | Incident cases | Forced accuracy | Correct suggestions |",
              "|---|---|---:|---:|---:|"]
    for name, m in report["evaluation"].items():
        for lang, v in m["by_language"].items():
            lines.append(f"| {name} | {lang} | {v['incidents']} | {v['forced_accuracy']:.3f} | {v['decisions']['correct']} |")
    lines += ["", "The release rule requires a macro-F1 gain of at least 0.03, no loss of recall in any family, "
              "more correct suggestions, and no increase in wrong or out-of-scope suggestions on either final set. "
              "The external check also requires at least as many correct financial-family suggestions.", "",
              f"**Promotion eligible: {report['eligible']}.**", "",
              "| Standalone candidate bundle | Bytes | SHA-256 |", "|---|---:|---|"]
    for entry in report["candidates"].values():
        lines.append(f"| {entry['artifact']} | {entry['bytes']} | `{entry['sha256']}` |")
    lines += ["", "The [machine-readable comparison](comparison.json) includes both confusion matrices, each validation matrix, "
              "per-class scores and the coverage/error counts for every threshold. The [chart](comparison.png) shows the "
              "selected operating point. Treat both final sets as seen in future model development.", ""]
    (ROOT / "results/REPORT.md").write_text("\n".join(lines))


if __name__ == "__main__":
    render(json.loads((ROOT / "results/comparison.json").read_text()))
