# Research and Technology Selection

This document records the platform research and technology decisions for the
organization-wide Multi-Agent RAG system. It is kept separately from the implementation so the
design rationale can be reviewed on its own, as required by the project brief.

## 1. Requirements distilled from the brief

| Requirement | Design implication |
| --- | --- |
| At least five departments with exclusive document sets | Seven departments are seeded; each owns its own vector namespace/collection |
| Three document access levels (public, company employees, department members) | Document-level visibility metadata + RBAC filtering at retrieval time |
| RBAC enforced through agents | Authorisation is applied inside the department retrieval agents, never left to prompt instructions |
| Each department has its own vector database | Per-department collection/table keyed by department slug |
| A variety of vector stores to avoid a common failure | Pluggable ChromaDB, Qdrant, and PostgreSQL/pgvector providers assigned per department |
| Agent(s) route questions to the appropriate store(s) | Tool-calling orchestrator with one search tool per department agent |
| Natural-language chat with markdown answers, print or save | React chat UI with GitHub-flavoured markdown rendering, copy, and `.md` download |
| Available preferably on mobile | Installable Progressive Web App (PWA) |
| Dockerizable for installation on any machine | Multi-stage Dockerfile + Docker Compose with vector services and persistent volumes |

## 2. Evaluation criteria

1. **Access isolation** — a leaked document is a harder failure than a weak answer.
2. **Correct routing** — cross-department questions must consult multiple knowledge bases.
3. **Operability** — a single `docker compose up` should produce a working system.
4. **Fault isolation** — one vector store failing must not take down the whole assistant.
5. **Cost and latency** — the system is used interactively across the organization.
6. **Developer velocity** — a small team must be able to extend it.
7. **Mobile delivery** — minimal overhead, no app-store release cycle.

## 3. Orchestration: why a custom tool-calling loop

| Option | Strengths | Weaknesses | Verdict |
| --- | --- | --- | --- |
| **Custom OpenAI-compatible tool-calling orchestrator** | Full control of the routing loop; RBAC enforced in tool handlers; transparent logs; few dependencies | Must implement retries and planning logic | **Selected** |
| LangGraph | Explicit state graphs, checkpointing, human-in-the-loop | More framework surface and state plumbing than seven fixed agents need | Good future option for long-running workflows |
| CrewAI / AutoGen | Role-based multi-agent abstractions | Opinionated prompts; harder to prove where access filters are applied | Rejected for v1 |
| LlamaIndex router/query engines | Rich RAG integrations and evaluators | Additional abstraction layer; less control over citation numbering | Rejected for v1 |

The chosen design has three clear roles:

1. **Orchestrator / router** — an LLM with one search tool per department. It must call tools
   rather than answer from its own knowledge.
2. **Department expert agents** — each owns one department knowledge base, its backend
   configuration, and the user's allowed visibility set.
3. **Answer synthesizer** — receives numbered evidence blocks from all consulted agents and
   writes one cited markdown answer.

This separation makes authorisation testable (the retrieval call receives an explicit allowed
visibility list) and keeps prompts narrower and more reliable.

## 4. Model and embedding selection

| Choice | Selected | Rationale |
| --- | --- | --- |
| Chat model | OpenAI `gpt-4o-mini` or Google `gemini-3.5-flash-lite` (configurable) | Reliable tool calling, low latency and cost; Gemini Flash-Lite has a much larger free-tier daily quota than Flash |
| Embeddings | OpenAI `text-embedding-3-small` or Google `gemini-embedding-001` @ 1536 dimensions | Good retrieval quality per dollar; dimensions are configurable and Gemini supports truncated dimensions |
| Alternatives | GPT-4o for difficult synthesis, Gemini 3.6/3.5 Flash for higher quality (lower free daily quota), Flash-Lite for a larger free daily quota, local Llama via an OpenAI-compatible endpoint, open-source BGE embeddings | Can be swapped through environment variables |

**Chunking:** 1,200 characters with 200-character overlap, preferring paragraph and sentence
boundaries. This keeps retrieval granular while preserving enough context for policy tables
and procedures. Each document is capped at 400 chunks to bound ingestion cost.

**Retrieval:** top 4 chunks per consulted department, at most 3 chunks from one document, and
at most 10 evidence blocks sent to the synthesizer. The cap prevents one verbose document from
crowding out other departments.

**No reranker in v1:** higher recall is achieved by consulting multiple departments and
synthesizing with citations. A cross-encoder reranker is a documented future improvement.

## 5. Vector database comparison

| Store | Deployment | Strengths | Trade-offs | Role in this project |
| --- | --- | --- | --- | --- |
| **ChromaDB** | Embedded in the app | Zero external service, persistent local storage, simple metadata filters | Single-process access patterns; less suited to very large clusters | HR, Marketing, Sales |
| **Qdrant** | Docker service | Fast HNSW search, rich payload filters, snapshots | Another service to operate | Finance, IT |
| **PostgreSQL + pgvector** | Docker service | Transactions, SQL joins, familiar operations, exact + approximate search | Index tuning and vacuum overhead | Legal, Operations |
| **Milvus** | Distributed cluster (etcd, object store) | Very large scale, multiple index types | Heavy footprint; overkill for a departmental corpus | Documented extension point; not provisioned by default |

**Polyglot strategy.** Each department stores only its slug-keyed collection/table in its
assigned backend. The application exposes a common `VectorStore` interface and a provider
factory. A failure or outage in one backend produces a warning for the affected departments
while other agents still answer. This directly addresses the brief's "save it from a common
failure" requirement.

**Why not use all four in v1?** Running Milvus standalone requires etcd and MinIO and
significantly increases the Docker footprint. Three production-relevant backends demonstrate
the polyglot design while keeping `docker compose up` practical on a laptop.

## 6. Application stack

| Layer | Technology | Why |
| --- | --- | --- |
| API | FastAPI + Uvicorn | Async-friendly, typed schemas, automatic OpenAPI docs |
| Persistence | SQLAlchemy 2 + SQLite (metadata) | Zero-ops relational store; can switch to PostgreSQL by URL |
| Auth | JWT (HS256) + passlib PBKDF2 | Stateless API auth without native build dependencies |
| Ingestion | pypdf, python-docx, UTF-8 text | Covers the required PDF/DOCX/TXT/MD formats |
| Frontend | React 18 + TypeScript + Vite | Fast iteration, strong markdown ecosystem |
| Markdown | react-markdown + remark-gfm | Tables, lists, links, and code blocks in answers |
| Mobile | vite-plugin-pwa | Installable on Android/iOS, offline app shell, no app store |
| Packaging | Multi-stage Dockerfile + Docker Compose | Single-image deployment with vector services |

### Why a PWA instead of a native mobile app?

- One codebase for desktop and mobile.
- Installable from the browser; no app-store review cycle.
- Service worker caches the app shell, so the interface launches quickly and shows a clear
  error if the network is unavailable.
- The product needs a chat UI, not device-specific APIs, so a native shell adds cost without
  user value.
- A native wrapper (Capacitor/React Native) can be added later against the same API.

## 7. Security research and decisions

| Threat | Mitigation implemented |
| --- | --- |
| Cross-department data leakage | Visibility filters are applied inside the vector query, based on the authenticated user's role and memberships |
| Prompt injection inside documents | Evidence is delimited as untrusted data; synthesis instructions explicitly ignore embedded instructions |
| Unauthorised ingestion | Department/document/user management endpoints require an admin JWT |
| Credential compromise | Short-lived JWT, password hashing (PBKDF2), account deactivation, password change API |
| Oversized or malicious uploads | Extension allow-list, configurable size limit, text-only extraction, chunk cap |
| Secret leakage | API keys live in environment variables; the browser only ever sees a JWT |
| Orphaned vectors | Deletion removes vectors before deleting metadata; failed vector deletes return an error instead of silently diverging |
| Model hallucinating restricted content | Only retrieved, authorised chunks are placed in the synthesis prompt |

**Gaps acknowledged for production:** SSO/OIDC, rate limiting, audit logging, malware scanning
of uploads, encrypted object storage, per-user conversation retention policies, and a formal
penetration test. These are listed in the architecture roadmap.

## 8. Cost and performance estimates

Assumptions: 7 departments, 20 documents each, 10 chunks per document (1,400 vectors total).

- **Ingestion:** embedding 1,400 chunks once costs a few cents at `text-embedding-3-small`
  pricing. Re-ingestion is only needed when documents change.
- **Chat:** routing typically uses 1–3 tool calls with short tool summaries; synthesis uses up
  to 10 evidence blocks (~6–10k prompt tokens) and returns up to 1,600 tokens. On `gpt-4o-mini`
  this is fractions of a cent to a few cents per question depending on evidence size.
- **Latency:** 2 LLM round trips (routing and synthesis) plus in-process retrieval, typically
  2–6 seconds. The fallback cross-department search runs in parallel.

Exact prices should be recalculated against current provider pricing before budgeting.

## 9. Evaluation approach

1. **Unit tests** for chunking, RBAC visibility derivation, de-duplication, evidence selection,
   citation numbering, and small-talk/org-intent detection.
2. **RBAC acceptance matrix** using the seeded demo users and the sample documents:
   - Employee sees public + internal but never department-only content.
   - Department member sees department-only content for their department only.
   - Admin sees all sources.
3. **Routing acceptance:** cross-department question (travel + expense) must cite both Finance
   and Operations documents.
4. **Failure isolation:** stop Qdrant and confirm Chroma/pgvector departments still answer and
   a warning is shown.
5. **Frontend acceptance:** markdown tables render, `.md` download includes sources, PWA is
   installable over HTTPS, mobile layout is usable at 360 px width.
6. **Future:** RAGAS-style faithfulness/context-precision evaluation and a golden question set
   per department.

## 10. References

- FastAPI documentation — https://fastapi.tiangolo.com
- OpenAI API documentation — https://platform.openai.com/docs
- Chroma documentation — https://docs.trychroma.com
- Qdrant documentation — https://qdrant.tech/documentation
- pgvector repository — https://github.com/pgvector/pgvector
- Milvus documentation — https://milvus.io/docs
- React documentation — https://react.dev
- Vite PWA plugin — https://vite-pwa-org.netlify.app
