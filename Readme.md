# DocAI — RAG Playground

A playground for **Retrieval-Augmented Generation**. Upload PDFs, Markdown, or text, then ask questions grounded in those documents. Tune retrieval (hybrid search, rerank, cache, models) and **A/B compare** two configs on the same question.

The UI is a three-panel lab: **Documents** · **Chat** · **Playground**.

```
Browser (Vite/React)
        │
        ▼
FastAPI  →  OpenAI embeddings + chat
        →  Qdrant Cloud (vectors)
        →  Upstash Redis (answer cache)
```

## Features

- Upload **PDF / TXT / MD**, chunk, embed (`text-embedding-3-small`), store in Qdrant
- Tenant / workspace isolation (`tenant_id` on every chunk)
- Hybrid retrieval: dense vectors + **BM25**, fused with RRF
- Optional **CrossEncoder rerank** (`ms-marco-MiniLM-L-6-v2`)
- Streaming answers with source citations and debug timings
- Redis cache keyed by tenant + query + full RAG config
- Presets: Balanced, Precise, Broad, Vector only, Fast cached
- **A/B compare**: same question, two pipelines, overlap + latency stats
- Dark-mode playground UI

## Tech stack

| Layer | Choice |
| --- | --- |
| API | FastAPI + Uvicorn |
| UI | React + TypeScript + Vite |
| Embeddings & LLM | OpenAI (`text-embedding-3-small`, `gpt-4o-mini` / `gpt-4o` / `gpt-4.1-mini`) |
| Vector DB | Qdrant Cloud (local Qdrant optional fallback) |
| Cache | Upstash Redis TLS (local Redis optional fallback) |
| Rerank | sentence-transformers CrossEncoder (lazy-loaded) |

There is **no PostgreSQL**. Document metadata lives on Qdrant payloads.

## How it works

**Ingest:** file → extract text → recursive chunk (size + overlap) → embed → upsert into Qdrant with `tenant_id`, `source`, `chunk_index`.

**Query:** embed the question → retrieve `top_k` (vector-only or hybrid BM25 + vector) → optionally rerank → keep `final_k` chunks → LLM answers from that context. Streaming chat appends a JSON metadata trailer after tokens.

**A/B compare:** runs the last chat question through two `RagConfig`s and reports source overlap, unique chunks, timing delta, and whether answers match.

## Playground knobs

| Knob | Meaning |
| --- | --- |
| `top_k` | Candidates from search |
| `final_k` | Chunks sent to the LLM |
| Hybrid + BM25 weight | Mix semantic search with keyword match (0 = vector-heavy) |
| Rerank | Reorder candidates with a CrossEncoder |
| Temperature / model | Generation style and OpenAI chat model |
| Redis cache | Reuse identical tenant + query + config |

**Using A/B:** ask a question in chat → pick Config A and Config B (presets or current knobs) → Run A/B compare. Turn cache off while comparing so one side is not a cached hit.

## Run locally

You need Python 3.12+ (3.14 works via `py -3` on Windows), Node 18+, and keys in `.env`. Cloud Qdrant + Upstash are the intended backends — you do **not** need local Docker for those.

### 1. Backend

```powershell
# from repo root
copy env.example .env
# fill OPENAI_API_KEY, QDRANT_URL, QDRANT_API_KEY, REDIS_URL

py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health: http://127.0.0.1:8000/health
- Swagger: http://127.0.0.1:8000/docs

### 2. Frontend

```powershell
cd frontend
copy .env.example .env
# VITE_API_URL=http://127.0.0.1:8000

npm install
npm run dev
```

Open http://127.0.0.1:5173/

### Optional local Qdrant / Redis

If `QDRANT_URL` / `REDIS_URL` are unset, the API falls back to `localhost:6333` and `localhost:6379`. You can start those with `docker-compose.yml`.

## Environment

Copy `env.example` → `.env` (gitignored). Never commit real keys.

| Variable | Required | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | yes | Embeddings + chat |
| `QDRANT_URL` | yes (cloud) | Qdrant Cloud cluster URL |
| `QDRANT_API_KEY` | yes (cloud) | Qdrant API key |
| `REDIS_URL` | yes (cloud) | Upstash Redis `rediss://…` |
| `VITE_API_URL` | frontend | API base URL (default `http://127.0.0.1:8000`) |

app/
  api/routes.py          HTTP endpoints
  core/                  settings, Redis client
  db/                    Qdrant + document list/delete
  ingestion/             extract, chunk, embed
  llm/                   OpenAI chat
  models/                RagConfig and API schemas
  retrieval/             hybrid search, rerank, pipeline, presets, compare
frontend/                React playground UI
env.example              Backend env template
```

## Notes

- First **rerank** query downloads the CrossEncoder weights and can be slow.
- Cache keys include the full config, so changing a slider forces a fresh run.
- Re-upload under the same tenant + filename **adds** chunks unless you delete first.
- Deploy (Docker, CORS for a public origin, host env vars) is the next phase — not wired yet.
