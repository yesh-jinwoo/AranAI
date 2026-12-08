# Phase 4 classifier and evaluation

## Phase 4.1 verification and release decision

The deployed classifier remains `prototype-1`. Three offline candidates trained on an expanded multilingual corpus. The validation-winning Linear SVM improved held-out synthetic macro-F1 from 0.698 to 0.876, but accepted 11 of 50 routine external banking prompts versus two for the incumbent. It failed the promotion criteria. Live category clarification, mistaken-payment routing and verification-code filtering were updated independently. The [Phase 4.1 guide](phase41/README.md) records data provenance, metrics, reproduction commands, the verified rollback bundle and the official-source manifest.

The release shipped in `app/ml/artifacts/` runs locally on CPU. The FastAPI application factory loads it once per app instance. Message routes check ownership, sanitize the message and restore context before calling the agent. Ordinary follow-ups to a proposed or confirmed category bypass classification. The existing confirmation and edit endpoints let the user correct a suggestion. The conversation JSON stores the method and nullable score across restarts. No new route, migration or environment variable is required.

## Corpus and labelling

Version `prototype-1` contains 200 AI-authored synthetic incident descriptions, 25 in each of eight classes, plus 28 separate clarification probes. No real reports, user conversations, human-authored samples or external records were imported. These texts were written specifically for this repository. No third-party dataset licence applies to these files, and no separate redistribution licence has been added. The public UCI SMS corpus is CC BY 4.0 and labels messages as spam or legitimate. Its labels and message perspective do not match this victim-intake task. [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection)

| Split | Cases per class | Labelled total | Additional clarification probes | Use |
|---|---:|---:|---:|---|
| Train | 12 | 96 | 0 | Fit vocabulary, tune features and hyperparameters, fit calibrator |
| Validation | 4 | 32 | 8 | Compare models and select operating point |
| Pilot | 4 | 32 | 8 | Historical first assessment, excluded from all fitting and final metrics |
| Final test | 5 | 40 | 12 | Fresh cases authored after freezing revised selection policy |

Each case is individually authored with a distinct ID. There are no generated paraphrase families. Fixed, balanced split assignments are in the TSVs. Training rejects duplicate IDs, normalized text duplicates and pairs with character sequence similarity of at least 0.85. This check can miss semantic paraphrases. All splits share an authoring process. Romanized Tamil-English is represented, including spelling variation, with no native-speaker validation or separate language benchmark.

Assign the primary reported harm. Use financial fraud for unauthorized payments or investment/loan losses, and shopping fraud for bogus merchants, products, tickets or deliveries. Credential lures without confirmed takeover are phishing. A takeover of an existing mailbox or social account goes to its corresponding access category. A separate profile posing as the victim belongs to identity theft. Abuse, tracking and blackmail go to harassment. Use Other for a described digital harm outside those families, such as malware or defacement. Vague, unrelated and unresolved mixed descriptions belong in the separate clarification set. The API retains its existing UPI and cyberstalking subtypes.

## Training and selection

Word unigrams/bigrams retain short words and negation. Within-word character 3–5 grams preserve local punctuation and help with transliteration and misspellings. Both vectorizers apply Unicode NFKC, case folding and whitespace normalization. No stopword removal, stemming, external tokenizer or NLTK downloads are needed.

For each estimator a three-fold stratified, shuffled grid search (seed 41) compares word-only with word plus character features and two regularization/smoothing settings. Pipelines fit TF-IDF inside each fold. Classes are balanced, so no class weighting or resampling is used. Each tuned pipeline is sigmoid-calibrated using out-of-fold training scores and refitted on the 96 training cases. The linear SVM's raw margins are never presented as probabilities. Validation macro-F1 selects the model, with log loss as tie-breaker. The final serialized pipeline uses the same preprocessing and weights as evaluation.

The first pilot operating point (0.50) admitted 5/8 clarification probes. The revised policy first minimizes accepted **validation** probes, then maximizes correct accepted predictions minus three times wrong accepted predictions, breaking ties toward a higher threshold. The grid runs from 0.25 to 0.95 in 0.05 steps. The pilot informed the policy change and was retired from final evaluation. Neither pilot nor final text enters the vocabulary, calibration or model-selection grid.

Multiple conflicting rule families trigger clarification. Below-threshold predictions and disagreements with rule signals also trigger clarification. An explicitly named UPI fraud at the beginning of a message can use the legacy keyword path. A rule can refine a predicted family to UPI or cyberstalking. Only an accepted eight-class model prediction carries a numeric probability; subtype and rules-only proposals use null. Direct safety cues continue to trigger protective guidance independently of the model.

The bundled manifest and server code share a deployment trust boundary. Startup checks package versions, label mapping, threshold and the SHA-256 digest before deserializing the exact verified bytes. A missing, incompatible or damaged release falls back to the Phase 3 rule detector. There is no upload, URL or user-selectable model path. The digest does not authenticate an attacker-modified manifest and model pair. Restrict write access to the application release. A probability indicates the prototype model's estimate; calibration on synthetic data has no established reliability on real reports.

## Reproduce

From the repository root on a machine with Python 3.12, uv, npm and Docker:

```bash
cd backend
uv sync --locked --extra training --extra test
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.train

# Use a fresh, isolated PostgreSQL instance. Pick a unique name if this name is in use.
docker run -d --rm --name aran-p4-verify -e POSTGRES_HOST_AUTH_METHOD=trust \
  -e POSTGRES_DB=aran_phase4_test -p 127.0.0.1::5432 postgres:16-alpine
until docker exec aran-p4-verify pg_isready -U postgres -d aran_phase4_test >/dev/null; do sleep 1; done
port=$(docker port aran-p4-verify 5432/tcp | cut -d: -f2)
export TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:$port/aran_phase4_test"
DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/python -m alembic upgrade head
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest
docker stop aran-p4-verify
cd ../frontend
npm ci
npm test -- --run
npm run build
```

Training replaces the local release, metrics JSON and comparison chart. Latency varies by host and load. For local application startup use the repository's existing `docker compose up --build` workflow. See the [evaluation report](evaluation/REPORT.md), [per-class results and confusion matrices](evaluation/metrics.json), and [comparison chart](evaluation/comparison.png).
