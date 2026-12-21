# ARAN AI

**ARAN AI helps people in India understand a suspected cybercrime, organize evidence and prepare a report for review.** Describe what happened in English, Tamil or Tanglish. The assistant asks follow-up questions, offers protective guidance and helps turn the conversation into a draft.

ARAN AI does not submit complaints, guarantee recovery or make legal decisions. You review the report and submit it yourself through the appropriate official channel, such as the [National Cyber Crime Reporting Portal](https://cybercrime.gov.in/).

[Features](#features) · [Installation](#installation) · [Using ARAN AI](#using-aran-ai) · [Project structure](#project-structure) · [Testing](#testing) · [Deployment](#deployment)

## Features

| Feature | What you can do |
|---|---|
| Guided conversation | Start without an account, answer or skip questions, correct details and return to an incident in the same browser session. |
| Incident classification | Review a suggested category, change it or clarify an ambiguous description. |
| Reporting guidance | Ask where to report, what evidence to preserve or how to track a complaint. Follow links to reviewed sources. |
| Voice typing | Speak into the browser, check the transcript, edit it and choose when to send. |
| Evidence review | Upload a redacted screenshot, PDF or text file. Check extracted dates, amounts and references before confirming them. |
| Report preparation | Review an incident summary, timeline and evidence references. Edit the draft, resolve changes, confirm it and save a PDF. |

The classifier covers financial and UPI fraud, phishing, social media account hacking, email compromise, identity theft, online harassment, shopping or fake website fraud, and other cybercrime.

## Installation

### Run locally with Docker

Use Docker Compose v2 or newer, Node.js 22 with npm, Git and curl. The commands below use Bash. Docker supplies Python 3.12, PostgreSQL 16, Tesseract and the PDF libraries. Initial setup requires internet access to download dependencies and model assets.

**1. Clone the repository and create the local configuration.**

```bash
git clone https://github.com/yesh-jinwoo/AranAI.git
cd AranAI
cp -n .env.example .env
```

Edit the root `.env` before starting. Replace both occurrences of `replace_with_local_password` with the same random, URL-safe password. A local password manager can generate a hexadecimal value. Keep the file private.

| Setting | Local configuration |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Credentials used when PostgreSQL initializes a new volume. |
| `DATABASE_URL` | Local Python connection string. Keep the username, password and database consistent with the PostgreSQL settings. Compose uses the internal hostname `postgres`. |
| `VITE_DATA_SOURCE` | Use `api` for the real backend. Reserve `mock` for UI development. |
| `VITE_API_BASE_URL` | Default is `http://localhost:8000/api/v1`. |
| `CORS_ALLOWED_ORIGINS` | Include the exact frontend origin, normally `http://localhost:5173`. |
| `LLM_ENABLED` | Defaults to `false`. Classification, retrieval and guided intake work without Ollama. |

**2. Prepare browser voice typing.**

```bash
npm --prefix frontend ci
npm --prefix frontend run voice:setup
npm --prefix frontend run voice:check
```

The setup script downloads Whisper Small and its browser runtime and checks their SHA-256 hashes against the [asset manifest](frontend/scripts/voice-assets.json). These assets stay outside Git. Repeat this step before building on a new machine.

**3. Start the application.**

```bash
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
curl -fsS http://localhost:8000/api/v1/health
```

Open **[ARAN AI](http://localhost:5173)**. The backend automatically runs Alembic migrations and synchronizes the local knowledge catalog. The health check verifies database connectivity.

To stop the services while keeping the database, run `docker compose stop`. To restart them, run `docker compose up -d --wait`. Avoid `docker compose down -v` if you need the stored data.

### Enable local Qwen3 responses

The optional Ollama profile runs locally without a paid API key. Set `LLM_ENABLED=true`, `OLLAMA_URL=http://ollama:11434` and `OLLAMA_MODEL=qwen3:4b-instruct` in the root `.env`. Then run the following from the repository root.

```bash
docker compose --profile llm up -d ollama
docker compose exec ollama ollama pull qwen3:4b-instruct
docker compose --profile llm up -d --wait
```

Use `docker compose --profile llm stop` to stop the complete stack. If the model is busy, unavailable or produces an unsupported answer, ARAN can return controlled guidance. CPU inference can take tens of seconds.

### Existing Ubuntu demo setup

On the configured project workstation, use the commands below instead of the standard Compose stack. Both use frontend port 5173. The demo has a separate database volume, uses API port 18000 and expects local Ollama on port 11439. The launcher can start the existing installation under `~/.local/share/aran-ollama-0.13.5`.

```bash
bash ops/start-demo.sh
curl -fsS http://localhost:18000/health
```

Use `bash ops/start-demo.sh --build` after source changes and `bash ops/start-demo.sh stop` to stop the web services. The launcher leaves native Ollama running.

## Using ARAN AI

1. Open a new conversation. For a demonstration, use a fictional incident such as “I noticed an unauthorized payment of ₹4,500 yesterday.”
2. Review immediate safety guidance and confirm or correct the proposed category. You can ask reporting questions at any point.
3. Add the platform, approximate time, actions taken and available evidence. Say “unknown” or “skip” when appropriate.
4. To dictate, choose a language, press **Speak**, allow microphone access and press **Stop**. Review names, amounts and negations before sending. Tamil dictation is experimental.
5. Review any extracted evidence fields. A suggestion stays unconfirmed until you accept it.
6. Open **Review report** and edit the draft. If incident details changed, choose **Keep draft** or **Use latest** for each difference, then **Update draft**. Review again before confirming.
7. Use **Save as PDF** or copy the filing details. Previously downloaded files do not update automatically.

### Checking a reported loss

Describe one loss at a time. ARAN can read “I lost ₹1.2 lakh in an investment scam” as ₹1,20,000, “PhonePe scam la 8k pochu” as ₹8,000 and “12 ஆயிரம் ரூபாய் இழந்தேன்” as ₹12,000. Ask “How much did I lose?” to check the current value. To correct it, say “Sorry, my loss was 6.2k.”

For two to six separate losses, try “I lost ₹2500 and then ₹1800 in a UPI scam”, “2k pochu, apram 3k pochu” or “₹2500 இழந்தேன், பிறகு ₹1400 இழந்தேன்”. ARAN shows a calculation for review. You can ask “Total evlo?” immediately afterward to see it again.

**Check the total before saving it.** For the first example, say “My total loss was INR 4300” to record the amount. A simple “yes” after the calculation leaves the loss unchanged. “I lost another ₹1200” uses the currently recorded loss as its starting point. Unsaved calculations do not accumulate.

ARAN records one loss total per incident. It cannot independently verify whether two transactions are distinct or reconcile refunds. For mixed payments, uncertain amounts or unsupported wording, give the verified total separately. Earlier reports are not recalculated automatically.

## Project structure

```text
AranAI/
├── frontend/                  React, TypeScript, Vite and Tailwind CSS
│   ├── src/
│   │   ├── features/          Chat, evidence and report interfaces
│   │   ├── pages/             Home and conversation screens
│   │   ├── services/          API clients and explicit mock mode
│   │   └── test/              Vitest and component tests
│   ├── public/                Fonts, voice workers and third-party licenses
│   └── scripts/               Voice asset setup and verification
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI entry point
│   │   ├── api/v1/            Versioned routes
│   │   ├── agent/             Conversation state, intent and extraction
│   │   ├── ml/                Classifier and trusted model artifacts
│   │   ├── knowledge/         Reviewed guidance and retrieval
│   │   ├── llm/               Ollama, context and response validation
│   │   ├── documents/         Document extraction and OCR sandbox
│   │   ├── services/          Ownership, incident records, reports and PDFs
│   │   ├── core/              Configuration and error handling
│   │   ├── db/                Database connections and sessions
│   │   ├── models/            SQLAlchemy models
│   │   └── schemas/           Pydantic contracts
│   ├── alembic/               Database migrations
│   ├── ml/                    Training data, experiments and evaluation
│   ├── tests/                 pytest suite
│   └── checks/                Browser and integration checks
├── ops/                       Demo, HTTPS rehearsal and recovery scripts
├── .env.example               Configuration template
├── docker-compose.yml         Local services
└── README.md
```

## How the assistant works

FastAPI checks session ownership, validates the message and filters sensitive values. The agent restores the incident context from PostgreSQL and decides whether the user is describing an incident, correcting a fact or asking a question.

The [prototype-2 classifier](backend/app/ml/artifacts/manifest.json) uses character TF-IDF and Multinomial Naive Bayes. A scope check and a family threshold allow it to abstain. The assistant retrieves guidance from the [reviewed catalog](backend/app/knowledge/catalog.json). Optional Qwen3 generation receives bounded context and must pass output validation. The backend controls saved facts, permissions, evidence confirmation and report approval.

### Main API routes

Paths are relative to `/api/v1`. Keep the anonymous session cookie for requests to the same incident.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Check application and database health |
| POST | `/incidents` | Start an incident |
| GET, PATCH, DELETE | `/incidents/{id}` | Read, edit or delete an owned incident |
| GET, POST | `/incidents/{id}/messages` | Read history or send a message |
| POST | `/incidents/{id}/classification/confirm` | Confirm the category |
| POST | `/incidents/{id}/evidence` | Upload evidence for review |
| GET, POST, PATCH, DELETE | `/incidents/{id}/report` | Manage the editable worksheet |
| POST | `/incidents/{id}/report/confirm` | Confirm a reviewed worksheet |

For interactive API documentation, enable `ARAN_DEBUG=true` only in local development, recreate the backend and visit [Swagger UI](http://localhost:8000/docs).

## Testing

From the repository root, run the frontend checks and production build.

```bash
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

For backend development, use Python 3.12 and uv. OCR and PDF tests also need the native packages listed in the [backend Dockerfile](backend/Dockerfile), including Tamil fonts and Tesseract language data.

```bash
cd backend
uv sync --frozen --extra test
.venv/bin/python -m pytest
cd ..
```

PostgreSQL integration tests require a dedicated disposable database. Set `TEST_DATABASE_URL` to its private SQLAlchemy URL. In a test-only shell, run the following from the repository root. Never point these commands at a database containing user records.

```bash
cd backend
export DATABASE_URL="${TEST_DATABASE_URL:?Set an isolated PostgreSQL test URL first}"
export LLM_ENABLED=false
.venv/bin/alembic upgrade head
.venv/bin/python -m pytest
```

For browser checks, start the isolated Ubuntu demo and run the following from the root. Chrome, Poppler and uv are required. The checks create synthetic incidents in the demo database.

```bash
uv run --no-project --with playwright==1.66.0 bash ops/check-worksheet.sh
```

## Deployment

The [release Compose configuration](ops/compose.release.yml) runs a separate loopback-only HTTPS rehearsal with restricted database permissions, a migration job and a same-origin frontend. It uses synthetic data. The local rehearsal passed. Public deployment still requires managed TLS, private networking, credential rotation, off-host backups, monitoring, capacity testing and independent security and language review.

<details>
<summary>Run the isolated HTTPS rehearsal</summary>

Use Docker Desktop, Chrome, OpenSSL, the backend test environment, prepared voice assets and the existing local Ollama service. Run from the repository root. For a **new** rehearsal database only, initialize a private directory once and retain its location for later runs.

```bash
export ARAN_RELEASE_DIR="$(bash ops/init-rehearsal.sh)"
```

For an existing database, reuse the original directory. Do not generate replacement credentials. The self-signed localhost certificate lasts two days. Never use it for public traffic.

```bash
rc=(docker compose --env-file /dev/null -p aranrc -f ops/compose.release.yml)
"${rc[@]}" config --quiet
"${rc[@]}" build backend frontend
"${rc[@]}" up -d --no-build --wait
uv run --no-project --with playwright==1.66.0 bash ops/check-release.sh
"${rc[@]}" stop
```

The check verifies HTTPS, browser sessions, OCR, report revisions, live generation and restoration into an isolated temporary PostgreSQL cluster. The restore drill does not retain a backup. Keep database and backend ports private. The proxy is trusted only within the dedicated networks.

</details>

## Troubleshooting

| Symptom | What to check |
|---|---|
| Frontend cannot reach the API | Check `docker compose ps`, the health URL, CORS and the API port. Rebuild the frontend after changing Vite settings. |
| Database login fails | Changing `.env` does not change the password of an existing PostgreSQL volume. Use the original credentials or rotate them deliberately. |
| Voice typing is unavailable | Use localhost or HTTPS, allow the microphone, run `voice:check` and rebuild the frontend if assets were missing. |
| Responses use fallback guidance | Check `LLM_ENABLED`, local Ollama availability and `docker compose exec ollama ollama list`. |
| Report changed in another tab | Select **Review latest version**. If prompted, update the incident details first. Compare each edit and choose **Keep my text** or **Use saved value**, then **Save draft** or **Done**. Unsaved text stays in this tab only and is lost on reload. |

## Privacy and limitations

- Never share passwords, OTPs, PINs, CVVs, recovery codes, authentication tokens or full financial identifiers. Redact documents before uploading. Automated filtering can miss sensitive details.
- Voice audio is processed in the browser. A transcript is sent when you submit it. The backend stores permitted conversation and incident data in PostgreSQL.
- Keep `.env`, credentials and private reports outside Git. Every `VITE_` variable is public in the browser bundle.
- Classification and guidance can be wrong. Review all dates, amounts, evidence and official links. Synthetic tests do not establish real-world accuracy.

## Data and licenses

The classifier uses project-authored examples and benchmark data. [CLINC150](https://github.com/clinc/oos-eval) by Larson et al. ([CC BY 3.0](https://github.com/clinc/oos-eval/blob/828f8093932c8fe6ca7936c3d2e52903b1c523de/LICENSE)) supplies ordinary queries for scope checks. [BANKING77](https://aclanthology.org/2020.nlp4convai-1.5/) by Casanueva et al. ([CC BY 4.0](https://github.com/PolyAI-LDN/task-specific-datasets/blob/57ec275d8078af65b7731c2a98be812d844a6d6b/LICENSE)) is used for external evaluation. Selected extracts were filtered, deduplicated and relabelled. See the [source manifest](backend/ml/phase41/dataset.json) and [training split manifest](backend/ml/phase42/manifest.json).

Third-party [voice licenses](frontend/public/licenses/) and the [Tamil font license](frontend/public/fonts/Noto-LICENSE.txt) remain with the project. No repository-wide open-source license has been specified.
