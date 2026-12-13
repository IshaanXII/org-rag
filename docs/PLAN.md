# Project Plan — Organization-wide Multi-Agent RAG System

> This plan file is kept separately from the implementation, as required by the project brief.
> It captures the brainstorming output: goals, options, decisions, milestones, test plan, and
> risks.

## 1. Problem and desired outcomes

A large organization needs one assistant that can answer questions using documents owned by
different departments, without leaking department-confidential material. Employees should not
need to know which knowledge base holds the answer, and administrators need a simple way to
ingest documents, assign access levels, and manage users.

Success means:

- One chat interface for every department.
- Correct cross-department routing and cited answers.
- Public / company / department-only documents are enforced by the backend.
- Answers are markdown, copyable, downloadable, and usable on mobile.
- One-command Docker deployment with durable storage.

## 2. Assumptions

- Documents are PDF, DOCX, TXT, or MD. Scanned PDFs are OCR-processed before upload.
- The organization uses an OpenAI or Google Gemini API account; models are configurable.
- Metadata volume is modest (departments, users, documents, conversations), so SQLite is
  acceptable for v1.
- The same authenticated user base is trusted to read `public` and `internal` documents.
- Department membership comes from the organization's directory in a real deployment; here an
  administrator manages memberships in the app.
- The app is deployed on an internal network behind TLS for production PWA installation.

## 3. Constraints

- Must remain understandable and testable by a small team.
- Access control must not depend on prompt compliance.
- The Docker stack must run on a developer laptop; heavyweight Milvus is therefore optional.
- LLM calls must be batched and bounded to control cost.

## 4. Options considered

| Decision | Options | Chosen | Why |
| --- | --- | --- | --- |
| Overall architecture | Single RAG index; per-department separate apps; central router with department agents | **Central router + department agents** | Keeps one interface while isolating knowledge ownership and routing logic |
| Access control | Filter search results in prompts; metadata filters in vector DB | **Metadata filters** | Prompt-only control is not secure; filters are enforceable and testable |
| Vector strategy | One shared store; one store per department; per-department namespaces across multiple providers | **Per-department namespaces across ChromaDB, Qdrant, pgvector** | Satisfies isolation and diversity requirements; one provider outage does not stop every department |
| Orchestration | LangGraph; CrewAI; custom OpenAI-compatible tool calling | **Custom tool-calling loop** | Lowest complexity for seven fixed agents; explicit authorization boundary |
| UI | Native mobile app; responsive web only; PWA | **PWA** | Installable, single codebase, offline shell, no app-store overhead |
| Ingestion | Synchronous; background queue | **Synchronous for v1** | Simpler demo; queue documented as a scaling step |
| Metadata DB | PostgreSQL; SQLite | **SQLite by URL, PostgreSQL-ready** | Zero-ops default; `DATABASE_URL` can switch later |
| Deployment | Manual services; Docker Compose | **Single app image + two vector services via Compose** | Reproducible and portable |

## 5. Selected architecture (summary)

- FastAPI backend with JWT auth, SQLAlchemy metadata, synchronous ingestion, and a stateless
  chat endpoint.
- React + TypeScript PWA with login, chat, conversation history, markdown rendering, source
  citations, copy/download, and an admin console.
- Orchestrator uses one tool per department; each tool applies the caller's allowed visibility
  set before querying that department's vector store.
- A synthesis agent receives globally numbered evidence blocks and writes the final answer;
  the API returns structured sources separately.
- Seeded departments: HR (Chroma), Finance (Qdrant), Legal (pgvector), IT (Qdrant), Operations
  (pgvector), Marketing (Chroma), Sales (Chroma).
- Docker Compose runs the app, Qdrant, and pgvector; ChromaDB and uploads persist in the app
  volume.

## 6. Work breakdown

### Phase 1 — Discovery and design

- [x] Extract functional and non-functional requirements from the brief.
- [x] Research orchestration frameworks, vector stores, LLM options, PWA strategy.
- [x] Write the research document (`docs/RESEARCH.md`).
- [x] Write the architecture and RBAC design (`docs/ARCHITECTURE.md`).
- [x] Write the comprehensive build prompt (`docs/PROMPT.md`).
- [x] Keep this plan as a separate markdown deliverable.

### Phase 2 — Backend foundation

- [x] Configuration, data directories, SQLite/SQLAlchemy setup.
- [x] User, department, document, conversation, and message models.
- [x] JWT login, password hashing, admin guard, visibility derivation.
- [x] Seed defaults (seven departments, admin) and optional demo users.
- [x] Health endpoint and OpenAPI docs.

### Phase 3 — Ingestion and retrieval

- [x] PDF/DOCX/TXT/MD extraction with clear failure messages.
- [x] Boundary-aware overlapping chunking.
- [x] OpenAI-compatible embedding service with batching (OpenAI or Gemini).
- [x] ChromaDB provider with per-department collections.
- [x] Qdrant provider with payload filters.
- [x] pgvector provider with per-department tables and SQL filters.
- [x] Provider factory and strict deletion semantics.
- [x] Upload API, document listing/deletion, bulk ingest CLI.

### Phase 4 — Multi-agent reasoning

- [x] One department agent per knowledge base with a generated tool schema.
- [x] Router tool loop with step cap and warning handling.
- [x] Parallel cross-department fallback.
- [x] Evidence de-duplication, per-document cap, global numbering.
- [x] Synthesis prompt enforcing citations, conflict handling, and injection resistance.
- [x] Structured sources + agents used + warnings returned to the client.

### Phase 5 — Frontend and mobile

- [x] Login, protected routes, admin-only route.
- [x] Chat UI with conversation list and optimistic messages.
- [x] Markdown rendering with tables and code.
- [x] Expandable source citations with visibility badges.
- [x] Copy and `.md` download actions.
- [x] Responsive layout and mobile drawer.
- [x] Installable PWA with manifest, icons, and cached app shell.
- [x] Admin console for documents, departments, and users.

### Phase 6 — Packaging and verification

- [x] Install backend dependencies and run pytest — 19 passed (includes Gemini provider tests).
- [x] Type-check and build the frontend — `tsc --noEmit`, Vite build, and PWA assets emitted.
- [x] Smoke-test backend endpoints — health, login, `/auth/me`, 7 departments, SPA root, and a
      Chroma add/query/delete cycle with visibility filtering.
- [x] Validate Docker configuration and build — `docker compose config` passes, the multi-stage
      image builds, and all three services run healthy.
- [x] Smoke-test providers through Docker — Chroma locally, plus Qdrant and pgvector both from
      the host and from inside the app container, including visibility-filtered queries and
      cleanup.
- [x] End-to-end pipeline with a deterministic mock model — upload → embed → Chroma → routing
      tool call → synthesis → cited sources.
- [x] Write the main README and usage walkthrough.
- [x] Add an OpenAI-compatible provider switch for Google Gemini (key/base URL, reasoning
      effort, embedding dimensions, and tool-call thought-signature preservation).
- [x] Live Google Gemini verification with `gemini-3.5-flash-lite` — native and
      OpenAI-compatible auth, embeddings, tool calling, all 12 sample documents ingested into
      25 vectors, live RBAC/chat scenarios, Qdrant outage degradation, and admin
      upload → retrieve → delete.
- [x] Re-ran backend tests after the provider work — 19 passed.

Live status (December 2026): the sample corpus is loaded and the manual API acceptance matrix
passes on the free Google Gemini tier. No implementation step remains; rotate any API key that
was shared in chat before publishing the project, and use a paid key if higher quotas or Flash
model quality are required.

## 7. Test plan

### Automated

| Area | Test | Expected |
| --- | --- | --- |
| Chunking | Empty, short, long, overlap, paragraph preference | No empty chunks; bounded length; shared context |
| RBAC helper | Employee, member, non-member, admin | Exact allowed visibility lists |
| Evidence | De-duplication, per-document cap, global limit | Highest score wins; ≤3 chunks/document; ≤10 total |
| Sources | Numbering and snippet length | Sequential `[n]`; snippets capped at 500 chars |
| Intent | Small talk vs organization questions | Correctly routes fallback |
| Frontend | `tsc --noEmit` + production build | No type errors; PWA assets emitted |
| Backend | Import and health endpoint | App starts; `/api/health` returns ok |

### Manual acceptance matrix (with sample documents)

| Scenario | User | Expected |
| --- | --- | --- |
| Leave policy | `employee@company.com` | HR public document cited |
| Expense reimbursement | `employee@company.com` | Finance internal document cited |
| Travel + expense cross-department | `employee@company.com` | Both Operations and Finance sources cited |
| Compensation bands | `employee@company.com` | No HR department-only source; answer unavailable |
| Compensation bands | `hr.member@company.com` | HR department-only source cited |
| Contract playbook | `finance.member@company.com` | No Legal department-only source |
| Contract playbook | `legal.member@company.com` | Legal department-only source cited |
| Admin uploads a document | `admin@company.com` | Document indexed and immediately retrievable |
| Qdrant stopped | Any user | Finance/IT warning; Chroma/pgvector answers still work |

Live verification status: leave policy, expense reimbursement, travel + expense cross-department,
compensation denial/access, contract-playbook denial/access, Qdrant outage degradation, and
admin upload → retrieve → delete passed against the real Gemini API. A headless Chrome UI smoke
also passed: employee login, conversation history, cited sources with visibility badges, copy and
`.md` download, PWA service-worker registration, mobile sidebar layout, and the admin console
(7 departments / 12 documents / 5 users). Physical-device PWA installation remains an environment
check.

## 8. Demo script

1. `docker compose up --build` and open `http://localhost:8000`.
2. Sign in as admin; upload 2–3 `sample_documents` files with different visibility levels.
3. Sign out; sign in as `employee@company.com`; ask about leave, expenses, and compensation.
   Confirm the compensation question does not expose the HR-only document.
4. Sign in as `hr.member@company.com`; ask the compensation question again; confirm the source
   appears.
5. Ask a cross-department question such as "What limits apply to international travel and
   meals?" and inspect the Finance + Operations citations.
6. Open Sources, copy the answer, download the `.md` file.
7. Install the PWA from the browser on a phone (HTTPS or localhost) and repeat a question.
8. Open the admin console; create a user, toggle a user's status, and delete a document.

## 9. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Prompt injection in a document | Misleading output or data exposure | Evidence delimited as data; no restricted chunks in prompt; RBAC at query time |
| A vector service outage | Partial answer quality | Per-department providers; warnings; other agents continue |
| OpenAI outage or key missing | Assistant unusable | Clear 502/config error; health endpoint; retries in client |
| Gemini free-tier daily quota | Chat stops with HTTP 429 until reset | Use Flash-Lite, switch to an unused model, document quotas, and use a paid key for production |
| Hallucinated policy details | Employee action on false information | Evidence-only synthesis; mandatory citations; conflict disclosure |
| Duplicate documents | Retrieval noise and cost | Admin list; strict delete; CLI `--force` replaces |
| Costs grow with corpora | Budget overrun | Chunk cap, top-k caps, evidence cap, batching; usage can be monitored externally |
| SQLite contention as usage grows | Write latency | Switch `DATABASE_URL` to PostgreSQL and add migrations; roadmap |
| PWA requires HTTPS for install | No install prompt on plain HTTP LAN | Serve behind TLS reverse proxy; README notes this |
| Vendored vector divergence | Ghost results | Delete vectors before metadata; 502 on failure; no backend migration endpoint |
| Stale admin password after first boot | Weak production credential | Set `ADMIN_PASSWORD` before first launch; change-password API; admin reset API |

## 10. Decisions log

| ID | Decision | Date |
| --- | --- | --- |
| D1 | FastAPI + React PWA chosen over native mobile app | Build start |
| D2 | Custom tool-calling orchestration chosen over LangGraph/CrewAI | Build start |
| D3 | Seven seeded departments; three visibility levels | Based on brief |
| D4 | Polyglot vector layer: ChromaDB + Qdrant + pgvector | Based on brief's diversity requirement |
| D5 | RBAC enforced via metadata filters, not prompts | Security review |
| D6 | Global citation numbering for all departments | Citation reliability |
| D7 | Synchronous ingestion for v1 | Scope control |
| D8 | SQLite metadata by default, PostgreSQL-compatible URL | Deployment simplicity |
| D9 | Google Gemini supported through its OpenAI-compatible endpoint | Reuses the existing client and tool-calling loop |
| D10 | Use Gemini 3.5 Flash-Lite for the free-tier live demo | Flash models can be limited to ~20 requests/day; Flash-Lite has a larger free allowance |

## 11. Out of scope for v1 / future work

- SSO/OIDC and automatic directory group sync.
- Background ingestion queue with OCR and malware scanning.
- Native mobile wrapper.
- Streaming answers and voice input.
- Hybrid search and reranking.
- Milvus deployment profile.
- Full audit log and analytics dashboards.
- Automated RAG evaluation (RAGAS/golden set).

## 12. Definition of done

- The Docker stack builds and runs with a valid `.env`.
- All documented user journeys pass in a browser and on a mobile viewport.
- Automated tests and the frontend production build pass.
- Research, architecture, prompt, and plan documents are present and consistent with the code.
- README contains setup, credentials, RBAC explanation, demo steps, and security notes.
