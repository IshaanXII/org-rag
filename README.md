# OrgRAG — Organization-wide Multi-Agent RAG System

A single, access-aware knowledge assistant for the whole organization. Employees ask questions
in natural language; specialist department agents search the right knowledge bases; a
synthesizer writes one cited markdown answer. Administrators manage departments, documents,
users, and document-level visibility.

Built with **FastAPI · OpenAI / Google Gemini · ChromaDB · Qdrant · PostgreSQL/pgvector · React PWA · Docker**.

> The documents in `sample_documents/` are fictional and exist only for demonstration.

## Live demo

**Live demo:** https://orgrag.onrender.com

**Source:** https://github.com/IshaanXII/org-rag

The free Render deployment runs the complete three-vector-store stack inside one container:
ChromaDB embedded, Qdrant in local mode, and PostgreSQL/pgvector via `pgserver`. The 12-document
demo corpus is bundled with precomputed embeddings, so cold starts do not spend Gemini quota.
The demo database is ephemeral and is reseeded whenever the instance restarts.

Demo employee accounts are listed below. The hosted admin password is stored as a Render secret
and is not published in this repository.

For the full multi-container version with persistent volumes, use Docker Compose below.

## Features

- **Multi-agent routing** — a tool-calling orchestrator consults one or more department agents,
  then a separate synthesizer writes the final answer.
- **Document-level RBAC** — `public`, `internal` (all employees), and `department` (members +
  admins only) visibility enforced inside vector queries, not by prompt.
- **Seven seeded departments** — HR, Finance & Accounts, Legal & Compliance, IT, Operations,
  Marketing, and Sales.
- **Polyglot vector layer** — per-department isolation across ChromaDB, Qdrant, and
  PostgreSQL/pgvector. A single backend outage degrades only its departments and surfaces a
  warning.
- **Cited markdown answers** — numbered citations, expandable sources with visibility badges,
  relevance scores, copy, and `.md` download.
- **Admin console** — create departments/users, assign membership, upload PDF/DOCX/TXT/MD with
  a chosen visibility, list and delete documents.
- **Installable mobile PWA** — manifest, icons, service worker app-shell caching, responsive
  drawer layout, safe-area support.
- **One-command Docker deployment** — app + Qdrant + pgvector with persistent volumes, startup
  seeding, and a health check.
- **Free hosted profile** — a single Render Docker container with embedded Chroma, Qdrant, and
  PostgreSQL/pgvector, precomputed demo embeddings, and automatic reseeding.
- **Tested core** — chunking, RBAC derivation, evidence selection, citation building, intent
  detection, rate-limit retry, plus a full frontend type-check/build.

## Architecture at a glance

```text
Employee (React PWA)
      │  HTTPS + JWT
      ▼
FastAPI ── Auth/RBAC ── Metadata DB (SQLite)
   │
   ├── Admin APIs ── Ingestion: PDF/DOCX/TXT/MD → chunks → embeddings → vector store
   │
   └── Chat
        └── Orchestrator agent (OpenAI-compatible tool calling, one tool per department)
             ├── HR agent ────────► ChromaDB
             ├── Finance agent ───► Qdrant
             ├── Legal agent ─────► PostgreSQL + pgvector
             ├── IT agent ────────► Qdrant
             ├── Operations agent ► PostgreSQL + pgvector
             ├── Marketing agent ─► ChromaDB
             └── Sales agent ─────► ChromaDB
                    │
                    ▼
             Synthesis agent → cited markdown answer + sources
```

Read the full design in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Technology research and
rationale are in [docs/RESEARCH.md](docs/RESEARCH.md). The separate brainstorming plan is
[docs/PLAN.md](docs/PLAN.md), and the complete build prompt is [docs/PROMPT.md](docs/PROMPT.md).

### Access model

| Role | Any department's `public` | Any department's `internal` | Own department `department` | Other departments' `department` |
| --- | --- | --- | --- | --- |
| Signed out | — | — | — | — |
| Employee | Yes | Yes | only if a member | No |
| Admin | Yes | Yes | Yes | Yes |

Every vector query receives an explicit allowed-visibility list derived from the authenticated
user. A direct question cannot override it.

## Quick start (Docker — recommended)

Requirements: Docker Desktop with Compose, and either an OpenAI API key or a free Google AI
Studio (Gemini) API key.

```powershell
git clone https://github.com/IshaanXII/org-rag.git
cd org-rag
Copy-Item .env.example .env
```

Edit `.env` and set at minimum a provider, its key, `SECRET_KEY`, and `ADMIN_PASSWORD`.

OpenAI:

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
SECRET_KEY=<long random value>
ADMIN_PASSWORD=<strong password>
```

Google Gemini (free tier):

```dotenv
LLM_PROVIDER=google
GOOGLE_API_KEY=<key from https://aistudio.google.com/apikey>
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_CHAT_MODEL=gemini-3.5-flash-lite
OPENAI_EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=1536
LLM_REASONING_EFFORT=low
SECRET_KEY=<long random value>
ADMIN_PASSWORD=<strong password>
```

Gemini is used through Google's OpenAI-compatible endpoint, so no additional SDK is required.
The free tier has rate limits, model availability can change, and free-tier content may be used
to improve Google products. Flash-Lite is recommended for free-tier demos: some Flash models are
limited to roughly 20 requests/day, while Flash-Lite has a larger daily allowance. If a model
returns HTTP 429, switch `OPENAI_CHAT_MODEL` to another unused model or wait for the daily reset.
If you switch embedding models after ingesting documents, clear the vector collections and
re-ingest: embeddings from different models are not comparable.

Then:

```powershell
docker compose up --build
```

Open **http://localhost:8000** and sign in with the admin account from `.env`
(`ADMIN_EMAIL` / `ADMIN_PASSWORD`).

Add the demo users (optional, useful for testing RBAC):

```powershell
docker compose exec app python -m app.seed --demo
```

### Demo credentials

| Account | Password | Role | Department membership |
| --- | --- | --- | --- |
| `admin@company.com` | from `ADMIN_PASSWORD` | Admin | all (implicit) |
| `employee@company.com` | `Employee123!` | Employee | none |
| `hr.member@company.com` | `Member123!` | Employee | Human Resources |
| `finance.member@company.com` | `Member123!` | Employee | Finance & Accounts |
| `legal.member@company.com` | `Member123!` | Employee | Legal & Compliance |

> Set `ADMIN_PASSWORD` to a strong value before the first boot. After boot, changing the
> environment variable does not update an existing account; use the password change/reset APIs
> instead.

## Free hosted demo (Render)

The repository includes a Render Blueprint and a self-contained hosted image. It exists because
free hosting provides one 512 MB container, not a Docker Compose stack.

1. Push this repository to GitHub (public, for an assignment).
2. In [Render](https://render.com), choose **New → Blueprint** and connect the repository.
3. Render reads [`render.yaml`](render.yaml) and asks for two secrets:
   - `GOOGLE_API_KEY` — the free Gemini key from AI Studio.
   - `ADMIN_PASSWORD` — a strong password used only for the hosted admin account.
4. Deploy. The first build takes a few minutes. The service URL is shown in the dashboard.
5. Open the live URL and sign in with the demo accounts below.

The hosted image is [`Dockerfile.render`](Dockerfile.render). It runs all three stores in one
container:

- ChromaDB persistent client in `/tmp/orgrag/data/chroma`
- Qdrant embedded local mode in `/tmp/orgrag/qdrant`
- PostgreSQL + pgvector from the `pgserver` wheel in `/tmp/orgrag/pg`

`backend/app/hosted_seed.json` contains the 12 sample documents, 25 chunks, and their
embeddings. On startup, `HOSTED_DEMO=1` seeds the users and corpus without calling Gemini.
`HOSTED_RESET=1` wipes the ephemeral demo data first, so every restart is clean.

Free-tier limitations:

- The service sleeps after 15 minutes without traffic; the first request takes about a minute to
  wake it, plus a few seconds to reseed.
- Local files and admin uploads are lost on restart. Use the Docker Compose stack when data must
  persist.
- Gemini free tier enforces requests-per-minute limits. The orchestrator retries 429 responses
  with the provider's retry delay and returns a friendly message if the daily quota is exhausted.

## Try it with the sample documents

Upload files through **Admin console → Documents** (choose department and visibility), or ingest
them from the command line inside the app container:

```powershell
docker compose exec app python -m app.ingest_cli --department hr --visibility public sample_documents/hr/leave_policy_public.md
docker compose exec app python -m app.ingest_cli --department hr --visibility internal sample_documents/hr/onboarding_checklist_internal.md
docker compose exec app python -m app.ingest_cli --department hr --visibility department sample_documents/hr/compensation_bands_department.md
docker compose exec app python -m app.ingest_cli --department finance --visibility internal sample_documents/finance/expense_reimbursement_internal.md
docker compose exec app python -m app.ingest_cli --department finance --visibility department sample_documents/finance/q3_budget_summary_department.md
docker compose exec app python -m app.ingest_cli --department legal --visibility internal sample_documents/legal/data_privacy_guide_internal.md
docker compose exec app python -m app.ingest_cli --department legal --visibility department sample_documents/legal/contract_playbook_department.md
docker compose exec app python -m app.ingest_cli --department it --visibility internal sample_documents/it/vpn_remote_access_internal.md
docker compose exec app python -m app.ingest_cli --department operations --visibility internal sample_documents/operations/travel_booking_internal.md
docker compose exec app python -m app.ingest_cli --department marketing --visibility public sample_documents/marketing/brand_guidelines_public.md
docker compose exec app python -m app.ingest_cli --department sales --visibility internal sample_documents/sales/discount_approval_internal.md
```

The full mapping is in [sample_documents/README.md](sample_documents/README.md).

### Suggested demo questions

1. **Employee account:** "What is our leave policy and how do I request leave?" → HR public
   source cited.
2. **Employee account:** "What are the expense submission deadlines?" → Finance internal
   source cited.
3. **Employee account:** "What are the salary bands for level L4?" → no HR department-only
   source should appear.
4. **HR member:** ask the same salary-band question → HR department-only source cited.
5. **Any employee:** "What limits apply to international travel, flights, and meals?" → both
   Operations and Finance sources, demonstrating cross-department routing.
6. Open **Sources**, copy the answer, and download the `.md` file.

## Local development

### 1. Vector services

```powershell
cd org-rag
docker compose up -d qdrant db
```

ChromaDB is embedded and needs no service. Qdrant and pgvector are needed by the departments
assigned to them.

### 2. Backend

```powershell
cd org-rag
Copy-Item .env.example .env
# edit .env: set LLM_PROVIDER and the matching OPENAI_API_KEY or GOOGLE_API_KEY

cd backend
python -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass   # if activation is blocked
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
python -m app.seed --demo
uvicorn app.main:app --reload --port 8000
```

- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/health

On Windows, if `python -m app.seed` cannot find the `.env`, confirm you are running from the
`backend` directory; settings also read `../.env`.

### 3. Frontend dev server

```powershell
cd org-rag\frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to FastAPI on port 8000.

Node 18+ works locally: the PWA toolchain pins `workbox-build` 7.3.0 because 7.4 requires
Node 20. The Docker web stage uses Node 20.

### 4. Production-style single server

```powershell
cd org-rag\frontend
npm run build
```

Restart the backend (it detects `frontend/dist` at startup) and open
http://localhost:8000 — FastAPI serves both the API and the PWA.

## Configuration

All settings use environment variables (see `.env.example`).

| Variable | Default | Notes |
| --- | --- | --- |
| `LLM_PROVIDER` | `openai` | `openai` or `google` (Gemini via its OpenAI-compatible API) |
| `OPENAI_API_KEY` | — | Required when `LLM_PROVIDER=openai`; used for chat and embeddings |
| `GOOGLE_API_KEY` | — | Required when `LLM_PROVIDER=google`; free key from AI Studio |
| `OPENAI_BASE_URL` | provider default | Optional API gateway override; Google defaults to `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `SECRET_KEY` | dev value | Must be changed for any real deployment |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` | Any tool-calling chat model; use `gemini-3.5-flash-lite` for Google |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Use `gemini-embedding-001` for Google; must match `EMBEDDING_DIMENSIONS` |
| `EMBEDDING_DIMENSIONS` | `1536` | Qdrant collection / pgvector column size; 1536 is valid for both defaults |
| `LLM_REASONING_EFFORT` | `low` | Google only; lowers thinking latency and token use |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` / `ADMIN_NAME` | seeded admin | Applied only when the admin does not exist |
| `QDRANT_URL` | `http://localhost:6333` | Compose overrides to `http://qdrant:6333` |
| `PG_DSN` | `postgresql://rag:rag@localhost:5433/rag` | Compose overrides to the `db` service; host port 5433 avoids a local PostgreSQL on 5432 |
| `DATA_DIR` | `<repo>/data` | SQLite, ChromaDB, and uploads; Compose uses `/data` |
| `HOSTED_DEMO` | `false` | Enables the single-container Render profile and bundled corpus |
| `HOSTED_RESET` | `false` | Wipes ephemeral hosted data before reseeding; only for the demo profile |
| `QDRANT_LOCAL_PATH` | unset | Use embedded Qdrant at this path instead of a Qdrant server |
| `PG_EMBEDDED` | `false` | Start PostgreSQL/pgvector through `pgserver` instead of `PG_DSN` |
| `PG_DATA_DIR` | `<DATA_DIR>/pg` | Data directory for the embedded PostgreSQL profile |
| `MAX_UPLOAD_MB` | `25` | Upload size limit |
| `TOP_K` | `4` | Passages per consulted department |
| `MAX_AGENT_STEPS` | `4` | Orchestrator tool-loop cap |
| `CORS_ORIGINS` | localhost origins | Comma-separated |

## How it works

### Chat request

1. JWT identifies the user and department memberships.
2. The orchestrator sees the department tools and must call search tools rather than answer.
3. Each department agent embeds the query and searches only its vector namespace with
   `visibility ∈ {public, internal}` plus `department` when the user is a member/admin.
4. Evidence is de-duplicated, capped (3 per document, 10 total), and globally numbered.
5. The synthesis agent writes markdown with `[n]` citations.
6. Sources, agents consulted, warnings, and both messages are persisted and returned.

If no evidence is found, a parallel fallback searches every accessible department for
organization-related questions. Greetings and general knowledge skip retrieval. A failing
vector backend is reported as a warning without blocking other agents.

### Ingestion

Extension and size validation → text extraction → boundary-aware chunking → batched provider
embeddings → document metadata (flush for id) → vector upsert → commit. Failures roll back
metadata and remove the stored file; deletes remove vectors first so the database never
silently diverges from the stores.

### Admin and RBAC

- Only admins can upload, delete documents, create/delete departments, and manage users.
- Document visibility is chosen at upload time and stored in the vector payload.
- Department membership is managed per user in the admin console.
- Users can change their own password; admins can reset a password through
  `PATCH /api/admin/users/{id}` (Swagger UI at `/docs`).

## Project structure

```text
org-rag/
├── backend/
│   ├── app/
│   │   ├── agents/            # department agent, orchestrator, prompts
│   │   ├── rag/               # extraction, chunking, embeddings, vector stores
│   │   ├── routers/           # auth, chat, departments, admin
│   │   ├── services/          # ingestion
│   │   ├── main.py            # FastAPI app + PWA static serving
│   │   ├── models.py          # SQLAlchemy models
│   │   ├── security.py        # JWT, hashing, RBAC helpers
│   │   ├── seed.py            # idempotent admin/departments/demo users
│   │   ├── ingest_cli.py      # bulk ingestion
│   │   ├── hosted.py          # Render demo reset + precomputed corpus seeding
│   │   └── hosted_seed.json   # 12 documents / 25 chunks with embeddings
│   ├── tests/
│   ├── requirements.txt
│   ├── requirements-render.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/                   # React PWA: login, chat, admin
│   ├── public/                # PWA icons, favicon
│   ├── vite.config.ts         # PWA plugin + dev proxy
│   └── package.json
├── docs/
│   ├── RESEARCH.md
│   ├── ARCHITECTURE.md
│   ├── PLAN.md
│   └── PROMPT.md
├── sample_documents/          # fictional docs across all visibility levels
├── scripts/
│   ├── export_hosted_seed.py  # rebuild hosted_seed.json from a live corpus
│   └── render_start.sh
├── Dockerfile                 # full Docker Compose image
├── Dockerfile.render          # single-container free hosting image
├── docker-compose.yml
├── render.yaml                # Render Blueprint
├── .env.example
└── README.md
```

## Testing

Backend (21 tests):

```powershell
cd backend
pip install -r requirements-dev.txt
pytest -q
```

Frontend type-check and production build:

```powershell
cd frontend
npm run build
```

Manual RBAC and failure-isolation scenarios are listed in
[docs/PLAN.md](docs/PLAN.md#7-test-plan).

Live Google Gemini verification (December 2026, `gemini-3.5-flash-lite`): 12 sample documents
ingested into 25 vectors; employee leave/expense/travel questions, employee compensation denial,
HR-member compensation access, finance-member contract-playbook denial, legal-member contract
access, Qdrant outage degradation, and admin upload → retrieve → delete all passed.

A headless Chrome smoke test also passed: login, conversation history, cited sources with
visibility badges, copy and `.md` download, PWA service-worker registration, mobile sidebar
layout, and the admin console (7 departments / 12 documents / 5 users). Installing the PWA on a
physical phone still depends on serving the app over HTTPS (or localhost).

The single-container hosted profile was tested under Docker's 512 MB memory limit: all three
stores seeded 12 documents / 25 chunks, the container used about 180 MB, and employee leave,
expense, cross-department, and HR-only RBAC retrieval worked against Chroma, Qdrant, and
pgvector. Hosted 429 responses are now retried using the provider's retry delay.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `OPENAI_API_KEY is not configured` | Set `LLM_PROVIDER=openai`, add the key to `.env`, recreate the app |
| `GOOGLE_API_KEY is not configured` | Set `LLM_PROVIDER=google`, add a key from AI Studio, recreate the app |
| Gemini model not found / 404 | Free-tier model availability changes; list models at `https://generativelanguage.googleapis.com/v1beta/openai/models` and update `OPENAI_CHAT_MODEL` / `OPENAI_EMBEDDING_MODEL` |
| Gemini 429 "requests per day limit exceeded" | That model's free-tier daily quota is exhausted; switch `OPENAI_CHAT_MODEL` to an unused model such as `gemini-3.5-flash-lite`, recreate the app, or wait for the daily reset |
| Gemini 429 "requests per minute" | The app retries automatically with the provider's delay. If it still fails, wait about a minute between demo questions |
| Render first load takes ~1 minute | Free services sleep after 15 minutes; the first request wakes the container and reseeds the demo |
| Render data disappeared after a restart | Expected on the free plan: its filesystem is ephemeral. Use Docker Compose for persistence |
| Embedding dimension mismatch | Set `EMBEDDING_DIMENSIONS` to the model's output size, then clear and re-ingest; vectors from different models are incompatible |
| Finance/IT answers warn about Qdrant | Start it: `docker compose up -d qdrant` |
| Legal/Operations warn about pgvector | Start the `db` service; ensure the image is `pgvector/pgvector`, not plain Postgres. The container is published on host port **5433** so a native PostgreSQL on 5432 does not conflict |
| pgvector auth fails on 5432 | A local PostgreSQL is likely occupying 5432; use the Compose-mapped port 5433 or stop the native service |
| Upload returns 422 "No extractable text" | The PDF is scanned; OCR it before upload |
| PWA install prompt does not appear | Serve over HTTPS or `localhost`; the app must not be in a private-mode blocked context |
| Login stops working after restart | `SECRET_KEY` changed, invalidating old tokens; sign in again |
| 413 upload error | Increase `MAX_UPLOAD_MB` or split the document |
| Docker build fails at `npm ci` | `frontend/package-lock.json` is part of the project; if it is missing, run `npm install` in `frontend` and rebuild |

## Production and security checklist

- Set a strong `SECRET_KEY`, `ADMIN_PASSWORD`, and database password **before** first boot.
- Terminate TLS at a reverse proxy; PWA installation requires HTTPS outside localhost.
- Do not publish Qdrant/Postgres ports publicly; remove the `ports` entries and use internal
  networking. Change the default `rag` database credentials.
- Add SSO/OIDC, rate limiting, audit logging, malware scanning for uploads, and backups before
  a wide organizational rollout.
- Review retention for conversations and uploaded originals.
- Monitor provider usage; chunks, top-k, and evidence are capped to control cost.

## Documentation

- [docs/RESEARCH.md](docs/RESEARCH.md) — platform and technology research, comparisons, costs,
  security threats, evaluation approach.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — diagrams, agent roles, RBAC matrix, data model,
  API surface, failure isolation, deployment.
- [docs/PLAN.md](docs/PLAN.md) — the separate brainstorming plan and acceptance matrix.
- [docs/PROMPT.md](docs/PROMPT.md) — the comprehensive build prompt and acceptance criteria.

## License / usage

This is a reference project implementation. Sample documents, company names, policies, figures,
and credentials are fictional. Review and harden the security posture before real deployment.
