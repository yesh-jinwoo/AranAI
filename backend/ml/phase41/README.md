# Phase 4.1 release decision

The [subsequent optimization audit](optimization/README.md) retained the deployed model. The offline Naive Bayes candidate passed four of five original checks but accepted only one of 96 fresh disputed-payment examples, below the incumbent’s five.

**Keep `prototype-1` active.** The Linear SVM won validation and correctly suggested 32 of 48 multilingual held-out incidents, up from seven for the incumbent. It also accepted 11 of 50 routine external banking requests, up from two. That exceeds the predeclared release tolerance. Candidate files remain offline. The conversation engine uses local inference and retains Phase 3 ownership, locking, deletion and idempotency.

The original prototype scored 0.872 macro-F1 on its original 40-case test, with six accepted suggestions. Its baseline on the new 48-case set is 0.698. The separate benchmarks use different language mixes. Full metrics, confusion matrices, per-language results, calibration scores and artifact digests appear in the [comparison report](results/REPORT.md), [JSON](results/comparison.json) and [chart](results/comparison.png).

## Corpus

| Input | Source records inspected by preparation | Accepted | Role |
|---|---:|---:|---|
| Existing project | 228 | 228 | Synthetic incidents and clarification probes; earlier pilot/test reserved as historical |
| New project cases and probes | 161 | 161 | Individually authored synthetic examples, including native-script Tamil and Thanglish |
| CLINC150 full JSON | 23,700 | 109 | Training-only ordinary queries, including banking and unrelated intents |
| BANKING77 upstream test CSV | 3,080 | 80 | External English benchmark, including 30 potential disputed payments and 50 routine intents |

Of 578 retained rows, 389 are explicitly AI-authored and 189 come from published intent benchmarks. **Zero are verified real victim reports.** Each incident family has 42 project cases; financial fraud also has 30 external proxy cases. There are 212 clarification rows. Language counts are 428 English, 63 Tamil and 87 Thanglish. New cases have author-assigned language tags; legacy Romanized Tamil tags use a lexical heuristic. The [source screening record](sources.md) explains the licence and privacy decisions. The [manifest](dataset.json) records URLs, versions, dates, file hashes and counts per source, language and label. The 8,000–20,000 target was not reached: using unrelated support intents or aggregate crime totals to fill incident classes would invalidate their labels.

**Splits.** Training has 160 labelled incidents (20/family) and 119 internal clarification examples. Validation has 56 incidents (7/family) and 15 probes. Final synthetic evaluation has 48 incidents (6/family) and 8 probes. All 80 external examples come from a separate publisher excluded from fitting and threshold selection. The earlier 92 pilot/test cases are archived in the prepared file and excluded from this experiment. Related source extracts stay on one side of the split. Synthetic cases have preassigned splits and no augmentation chains. Preparation rejects conflicting labels and duplicate IDs, drops empty rows, and collapses normalized exact/near duplicates across the collection (11 CLINC rows removed). Character-sequence matching at 0.85 cannot rule out all semantic overlap. The final samples share an authoring process with project training data.

**Labelling.** A credential lure goes to phishing; observed takeover goes to the affected account family. A new impersonating profile goes to identity theft. Non-delivery by a bogus merchant goes to shopping fraud. Coercion, threats or persistent abuse go to harassment. Accidental authorised transfers, ambiguous mixed incidents, security lessons and unrelated requests belong in clarification. BANKING77's source intents represent disputed or unfamiliar activity, with no adjudication of fraud. Some short examples lack enough context to infer the source intent confidently.

## Training and inference

Three-fold stratified CV (seed 41) compares two parameter settings per model, with word-only versus combined word/character TF-IDF. Preprocessing uses Unicode NFKC, case folding, word 1–2 grams and character 3–5 grams. Character features preserve spelling and script information. Vocabulary fitting and sigmoid calibration use training rows only. The candidate family classifiers have balanced training classes. A separate class-weighted logistic scope classifier learns from in-scope and clarification examples. Its binary output controls abstention and never adds a public API category.

The confidence sweep uses only validation rows. Each correct suggestion adds one, each wrong family costs four and each admitted clarification costs five. Ties prefer fewer admitted probes and then the higher threshold. Selection uses validation macro-F1 and then log loss. The selected challenger and incumbent are compared once per frozen run on the same final splits. See the report for the promotion criteria. The charts and scores measure detector behavior. The separate application tests exercise contextual routing, safety guidance and privacy.

**Active behavior.** The existing eight-family model retains its 0.70 threshold. A missing, incompatible or corrupted release uses the existing rule detector. Ambiguous evidence asks for clarification. A direct category answer to the agent's question now records the user's choice without an ML score. The agent distinguishes a clearly self-initiated mistaken payment from a fraud narrative, and asks for incident context on general security questions. These deterministic cues are limited in language and phrasing. Explicitly labelled verification-code disclosures are scrubbed before inference, transcript persistence and API serialization. The browser also warns on these disclosures. Regex filtering is best effort. Earlier records are not bulk rewritten.

**Knowledge preparation.** The [official-source manifest](knowledge.tsv) lists eight resources with publisher, jurisdiction, topics and dates when identifiable. It distinguishes historical circulars and workflow-specific manuals. These references supply no classification samples. Check currency before turning any of them into user guidance.

## Reproduce acquisition, comparison and tests

From the repository root with Python 3.12, uv, Docker, Node/npm and Chrome installed:

```bash
cd backend
uv sync --locked --extra training --extra test
.venv/bin/python -m ml.phase41.discover
.venv/bin/python -m ml.phase41.prepare
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m ml.phase41.experiment
```

Discovery lists metadata only. Public rankings can move; preparation uses the pinned URLs and SHA-256 values in the source manifest. No credentials or new packages are required. Prepared inputs and bundles are included for offline verification. Training writes into `ml/phase41/results`, separately from the active release. Host load affects latency.

For the backend, frontend and live browser checks, use a fresh isolated database and unused loopback ports. The following commands run in the same shell, starting in `backend`:

```bash
db_id=$(docker run --rm -d -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=aran41 -p 127.0.0.1::5432 postgres:16-alpine)
until docker exec "$db_id" pg_isready -U postgres -d aran41 >/dev/null; do sleep 1; done
pg_port=$(docker port "$db_id" 5432/tcp | cut -d: -f2)
export TEST_DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:$pg_port/aran41"
DATABASE_URL="$TEST_DATABASE_URL" .venv/bin/python -m alembic upgrade head
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest
DATABASE_URL="$TEST_DATABASE_URL" CORS_ALLOWED_ORIGINS=http://127.0.0.1:38611 .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 38612 &
api_pid=$!
cd ../frontend
npm ci
npm test -- --run
VITE_DATA_SOURCE=api VITE_API_BASE_URL=http://127.0.0.1:38612/api/v1 npm run build
./node_modules/.bin/vite preview --host 127.0.0.1 --port 38611 --strictPort &
ui_pid=$!
cd ../backend
until curl -fsS http://127.0.0.1:38611 >/dev/null && curl -fsS http://127.0.0.1:38612/health >/dev/null; do sleep 1; done
.venv/bin/python -m ml.phase41.browser_check
kill "$ui_pid" "$api_pid"
docker stop "$db_id"
```

Chrome submits synthetic text using a fresh profile. The check requires a successful message API response, a rendered category and a matching model method and probability in PostgreSQL.

## Executed verification

On Python 3.12.14 the isolated PostgreSQL run passed **117 pytest cases**: 32 Phase 2, 45 Phase 3, 24 Phase 4 and 16 Phase 4.1. There were no failures or skips, and one existing Starlette deprecation warning. All 23 frontend tests and the production build passed. Headless Chrome rendered Social Media Account Hacking from a live API response and a database query confirmed the same score (0.735108). A separate PostgreSQL regression traced a labelled synthetic verification code through sanitization, model input, API output, incident JSON, message content and retry records.

## Rollback and remaining evidence

The deployed model and manifest remain in `app/ml/artifacts/`. The byte-identical backup is in `ml/phase41/rollback/prototype-1/`. To restore a future damaged release, stop the backend, verify the backup and copy **both** trusted files before restarting:

```bash
# From backend
(cd ml/phase41/rollback/prototype-1 && echo '69c8398b7094b3bb71a83745e8d1ba9f60e8d9275a96067fd15b212b7d5900c5  pipeline.joblib' | sha256sum -c -)
(cd ml/phase41/rollback/prototype-1 && echo '7a25c09735c242407afc5edde8f5420cdf249f7953508bddb047fd0666abaa37  manifest.json' | sha256sum -c -)
cp ml/phase41/rollback/prototype-1/{manifest.json,pipeline.joblib} app/ml/artifacts/
```

The serving process only deserializes the project release at its fixed path. Checksums detect corruption within the trusted release boundary. Candidate bundles include an offline scope estimator and are not drop-in server artifacts. No user messages are collected for training. Native-speaker review, a larger independently sourced eight-family corpus, and better external rejection remain outstanding. Phase 5 prototype development can proceed using the retained release.
