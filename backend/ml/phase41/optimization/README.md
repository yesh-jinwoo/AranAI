# Phase 4.1 optimization audit

**Release decision: retain the deployed Logistic Regression model, `prototype-1`.** The offline Naive Bayes candidate passes four of the original five checks. It avoids false suggestions on the fresh banking benchmark but correctly suggests the financial family for only one disputed-payment query; the incumbent identifies five. The independent results were read after selection was frozen. They have not been used to retune the candidate.

## What failed previously

The old SVM's **0.55** is the minimum top-family probability after sigmoid calibration. A separate binary scope classifier must first predict in-scope (default decision boundary approximately 0.50); conflicting rule families can still require clarification. Raw LinearSVC margins are never interpreted as probabilities. An explicitly named UPI fraud can use a rules-only subtype branch and has no numeric user-facing confidence. The prior threshold was selected by maximizing validation correct suggestions minus four times wrong-family suggestions and five times admitted probes.

On the **original** synthetic final panel, the incumbent and previous SVM achieved 0.698 and 0.876 forced-choice macro-F1. They made seven and 32 correct suggestions out of 48 respectively. The previous SVM misread a successful delivery with a receipt request as shopping fraud. On the original external panel it assigned financial fraud to seven fee questions, three card-delivery queries and one cancellation; the incumbent admitted two of 50 routine queries. The old SVM correctly identified 12/30 disputed transactions versus 0/30 for the incumbent. Its high forced-choice score obscured an important deployment error: an eight-class model always has a top family, even for a routine banking request.

The original training gate had abundant ordinary assistant commands and few examples of discussing a real payment without reporting harm. The family models learned words such as card, charge, seller and delivery from synthetic incidents. BANKING77 questions are often short support requests. Its intents are proxies: an unfamiliar fee may need clarification, and a cash-withdrawal query can describe an ATM dispense problem rather than fraud. The evaluation retains the original mapping and counts every mismatch. The [error ledger](results/accepted_errors.tsv) identifies accepted mistakes by system, panel, source ID and both scores.

## Verified data lineage and curation

The fetcher checked the SHA-256 of three pinned public files and reconciled all 109 original CLINC and 80 original BANKING77 extracts to their upstream row text. No user conversations were used. The earlier [source screening record](../sources.md) lists the other sources that were considered and excluded.

| Public file | Rows in file | Actual use in optimization |
|---|---:|---|
| CLINC150 full JSON, CC BY 3.0 | 23,700 | 54 retained earlier training queries; 172 additional training and 44 validation examples after filtering. All are scope negatives. |
| BANKING77 test CSV, CC BY 4.0 | 3,080 | Previous 80-row evaluation slice is retired to diagnostics. No fitting or threshold selection. |
| BANKING77 train CSV, CC BY 4.0 | 10,003 | New external evaluation only. Hash-ordered sample of 32 per upstream intent, 96 financial proxies plus 160 routine prompts. Upstream “train” is not ARAN training data. |

In Phase 4.1 the eight-class estimators trained on 160 project-authored positives. Only the binary scope model saw the 109 CLINC training rows. BANKING77 has never supplied training rows to either estimator in these experiments. Sources, content hashes and exclusion IDs are in the [manifest](manifest.json).

Four earlier positive training examples lacked sufficient evidence: an undelivered garment, a balance decrease after a QR payment, read/deleted mail without attribution, and a QR page requesting sign-in. These were excluded rather than relabelled. We removed 55 overrepresented easy assistant negatives and excluded four CLINC replacement-card examples mentioning theft from the negative class. Added public near-domain negatives and independently authored routine support prompts cover genuine purchases, ATM fees, card delivery, reversals and account maintenance.

| Split | Incident-family rows | Clarification rows | Total | English / Tamil / Thanglish |
|---|---:|---:|---:|---|
| Training | 156 | 266 | 422 | 348 / 38 / 36 |
| Validation | 56 | 69 | 125 | 96 / 11 / 18 |
| Fresh local final | 48 | 12 | 60 | 24 / 18 / 18 |
| Fresh external final | 96 | 160 | 256 | 256 / 0 / 0 |

Of the 422 training rows, 196 are project-authored and 226 are public CLINC queries. The 156 family examples comprise 19 each for financial fraud, phishing, shopping fraud and email compromise, and 20 each for the other four families. Validation has seven positives per family; the fresh local final has six per family. Across all splits there are 863 rows: 337 project-authored synthetic texts and 526 public benchmark queries. Zero are verified real-victim reports.

**Leakage controls and limitations.** Historical/pilot, old test and old external rows (228 in total) were excluded from fitting and selection. New extracts were screened against all 578 previous rows and against each other for exact, token-reordered and near matches at sequence similarity 0.85. The new external sampling discarded 19 overlaps and the new CLINC sampling discarded 33. Vocabulary and calibration were fit on training folds only. Public-source splits and source IDs are retained. Lexical checks cannot prove semantic independence; project authorship and topics recur, and BANKING77 shares a publisher and intent conventions with the retired external set. English predominates. Each language has only 16 local final positives. Real-world performance and native-speaker validity remain unverified.

## Optimization and validation

Each family estimator evaluated word 1–2 grams, character 3–5 grams and their union, with two regularization/smoothing settings and three stratified training folds. Each selected character TF-IDF. We compared refitting a single estimator with out-of-fold sigmoid calibration against a three-fold calibrated ensemble using validation log loss; the refit won for all three. A class-weighted binary logistic scope gate is trained separately. Its internal score is a routing signal and does not appear in API responses.

The validation sweep jointly selected the minimum family and scope scores. It first minimized accepted errors, then selected thresholds among settings within one estimated standard error of the best correct coverage at that error count, favoring headroom at both thresholds. Family choice used validation errors, macro-F1 and then correct coverage. No external or final labels entered these searches.

| Model | Best CV macro-F1 word / char / combined | Validation macro-F1 | Family / scope cutoff | Correct / 56 | Wrong family / admitted probes (69) |
|---|---|---:|---|---:|---|
| Logistic Regression | .479 / .567 / .518 | .824 | .55 / .70 | 25 | 0 / 0 |
| Multinomial NB | .447 / .489 / .468 | .855 | .60 / .70 | 26 | 0 / 0 |
| Linear SVM | .493 / .576 / .522 | .842 | .55 / .75 | 24 | 0 / 0 |

The selected NB uses alpha 0.1. Its validation log loss was .708 with sigmoid refit versus .901 with the fold ensemble. [Frozen selection, every feature trial and validation threshold pair](results/selection.json)

## Final comparison

| System | Accuracy | Macro P / R / F1 | Brier / log loss | Local coverage | Wrong family / accepted probes | External correct / 96 | External false accepts / 160 |
|---|---:|---|---|---|---|---:|---:|
| Deployed | .604 | .833 / .604 / .654 | .499 / 1.169 | 8/48 | 0 / 0 | 5 | 0 |
| Previous SVM | .917 | .933 / .917 / .919 | .263 / .631 | 35/48 | 0 / 0 | 45 | 23 |
| Optimized NB | .875 | .890 / .875 / .874 | .257 / .629 | 26/48 | 0 / 0 | 1 | 0 |

Local probe denominator is 12. External wrong-family accepts are zero for all three. Equal support per incident family makes local weighted F1 equal to macro-F1. On the **retired** local probes NB still accepted one mistaken authorized payment, and on the retired banking probes it reduced the old SVM's 11 false accepts to zero. These diagnostic results are separate from the fresh acceptance decision.

On the 96 fresh external disputed-payment examples, 50 would yield a correct financial proposal with the family check alone, but only three passed the new scope gate and only one passed both checks with the correct family. This exposes a domain imbalance in the revised scope training: many realistic banking-support negatives, but no equivalent external in-scope financial narratives. Further improvement needs high-quality positive examples of disputed payments and a newly reserved evaluation set.

Fresh local confusion matrix before abstention. Rows are actual classes, columns are predictions.

| Actual | Email | Shop | Financial | Identity | Harassment | Other | Phishing | Social | Recall: deployed / NB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Email | 5 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 4/6 / 5/6 |
| Shop | 0 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 4/6 / 6/6 |
| Financial | 0 | 1 | 4 | 1 | 0 | 0 | 0 | 0 | 4/6 / 4/6 |
| Identity | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 0 | 4/6 / 6/6 |
| Harassment | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 0 | 4/6 / 6/6 |
| Other | 0 | 0 | 0 | 0 | 0 | 6 | 0 | 0 | 2/6 / 6/6 |
| Phishing | 0 | 2 | 0 | 0 | 0 | 0 | 4 | 0 | 3/6 / 4/6 |
| Social | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 5 | 4/6 / 5/6 |

The external failure blocks promotion even though the other four criteria pass. The incumbent remains available for Phase 5 prototype development. [All five original checks and all per-class results](results/final.json)

## Reproduce from the repository root

The data command reads only pinned public files. Fitting saves validation evidence and a separate offline bundle; final evaluation loads that exact bundle by checksum. Neither command writes into the server release.

```bash
cd backend
uv sync --locked --extra training --extra test
.venv/bin/python -m ml.phase41.optimization.data
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.phase41.optimization.run fit
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.phase41.optimization.run evaluate
```

The [parent verification guide](../README.md#reproduce-acquisition-comparison-and-tests) covers isolated PostgreSQL migrations, pytest, frontend tests, build and Chrome verification. The frozen [candidate bundle](results/candidate.joblib) has SHA-256 `33beeabeb3ec457ac054bad9a4391e8f1310fc0ce7dfbe69bcd3cd23e94327be`. The active model retains SHA-256 `69c8398b7094b3bb71a83745e8d1ba9f60e8d9275a96067fd15b212b7d5900c5`.
