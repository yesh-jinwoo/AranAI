# Phase 4.1 model comparison

The final incident set contains 48 independently held-out synthetic texts, six per family. The eight separate synthetic clarification probes and 80 source-held-out banking queries measure rejection. All project samples share an authoring process.

| Validation candidate | CV macro-F1 | Accuracy | Macro P | Macro R | Macro-F1 | Weighted F1 | Threshold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.498 | 0.893 | 0.905 | 0.893 | 0.890 | 0.890 | 0.550 |
| Multinomial NB | 0.495 | 0.857 | 0.861 | 0.857 | 0.854 | 0.854 | 0.600 |
| Linear SVM | 0.524 | 0.893 | 0.907 | 0.893 | 0.892 | 0.892 | 0.550 |

**Validation winner: Linear SVM.** Selection maximizes macro-F1 with log loss as the tie-breaker. Every candidate selected combined word and character features.

| Final synthetic cases | Accuracy | Macro P | Macro R | Macro-F1 | Weighted F1 | Brier | Log loss | Median / p95 ms¹ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| prototype-1 | 0.646 | 0.828 | 0.646 | 0.698 | 0.698 | 0.492 | 1.158 | 1.20 / 1.47 |
| challenger | 0.875 | 0.899 | 0.875 | 0.876 | 0.876 | 0.293 | 0.665 | 1.35 / 1.74 |

¹ Single-case family prediction, including text transformation and sigmoid calibration. Timing excludes the binary scope check, HTTP and storage.

## Independent operating-point results

| System and sample | Correct suggestions | Wrong family | Abstained incidents | Admitted probes / total |
|---|---:|---:|---:|---:|
| prototype-1, decisions | 7 | 0 | 41 | 0 / 8 |
| prototype-1, banking77 | 0 | 0 | 30 | 2 / 50 |
| challenger, decisions | 32 | 0 | 16 | 1 / 8 |
| challenger, banking77 | 12 | 0 | 18 | 11 / 50 |

## Candidate confusion matrix

Rows are actual families. Columns are top predictions before abstention.

| Actual | Email | Shop | Financial | Identity | Harassment | Other | Phishing | Social | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| email_hacking | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1.000 | 0.833 | 0.909 |
| fake_website | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0.857 | 1.000 | 0.923 |
| financial_fraud | 0 | 1 | 4 | 0 | 0 | 0 | 0 | 1 | 0.667 | 0.667 | 0.667 |
| identity_theft | 0 | 0 | 2 | 4 | 0 | 0 | 0 | 0 | 1.000 | 0.667 | 0.800 |
| online_harassment | 0 | 0 | 0 | 0 | 5 | 0 | 0 | 1 | 1.000 | 0.833 | 0.909 |
| other | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| phishing | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 1.000 | 1.000 | 1.000 |
| social_media_hacking | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 0.667 | 1.000 | 0.800 |

## Language checks

| System | Language | Incident cases | Forced accuracy | Correct suggestions |
|---|---|---:|---:|---:|
| prototype-1 | en | 16 | 0.875 | 4 |
| prototype-1 | ta | 16 | 0.125 | 0 |
| prototype-1 | tanglish | 16 | 0.938 | 3 |
| challenger | en | 16 | 0.812 | 13 |
| challenger | ta | 16 | 0.812 | 6 |
| challenger | tanglish | 16 | 1.000 | 13 |

The release rule requires a macro-F1 gain of at least 0.03, no loss of recall in any family, more correct suggestions, and no increase in wrong or out-of-scope suggestions on either final set. The external check also requires at least as many correct financial-family suggestions.

**Promotion eligible: False.**

| Standalone candidate bundle | Bytes | SHA-256 |
|---|---:|---|
| logistic-regression.joblib | 691999 | `6a52635c0fffacf4b407bc8f5aebe230becb4afd7ba78c5a4c00c287ec74121b` |
| multinomial-nb.joblib | 539509 | `de580aa2f9d162c99885e7e191abcbce0460c7cbc517c8dba7d7ed7c22f2f625` |
| linear-svm.joblib | 672958 | `af0ce1092c9027dc8a317f187eb25d0459087d5659cdc035231935c73ec7413c` |

The [machine-readable comparison](comparison.json) includes both confusion matrices, each validation matrix, per-class scores and the coverage/error counts for every threshold. The [chart](comparison.png) shows the selected operating point. Treat both final sets as seen in future model development.
