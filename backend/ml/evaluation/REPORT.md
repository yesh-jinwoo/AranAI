# Prototype evaluation

Single-description inference timings include vectorization and calibrated prediction. CV macro-F1 comes from the training grid. The remaining comparison columns use the 32 validation cases.

| Model | CV macro-F1 | Accuracy | Macro precision | Macro recall | Macro-F1 | Log loss | Brier¹ | Median ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.566 | 0.906 | 0.933 | 0.906 | 0.908 | 0.688 | 0.311 | 2.490 | 2.988 |
| Multinomial NB | 0.540 | 0.812 | 0.840 | 0.812 | 0.808 | 0.765 | 0.310 | 2.772 | 3.159 |
| Linear SVM | 0.556 | 0.875 | 0.887 | 0.875 | 0.874 | 0.671 | 0.298 | 2.453 | 3.600 |

¹ Multiclass Brier is the mean sum of squared errors over eight probabilities. Uniform guessing scores 0.875. These small synthetic splits provide limited calibration evidence.

Logistic Regression won on validation macro-F1. All three tuning runs selected combined word and character features. Cross-validation scores were materially lower than validation scores, illustrating the uncertainty in comparisons at this size.

On the 40 fresh final cases the selected model achieved 0.875 accuracy, 0.872 macro-F1, 0.652 log loss and 0.296 Brier. Median single-case latency was 2.40 ms (p95 2.73 ms). These are forced-choice scores before abstention.

| Test category | Precision | Recall | F1 |
|---|---:|---:|---:|
| email_hacking | 1.000 | 0.600 | 0.750 |
| fake_website | 0.833 | 1.000 | 0.909 |
| financial_fraud | 0.800 | 0.800 | 0.800 |
| identity_theft | 0.714 | 1.000 | 0.833 |
| online_harassment | 1.000 | 0.800 | 0.889 |
| other | 1.000 | 1.000 | 1.000 |
| phishing | 1.000 | 0.800 | 0.889 |
| social_media_hacking | 0.833 | 1.000 | 0.909 |

## Confusion matrix

Rows are actual families. Columns are predictions in the same order. Each row contains five fresh cases.

| Actual | Email | Shop | Financial | Identity | Harassment | Other | Phishing | Social |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| email_hacking | 3 | 0 | 1 | 0 | 0 | 0 | 0 | 1 |
| fake_website | 0 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| financial_fraud | 0 | 1 | 4 | 0 | 0 | 0 | 0 | 0 |
| identity_theft | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 0 |
| online_harassment | 0 | 0 | 0 | 1 | 4 | 0 | 0 | 0 |
| other | 0 | 0 | 0 | 0 | 0 | 5 | 0 | 0 |
| phishing | 0 | 0 | 0 | 1 | 0 | 0 | 4 | 0 |
| social_media_hacking | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |

The mailbox family lost one case each to financial and social account harm. Identity theft absorbed one harassment and one phishing case. One financial case went to shopping fraud.

## Suggestions after uncertainty handling

At 0.70, validation admitted 6/32 labelled incidents, all correct, and 0/8 clarification probes. The final test admitted 6/40 incidents, all correct, and incorrectly suggested a category on 2/12 clarification probes. Both threshold-only evaluation and the integrated detector produced those totals. The other 34 incident descriptions required clarification. Six accepted cases are too few to establish reliable selective precision.

Ready for Phase 5 prototype development. Real-world classification, probability calibration, Tamil-English coverage and production readiness remain unverified. The final set has now been evaluated; reserve new independently authored or appropriately licensed data before tuning further.
