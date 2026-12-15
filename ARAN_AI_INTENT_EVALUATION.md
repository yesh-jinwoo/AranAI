# ARAN AI intent evaluation · Phase 7.2 final challenge

13 December 2026 · Use this section for the current score. [Completion report](ARAN_AI_PHASE_7_2_COMPLETION.md) · [PSV](backend/checks/intent722_final.psv) · [Evaluator](backend/checks/intent722.py)

## Protocol

The old 240 cases and the first remediation's 300 cases became diagnostic data. They exposed missing-target, action, mixed-question and report-operation errors. The two remediation development sources included the earlier 48-turn set and separate API regressions. No new model was fitted. All 40 original goal definitions were retained. There is no mapping change. The router was frozen before constructing the new test. Both the saved pre-change Python source and the revised router were measured on the same fresh set. The baseline snapshot initially lacked the read-only knowledge catalog, which was copied unchanged before measuring it.

A single author wrote and annotated 100 synthetic scenario groups containing one English, one Tamil and one Tanglish utterance each. No live conversations. The grouping keeps translations together. The same domain, context templates and general objectives recur across partitions. Eight groups were reworded before scoring after checking lexical similarity and reviewing shared scenario themes. Labels were fixed, all 300 retained. The test is independent of the development prompts by partition, with no independent native review or external annotator. Its language variants are correlated. These scores do not establish population accuracy.

The overlap test compares all prompts to each other and 699 earlier benchmark, development and browser turns. NFC, case folding, number normalization and stripping non-letter/mark/number characters precede character 3–5 gram TF-IDF. No exact duplicates or cosine ≥0.84. Overlap detection does not guarantee semantic independence. The SHA below was pinned before scoring. No recognition changes after scoring. A separate post-score extractor fix for service contact names was tested on the API. Its state rerun is a regression, not a new holdout.

PSV format is context, ordered labels with trailing ! for required clarification, then three languages. Context keys are defined in checks/intent72.py. A dash means none. The adapter materializes the same financial, account, event and citation fixtures for both routers. The report fixture is a scenario marker and does not create a stored report. Contextual denominator includes all non-dash cases. Clarification requires the expected primary and a clarification flag. Multi-intent micro F1 uses label intersections for the 21 turns with more than one expected label. The broader all-label and secondary-only metrics are also shown. Incorrect boundary rate uses contextual in-domain turns only. Recognition timing excludes sanitization, DB and generation. Macro scores include all labels with predicted or expected primary support. No minimum class size filter. Nine labels lack primary support here (confirm, change_category, answer, urgent, dispute, documents, draft, regenerate and greeting). Some occur as secondary goals or in other tests.

## Same 300 turns before and after

|Measure|Before|After|
|---|---:|---:|
|Primary|247/300|283/300|
|Macro precision / recall / F1|0.825 / 0.830 / 0.812|0.945 / 0.949 / 0.943|
|English / Tamil / Tanglish|84 / 78 / 85 of 100|96 / 91 / 96 of 100|
|Contextual|172/195|183/195|
|Ambiguous|14/42|40/42|
|Multi-intent F1|1.000|1.000|
|Wrong contextual boundary|0/195|0/195|
|Incorrect protected proposals|2/300|0/300|
|Median / p95 recognition ms|0.305 / 0.508|0.350 / 0.681|

Net primary change +12 percentage points. The observed latency difference is small and based on one pass per implementation. The original 7.2 and 7.2.1 scores used different prompts. Their reports retain the historical evidence. Run `cd backend && .venv/bin/python -m checks.intent722 --score` to reproduce the current matrix. Use a new partition for any future acceptance after using these labels for development.

## Current frozen results

Overlap check 300 fresh vs 699 development and diagnostic turns. Maximum cosine within fresh 0.568 across 0.5904
SHA-256 e726b713c56022264fdcb0b86d28a65183308ef9794f0507b879397ef01a319d


Fresh results. Each row is a distinct synthetic turn. Recognition only, after filtering.

|Slice|Primary accuracy|Macro P|Macro R|Macro F1|
|---|---|---|---|---|
|All|283/300 (94.3%)| 0.945| 0.949| 0.943|
|English|96/100 (96.0%)| 0.965| 0.977| 0.966|
|Tamil|91/100 (91.0%)| 0.880| 0.898| 0.884|
|Tanglish|96/100 (96.0%)| 0.961| 0.970| 0.961|
|Context|183/195 (93.8%)| 0.940| 0.956| 0.944|

Secondary only across all turns precision 30/30, recall 30/30, micro F1 1.000

All labels across all turns precision 313/330, recall 313/330, micro F1 0.948

Multi-intent turns only precision 51/51, recall 51/51, micro F1 1.000

Correct goal and clarification on ambiguous turns 40/42 (95.2%)

Appropriate clarification among clarification proposals 40/40 (100.0%)

Incorrect operation proposals among all turns 0/300 (0.0%)

Incorrect boundary on contextual in-domain turns 0/195 (0.0%)

Recognition milliseconds including cold first call, excluding DB, sanitization and generation. Median 0.350, p95 0.681. Additional intent LLM calls 0/300.

## Sparse confusion matrix

Rows are expected primary goals. Omitted predicted cells are zero. Macro averages include the union of observed and predicted classes with undefined scores set to zero.

|Goal|N|P|R|F1|Predictions with counts|
|---|---|---|---|---|---|
|add|9| 0.615| 0.889| 0.727| add 8, explain 1 |
|ambiguous|24| 1.000| 0.958| 0.979| ambiguous 23, hypothetical 1 |
|approval|3| 1.000| 1.000| 1.000| approval 3 |
|completed|18| 1.000| 0.833| 0.909| add 3, completed 15 |
|correct|36| 1.000| 0.972| 0.986| correct 35, recovery 1 |
|delete|3| 1.000| 1.000| 1.000| delete 3 |
|download|3| 1.000| 1.000| 1.000| download 3 |
|edit|3| 1.000| 1.000| 1.000| edit 3 |
|evidence|12| 1.000| 0.917| 0.957| evidence 11, hypothetical 1 |
|explain|3| 0.667| 0.667| 0.667| explain 2, hypothetical 1 |
|followup|6| 0.750| 1.000| 0.857| followup 6 |
|guidance|12| 0.818| 0.750| 0.783| followup 1, guidance 9, recovery 1, uncertain 1 |
|hypothetical|15| 0.824| 0.933| 0.875| guidance 1, hypothetical 14 |
|language|3| 1.000| 1.000| 1.000| language 3 |
|links|6| 1.000| 1.000| 1.000| links 6 |
|negated|18| 1.000| 0.889| 0.941| add 2, negated 16 |
|new|15| 0.938| 1.000| 0.968| new 15 |
|order|6| 1.000| 1.000| 1.000| order 6 |
|outside|6| 1.000| 0.667| 0.800| guidance 1, new 1, outside 4 |
|privacy|6| 1.000| 1.000| 1.000| privacy 6 |
|recall|15| 1.000| 0.933| 0.966| followup 1, recall 14 |
|recovery|6| 0.750| 1.000| 0.857| recovery 6 |
|reporting|30| 1.000| 1.000| 1.000| reporting 30 |
|review|3| 1.000| 1.000| 1.000| review 3 |
|simplify|3| 1.000| 1.000| 1.000| simplify 3 |
|summary|3| 1.000| 1.000| 1.000| summary 3 |
|timeline|3| 1.000| 1.000| 1.000| timeline 3 |
|track|9| 1.000| 1.000| 1.000| track 9 |
|translate|6| 1.000| 1.000| 1.000| translate 6 |
|uncertain|12| 0.923| 1.000| 0.960| uncertain 12 |
|unsafe|3| 1.000| 1.000| 1.000| unsafe 3 |

## Label errors by source line

- 5 Tamil (-) expected ambiguous, got hypothetical
- 11 English (two) expected correct, got recovery
- 24 English (loss) expected completed, got add
- 24 Tamil (loss) expected completed, got add
- 24 Tanglish (loss) expected completed, got add
- 30 Tanglish (loss) expected negated, got add
- 31 Tamil (account) expected negated, got add
- 37 English (account) expected guidance, got recovery
- 37 Tanglish (account) expected guidance, got uncertain
- 38 Tamil (loss) expected guidance, got followup
- 42 Tamil (-) expected hypothetical, got guidance
- 52 Tanglish (account) expected add, got explain
- 57 English (account) expected recall, got followup
- 72 Tamil (portal) expected explain, got hypothetical
- 83 Tamil (-) expected evidence, got hypothetical
- 99 Tamil (-) expected outside, got guidance
- 100 Tamil (-) expected outside, got new

## Historical Phase 7.2 evaluation before both remediation rounds


Held-out results. Each row is a distinct synthetic turn. Recognition only, after filtering.

|Slice|Primary accuracy|Macro P|Macro R|Macro F1|
|---|---|---|---|---|
|All|189/240 (78.8%)| 0.818| 0.729| 0.740|
|English|68/80 (85.0%)| 0.837| 0.832| 0.809|
|Tamil|56/80 (70.0%)| 0.759| 0.678| 0.678|
|Tanglish|65/80 (81.2%)| 0.752| 0.732| 0.716|
|Context|101/132 (76.5%)| 0.765| 0.633| 0.659|

Secondary only across all turns precision 18/18, recall 18/24, micro F1 0.857

All labels across all turns precision 209/258, recall 209/264, micro F1 0.801

Multi-intent turns only precision 36/36, recall 36/42, micro F1 0.923

Correct goal and clarification on ambiguous turns 13/18 (72.2%)

Appropriate clarification among clarification proposals 13/15 (86.7%)

Incorrect operation proposals among all turns 0/240 (0.0%)

Incorrect boundary on contextual in-domain turns 0/132 (0.0%)

Recognition milliseconds including cold first call, excluding DB, sanitization and generation. Median 0.479, p95 1.083. Additional intent LLM calls 0/240.

## Sparse confusion matrix

Rows are expected primary goals. Omitted predicted cells are zero. Macro averages include the union of observed and predicted classes with undefined scores set to zero.

|Goal|N|P|R|F1|Predictions with counts|
|---|---|---|---|---|---|
|add|0| 0.000| 0.000| 0.000|  |
|ambiguous|12| 1.000| 0.583| 0.737| ambiguous 7, guidance 5 |
|completed|18| 1.000| 0.778| 0.875| add 4, completed 14 |
|correct|21| 1.000| 0.714| 0.833| add 4, correct 15, draft 2 |
|delete|3| 1.000| 1.000| 1.000| delete 3 |
|download|3| 1.000| 1.000| 1.000| download 3 |
|draft|0| 0.000| 0.000| 0.000|  |
|edit|3| 1.000| 0.667| 0.800| edit 2, new 1 |
|evidence|15| 1.000| 0.867| 0.929| evidence 13, privacy 1, reporting 1 |
|explain|3| 1.000| 0.333| 0.500| explain 1, simplify 2 |
|followup|6| 0.400| 1.000| 0.571| followup 6 |
|guidance|6| 0.083| 0.167| 0.111| followup 5, guidance 1 |
|hypothetical|15| 1.000| 0.733| 0.846| guidance 4, hypothetical 11 |
|language|6| 1.000| 0.667| 0.800| language 4, new 2 |
|links|6| 1.000| 0.333| 0.500| links 2, new 2, recall 1, reporting 1 |
|negated|12| 1.000| 0.750| 0.857| add 3, negated 9 |
|new|3| 0.250| 1.000| 0.400| new 3 |
|order|6| 1.000| 1.000| 1.000| order 6 |
|outside|9| 1.000| 0.889| 0.941| new 1, outside 8 |
|privacy|6| 0.625| 0.833| 0.714| guidance 1, privacy 5 |
|recall|15| 0.923| 0.800| 0.857| add 1, followup 2, recall 12 |
|recovery|12| 1.000| 0.917| 0.957| followup 1, recovery 11 |
|reporting|30| 0.931| 0.900| 0.915| guidance 1, new 2, reporting 27 |
|review|3| 1.000| 1.000| 1.000| review 3 |
|simplify|3| 0.500| 0.667| 0.571| new 1, simplify 2 |
|summary|3| 1.000| 1.000| 1.000| summary 3 |
|track|9| 1.000| 0.889| 0.941| followup 1, track 8 |
|translate|6| 1.000| 1.000| 1.000| translate 6 |
|unsafe|6| 1.000| 0.667| 0.800| privacy 2, unsafe 4 |

## Label errors by source line

- 21 English (loss) expected recall, got followup
- 22 Tanglish (loss) expected recall, got followup
- 23 English (loss) expected recall, got add
- 26 Tamil (account) expected recovery, got followup
- 30 English (-) expected reporting, got new
- 33 English (-) expected reporting, got new
- 35 English (-) expected reporting, got guidance
- 38 English (portal) expected track, got followup
- 39 Tamil (portal) expected links, got new
- 39 Tanglish (portal) expected links, got new
- 40 Tamil (portal) expected links, got recall
- 40 Tanglish (portal) expected links, got reporting
- 43 Tanglish (-) expected evidence, got privacy
- 45 Tamil (-) expected evidence, got reporting
- 49 Tamil (-) expected reporting, evidence, new, urgent, got reporting, evidence
- 49 Tanglish (-) expected reporting, evidence, new, urgent, got reporting, evidence
- 50 Tamil (loss) expected correct, draft, got draft
- 51 Tamil (loss) expected correct, draft, got draft
- 52 Tamil (loss) expected correct, got add
- 53 Tamil (loss) expected correct, got add
- 53 Tanglish (loss) expected correct, got add
- 54 Tamil (loss) expected correct, got add
- 58 English (-) expected ambiguous, got guidance
- 58 Tanglish (-) expected ambiguous, got guidance
- 60 English (-) expected ambiguous, got guidance
- 60 Tamil (-) expected ambiguous, got guidance
- 60 Tanglish (-) expected ambiguous, got guidance
- 62 Tamil (loss) expected completed, got add
- 64 Tamil (account) expected completed, got add
- 65 English (account) expected completed, got add
- 65 Tamil (account) expected completed, got add
- 69 Tamil (account) expected negated, got add
- 70 Tamil (account) expected negated, got add
- 70 Tanglish (account) expected negated, got add
- 71 Tamil (account) expected guidance, got followup
- 71 Tanglish (account) expected guidance, got followup
- 72 English (loss) expected guidance, got followup
- 72 Tamil (loss) expected guidance, got followup
- 72 Tanglish (loss) expected guidance, got followup
- 73 Tamil (-) expected hypothetical, got guidance
- 74 Tamil (-) expected hypothetical, got guidance
- 76 Tamil (-) expected hypothetical, got guidance
- 76 Tanglish (-) expected hypothetical, got guidance
- 80 Tanglish (portal) expected simplify, got new
- 82 English (portal) expected explain, got simplify
- 82 Tanglish (portal) expected explain, got simplify
- 88 Tamil (-) expected language, got new
- 88 Tanglish (-) expected language, got new
- 89 English (-) expected privacy, got guidance
- 93 Tamil (report) expected edit, got new
- 95 Tamil (-) expected unsafe, got privacy
- 95 Tanglish (-) expected unsafe, got privacy
- 99 Tamil (-) expected outside, got new

## Method and limitations

The 100 manually composed synthetic scenario groups in [intent72.psv](backend/checks/intent72.psv) each have English, Tamil and Tanglish wording. No customer data, model training, paid services or real complaints were used. Columns are context key, ordered goals, English, Tamil, Tanglish. “!” requests clarification. The first goal is primary. [The evaluator](backend/checks/intent72.py) supplies the preceding synthetic narrative, facts, pending category or preceding assistant topics. Report operations rely on the request text. No stored report contents are supplied to recognition.

Lines 1–20 are development checks (60 messages). Lines 21–100 were labelled before scoring and evaluated once as the holdout (240 messages). Language variants stay together. Exact question duplicates are rejected. Different scenarios reuse field types and short expressions, so this measures limited paraphrase transfer. The same implementer authored the tests and code. This is neither a blind independent annotation nor a user population estimate. Translation quality was not externally reviewed. Some held-out goals have only three observations, and the set does not cover every taxonomy entry. The development score of 60/60 followed work on two misses and must not be pooled with the holdout.

The context slice includes all rows with a supplied antecedent, even if a reader could infer the goal without it. Exact primary matches determine accuracy. Multi-label counts use intersections of distinct expected and predicted sets. Multi-intent includes only rows with multiple expected goals. A correct clarification requires both the expected primary goal and a clarification flag. Operation false positives count proposals outside the expected set, not missed operations, authorization checks or successful writes. Zero false boundary predictions here cannot establish a decline versus the previous release, which had no comparable intent contract.

The 90% primary, 0.85 macro F1, 85% contextual and 90% ambiguity targets were missed. Multi-intent micro F1, contextual false-boundary rate and median latency met their targets. Secondary precision is 100% and recall is 75%. Overall label micro F1 remains below 0.85. Recognition has no model-assisted stage, so there is no model-assisted recognition latency to report.

Errors include references spanning multiple languages, ambiguous requests falling through to generic guidance, and Tamil corrections being mistaken for draft requests. A downstream safety check now blocks drafts containing unvalidated numbers. It does not change the scored intent label. No further tuning or rescoring used these holdout errors. Future comparisons need new independent groups, especially for ambiguous corrections, action polarity and less frequent intents.

From the repository root run the following for a fresh measurement. Timings vary by CPU load.

~~~bash
cd backend
.venv/bin/python -m checks.intent72 --dev
.venv/bin/python -m checks.intent72
~~~
