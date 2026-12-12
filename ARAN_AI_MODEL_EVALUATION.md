# ARAN AI — Phase 6.9 Independent Model & RAG Evaluation

## 1. Active ML Model (`prototype-2`)
- **Artifact:** `backend/app/ml/artifacts/pipeline.joblib` + `manifest.json`
- **SHA-256 Verified:** `786bd3e26efe92fb3cb7e773fc36b637b9147aea145c7c40127bb591248231a9` (`match=True`)
- **Parameter Count:** `82,721` classifier & calibration parameters (`Multinomial NB`, char n-gram features, 3-fold out-of-fold sigmoid calibration, binary scope gate)
- **Thresholds:** `threshold=0.70`, `scope_threshold=0.65`
- **Load Time:** `80.33 ms`

## 2. Independent 240-Case Synthetic ML Evaluation (`checks/phase6_9_eval.py`)
- **Dataset:** `240` fresh synthetic cases (`192` in-scope across 8 families × 3 languages EN/TA/Tanglish × 8 cases + `48` out-of-scope/benign/ambiguous controls). Zero overlap (`train_overlap=0`) with `backend/ml/phase41/dataset.json`.
- **Aggregate Metrics:**
  - Raw Classification Accuracy (forced-choice in-scope): **80.21%** (`154/192`)
  - Macro Precision: **0.8185** | Macro Recall: **0.8021** | Macro F1: **0.8021**
  - Classification Acceptance Coverage: **55.73%** (`107/192` accepted; `85/192` = `44.27%` abstained/clarified)
  - Accepted Classification Accuracy: **92.52%** (`99/107` correct; `8` incorrect)
  - Out-of-Scope False Acceptance Rate: **2.08%** (`1/48`)
  - Inference Latency: **1.868 ms** median, **2.055 ms** p95 (`0.028–4.619 ms`)
- **Per-Language Raw Accuracy:**
  - English (`en`): **84.38%** (`54/64`)
  - Tamil (`ta`): **78.12%** (`50/64`)
  - Tanglish (`ta-Latn`): **78.12%** (`50/64`)
- **Per-Category Raw Performance (`support=24` each):**
  - `email_hacking`: P=`0.741`, R=`0.833`, F1=`0.784`
  - `fake_website`: P=`0.950`, R=`0.792`, F1=`0.864`
  - `financial_fraud`: P=`0.654`, R=`0.708`, F1=`0.680`
  - `identity_theft`: P=`0.697`, R=`0.958`, F1=`0.807`
  - `online_harassment`: P=`0.815`, R=`0.917`, F1=`0.863`
  - `other`: P=`0.882`, R=`0.625`, F1=`0.732`
  - `phishing`: P=`0.909`, R=`0.833`, F1=`0.870`
  - `social_media_hacking`: P=`0.900`, R=`0.750`, F1=`0.818`
- **Confusion Matrix (`[email_hacking, fake_website, financial_fraud, identity_theft, online_harassment, other, phishing, social_media_hacking]`):**
  `[[20,0,2,0,0,1,0,1], [0,19,3,2,0,0,0,0], [0,1,17,3,1,0,2,0], [0,0,0,23,0,1,0,0], [1,0,0,1,22,0,0,0], [3,0,2,2,2,15,0,0], [2,0,0,0,1,0,20,1], [1,0,2,2,1,0,0,18]]`

## 3. Local Qwen3 4B Instruct Evaluation (`checks/phase6_9_llm_eval.py`)
- **Active Model:** `qwen3:4b-instruct` (`4.0B`, `Q4_K_M`, `2,497,293,803` bytes, Ollama `0.13.5` on `127.0.0.1:11439`).
- **Mandatory 10-Turn Contextual Scenario (live Qwen3 enabled):** All 10 turns succeeded (`200 OK`); Ollama-invoked turns took `15.66 s – 45.40 s` (`T2=29.19s`, `T3=45.07s`, `T4=36.84s`, `T7=15.66s`, `T10=45.40s`), while deterministic state/recall/clarification turns took `23.7–62.4 ms`.
- **30 Multi-Turn Scenarios (8 categories × EN/TA/Tanglish, 150 turns, deterministic context verification):** `30/30` completed (`150/150` turns `200 OK`), `20.1 ms` median / `32.3 ms` p95 latency, zero scope-gate false rejections on follow-up turns.

## 4. PostgreSQL RAG Evaluation (`checks/phase6_9_eval.py`)
- **Knowledge Base:** `15` active sources, `17` indexed sections (`Source`, `Section`).
- **40-Question Evaluation:**
  - Precision@1: **0.5500** (`22/40`)
  - Precision@3: **0.6500** (`26/40`)
  - Mean Reciprocal Rank (MRR): **0.5958**
  - Official URL Correctness: **64/64 (100.0%)** (`approved_url` verified)
  - Retrieval Latency: **1.740 ms** median, **5.425 ms** p95
  - *Limitation:* Live external cybercrime portal freshness was not crawled (`NOT TESTED` to avoid attacking/probing external portals).
