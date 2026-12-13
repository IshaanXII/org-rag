# System Architecture

## 1. Context

OrgRAG is an organization-wide, access-aware knowledge assistant. Employees ask questions in a
single chat interface; specialist agents route the question to departmental knowledge bases,
apply document-level RBAC, and a synthesizer produces one cited markdown answer. Administrators
manage departments, documents, users, and visibility from a separate console.

```mermaid
flowchart LR
    EMP[Employee<br/>browser or installed PWA] -->|HTTPS · JWT| API[FastAPI application]
    ADM[Administrator] -->|HTTPS · JWT| API

    API --> AUTH[Authentication and RBAC]
    API --> CHAT[Chat router]
    API --> ADMIN[Admin APIs]
    API --> INGEST[Ingestion service]

    CHAT --> ORCH[Orchestrator / router agent]
    ORCH -->|tool calls| HR[HR agent]
    ORCH -->|tool calls| FIN[Finance agent]
    ORCH -->|tool calls| LEG[Legal agent]
    ORCH -->|tool calls| IT[IT agent]
    ORCH -->|tool calls| OPS[Operations agent]
    ORCH -->|tool calls| MKT[Marketing agent]
    ORCH -->|tool calls| SAL[Sales agent]

    HR --> CHROMA[(ChromaDB<br/>embedded)]
    MKT --> CHROMA
    SAL --> CHROMA
    FIN --> QDRANT[(Qdrant<br/>Docker)]
    IT --> QDRANT
    LEG --> PGV[(PostgreSQL<br/>pgvector)]
    OPS --> PGV

    ORCH --> SYNTH[Synthesis agent]
    SYNTH --> API

    AUTH --> META[(Metadata DB<br/>SQLite)]
    CHAT --> META
    ADMIN --> META
    INGEST --> META
    INGEST -->|embeddings| OPENAI[OpenAI or Gemini API]
    ORCH -->|chat completions| OPENAI
    SYNTH -->|chat completions| OPENAI
    HR -->|embeddings| OPENAI
    FIN -->|embeddings| OPENAI
    LEG -->|embeddings| OPENAI
```

## 2. Component responsibilities

| Component | Location | Responsibility |
| --- | --- | --- |
| API application | `backend/app/main.py` | HTTP routes, CORS, static PWA serving, startup seeding |
| Auth and RBAC | `backend/app/security.py`, `routers/auth.py` | JWT issuance/validation, password hashing, admin guard, visibility derivation |
| Chat API | `backend/app/routers/chat.py` | Conversation ownership, history, persistence, orchestration invocation |
| Admin API | `routers/departments.py`, `routers/admin.py` | Departments, uploads, document deletion, user management |
| Orchestrator | `agents/orchestrator.py` | Tool-calling routing loop, parallel fallback, evidence selection, synthesis |
| Department agent | `agents/department.py` | One department knowledge base, tool schema, filtered embedding search |
| Ingestion | `services/ingestion.py` | Extraction, chunking, embedding, metadata + vector writes |
| Vector provider layer | `rag/vectorstores/` | Common interface over ChromaDB, Qdrant, pgvector |
| Frontend | `frontend/src` | Login, chat, markdown rendering, admin console, PWA shell |

The separation is deliberate: access policy is computed in one place
(`allowed_visibilities`) and passed explicitly into every vector query.

## 3. Chat request flow

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as FastAPI
    participant M as Metadata DB
    participant O as Orchestrator
    participant HR as HR agent
    participant F as Finance agent
    participant S as Synthesizer

    B->>A: POST /api/chat (JWT, message, conversation_id)
    A->>M: Load owned conversation, history, user memberships
    A->>O: question + departments + user + history
    O->>HR: search_hr(query)
    HR->>HR: embed query → Chroma filter visibility IN [public, internal, department]
    HR-->>O: passages, scores, filenames
    O->>F: search_finance(query)
    F->>F: embed query → Qdrant payload filter
    F-->>O: passages, scores, filenames
    O->>S: numbered evidence + warnings
    S-->>O: markdown answer with [n] citations
    O-->>A: answer, sources, agents used, warnings
    A->>M: Persist assistant message
    A-->>B: ChatResponse JSON
```

Key properties:

- Routing is a bounded tool loop (default 4 steps). The model can call several department tools
  in one step and repeat only when a follow-up query is justified.
- The router never receives the full document corpus, only short tool summaries.
- The synthesizer receives at most 10 globally numbered evidence blocks. Citations in the
  answer map directly to the `sources` array returned to the UI.
- If routing finds nothing, a parallel fallback searches all accessible departments with a
  lower top-k. The fallback runs only for non-small-talk questions that appear organization
  related (department names or policy/finance/legal/IT vocabulary).
- If a vector backend is unavailable, its agent produces a warning and the remaining agents
  still answer.

### Prompt strategy

1. **Router system prompt** lists every department, its scope, and its tool name. It is
   instructed to search every plausible department and never answer the question itself.
2. **Department tool descriptions** carry the department description, so the router's choice is
   driven by knowledge ownership rather than guessing from names.
3. **Synthesizer system prompt** defines markdown style, citation rules, conflict handling,
   no-fabrication rules, prompt-injection resistance, and "do not add a Sources section".
4. Evidence is labelled with department, filename, chunk number, and visibility, enabling a
   useful audit trail in the UI.

## 4. RBAC model

### Visibility levels

| Level | Meaning | Who can retrieve it |
| --- | --- | --- |
| `public` | Approved for any authenticated user | Every active account |
| `internal` | Company-wide but not public | Every active account (the organization boundary is authentication) |
| `department` | Owned by one department | Members of the owning department and administrators |

All documents belong to exactly one department even when publicly visible. This keeps the
agent routing model simple and makes ownership explicit.

### Enforcement matrix

| Role | Any department's `public` | Any department's `internal` | Own department's `department` | Other department's `department` |
| --- | --- | --- | --- | --- |
| Unauthenticated | No | No | No | No |
| Employee, no memberships | Yes | Yes | No | No |
| Employee, member of dept X | Yes | Yes | Yes (X only) | No |
| Administrator | Yes | Yes | Yes | Yes |

Enforcement happens in `allowed_visibilities()` and is passed into the vector query; it does
not depend on prompt compliance.

| Backend | Filter mechanism |
| --- | --- |
| ChromaDB | `where={"visibility": {"$in": allowed}}` |
| Qdrant | payload `FieldCondition(key="visibility", match=MatchAny(any=allowed))` |
| pgvector | `WHERE visibility = ANY(%s)` |

Additional controls:

- Conversation and message endpoints verify ownership.
- Upload, department management, user management, and document listing require an admin JWT.
- A user can only change their own password; only admins can reset other passwords through the
  admin API.
- The UI hides admin navigation from employees but the server enforces the role regardless.

## 5. Department-to-vector-store assignment

| Department | Slug | Backend | Namespace |
| --- | --- | --- | --- |
| Human Resources | `hr` | ChromaDB | collection `dept_hr` |
| Finance & Accounts | `finance` | Qdrant | collection `orgrag_finance` |
| Legal & Compliance | `legal` | pgvector | table `chunks_legal` |
| Information Technology | `it` | Qdrant | collection `orgrag_it` |
| Operations | `operations` | pgvector | table `chunks_operations` |
| Marketing | `marketing` | ChromaDB | collection `dept_marketing` |
| Sales | `sales` | ChromaDB | collection `dept_sales` |

The provider factory is cached per backend. Each provider implements:

```text
add_chunks(department_slug, records)
query(department_slug, embedding, top_k, allowed_visibilities)
delete_document(department_slug, document_id)
delete_department(department_slug)
```

The department's `backend` column is fixed at creation. Changing it would orphan vectors in
the previous store, so v1 intentionally does not expose backend migration.

## 6. Data model

```mermaid
erDiagram
    USERS ||--o{ CONVERSATIONS : owns
    USERS }o--o{ DEPARTMENTS : member_of
    DEPARTMENTS ||--o{ DOCUMENTS : owns
    CONVERSATIONS ||--o{ MESSAGES : contains
    USERS ||--o{ DOCUMENTS : uploaded

    USERS {
        int id PK
        string email UK
        string hashed_password
        string role "admin | employee"
        bool is_active
    }
    DEPARTMENTS {
        int id PK
        string name
        string slug UK
        string description
        string backend "chroma | qdrant | pgvector"
    }
    DOCUMENTS {
        int id PK
        int department_id FK
        string filename
        string stored_path
        string visibility "public | internal | department"
        int chunk_count
    }
    CONVERSATIONS {
        int id PK
        int user_id FK
        string title
        datetime updated_at
    }
    MESSAGES {
        int id PK
        int conversation_id FK
        string role "user | assistant"
        text content
        json sources
        json agents_used
        json warnings
    }
```

Vector payloads carry `document_id`, `filename`, `department_slug`, `department_name`,
`chunk_index`, and `visibility` alongside the text (and the embedding in the store).

## 7. Ingestion flow

```mermaid
sequenceDiagram
    autonumber
    participant AD as Admin UI
    participant API as FastAPI
    participant FS as Upload volume
    participant EX as Extractor
    participant EM as LLM embeddings
    participant DB as Metadata DB
    participant VS as Department vector store

    AD->>API: multipart file + visibility
    API->>API: validate extension, size, visibility
    API->>FS: store original with random name
    API->>EX: extract PDF/DOCX/TXT/MD text
    EX-->>API: normalized text
    API->>API: chunk (1,200 chars, 200 overlap)
    API->>EM: embed batches of 96 chunks
    EM-->>API: vectors
    API->>DB: insert document metadata (flush for id)
    API->>VS: upsert chunks with visibility + doc metadata
    API->>DB: commit
    API-->>AD: document summary + chunk count
```

Failure behaviour: extraction errors return 422 and remove the file; embedding/vector errors
roll back metadata, remove the file, and attempt a best-effort vector cleanup; vector/deletion
failures on delete return 502 so the database never silently diverges from the store.

## 8. API surface

All routes are under `/api`. Interactive OpenAPI documentation is available at `/docs`.

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| POST | `/auth/login` | Public | OAuth2 password form; returns JWT + profile |
| GET | `/auth/me` | User | Current profile and memberships |
| POST | `/auth/change-password` | User | Change own password |
| GET | `/departments` | User | Departments, doc counts, backend, membership flag |
| POST | `/departments` | Admin | Create a department |
| DELETE | `/departments/{id}` | Admin | Delete department, vectors, files |
| POST | `/departments/{id}/documents` | Admin | Upload + index a document |
| GET | `/departments/{id}/documents` | Admin | List department documents |
| DELETE | `/documents/{id}` | Admin | Delete document + vectors |
| GET | `/admin/users` | Admin | List users |
| POST | `/admin/users` | Admin | Create a user |
| PATCH | `/admin/users/{id}` | Admin | Role, active flag, memberships, password |
| POST | `/chat` | User | Ask a question, persist messages |
| GET | `/conversations` | User | List own conversations |
| GET | `/conversations/{id}` | User | Conversation with messages and sources |
| DELETE | `/conversations/{id}` | User | Delete own conversation |
| GET | `/health` | Public | Container health probe |

## 9. Failure isolation and resilience

| Failure | Behaviour |
| --- | --- |
| Qdrant unavailable | Finance/IT agent searches return a warning; Chroma/pgvector agents still answer; warnings shown in UI |
| pgvector unavailable | Legal/Operations agents degrade; other departments unaffected |
| OpenAI or Gemini unavailable | Chat returns 502 with a clear message; uploads fail before metadata commit |
| Missing API key | Clear configuration error at first chat/ingest |
| Empty knowledge base | Synthesizer states that no relevant evidence was found and suggests documenting it |
| Scanned PDF with no text | 422 asking for OCR before upload |
| Large upload | 413 based on `MAX_UPLOAD_MB` |
| Stale conversation id | 404; ownership is checked before access |

Cross-department fallback searches run in a thread pool so a slow store does not serially delay
the others. Retrieval is synchronous inside the request; the roadmap moves ingestion to a
queue for large corpora.

## 10. Deployment architecture

```mermaid
flowchart TB
    subgraph Browser
        PWA[React PWA<br/>app shell + chat UI]
    end

    subgraph "Docker Compose"
        APP["app container<br/>FastAPI + built frontend<br/>port 8000"]
        QD["qdrant container<br/>port 6333"]
        PG["db container<br/>pgvector/pg16<br/>port 5432"]
        V1[(app_data)]
        V2[(qdrant_data)]
        V3[(pg_data)]
    end

    PWA -->|HTTPS| APP
    APP --> QD
    APP --> PG
    APP --> V1
    QD --> V2
    PG --> V3
    APP -->|OpenAI or Gemini API| CLOUD[LLM provider]
```

The multi-stage Dockerfile builds the Vite app with Node 20, then installs Python 3.12,
dependencies, backend code, the built frontend, and sample documents. FastAPI serves the PWA
and API from one origin, removing CORS concerns in production. Named volumes persist the
SQLite metadata database, ChromaDB data, uploaded originals, Qdrant storage, and pgvector data.

On first start the application creates tables, seeds the seven departments, and creates the
administrator from `ADMIN_EMAIL`/`ADMIN_PASSWORD` if missing. Seeding is idempotent.

## 11. Frontend architecture

- **Auth context** stores the JWT in `localStorage`, loads `/auth/me` at startup, and clears the
  session on any 401 event.
- **Routing** guards the chat and admin routes; non-admins are redirected away from `/admin`.
- **Chat page** manages conversation list, optimistic user messages, assistant responses with
  sources, copy and `.md` download, responsive sidebar, and mobile composer.
- **Markdown** is rendered with `react-markdown` + `remark-gfm` (tables, lists, code).
- **Sources** show citation number, filename, department, chunk, visibility badge, relevance,
  and snippet so answers can be audited.
- **PWA** uses `vite-plugin-pwa` with auto-update, cached app shell, theme icons, and API
  requests excluded from the navigation fallback. Install prompts appear automatically in
  supported browsers once served over HTTPS (or localhost).

## 12. Observability and production roadmap

Implemented now:

- Structured application logs for agent failures and configuration warnings.
- Health endpoint used by Docker.
- Warnings and agent provenance returned with every answer.
- Automatic OpenAPI documentation.

Recommended next:

1. OIDC/SSO and group-to-department mapping.
2. Per-user rate limits and request IDs.
3. Audit log for chat questions, document downloads, and admin changes.
4. Background ingestion workers with progress reporting and retries.
5. PostgreSQL metadata store and Alembic migrations.
6. Server-sent-event streaming of answers.
7. Hybrid (BM25 + vector) retrieval and a cross-encoder reranker.
8. Evaluation harness (golden questions, retrieval recall, citation faithfulness).
9. Milvus provider for very large departments.
10. Backup/restore automation for vector volumes and metadata.
