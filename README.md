# Ragnarok — grounded document Q&A

Ragnarok is a portfolio-scale, full-stack RAG application. Upload a PDF, Markdown, or text file, ask questions across your library, inspect retrieved evidence, and evaluate retrieval against a small labeled question set.

It is designed to be substantial enough to discuss in a Python backend interview, while still being understandable and deployable as one FastAPI service and one React app.

## Architecture

```text
React + TypeScript
      │ JSON / multipart, optional X-App-Key
      ▼
FastAPI ── OpenRouter embeddings + Gemma 4 answer generation
      │
      ├── parse → clean → section-aware chunks → embed
      ├── Supabase Postgres: documents + chunks + vectors
      └── hybrid RPC: pgvector cosine distance + PostgreSQL full-text search
                    → reciprocal-rank fusion → context threshold → cited answer
```

The answer endpoint returns retrieved chunks, scores, stage timings, model names, and citations. If evidence is too weak, the application says it could not find a supported answer. The interface includes a trace panel so a user can inspect what the system used.

## Folders

- `backend/` — FastAPI API and ingestion/retrieval/generation services.
- `frontend/` — React + Vite + TypeScript interface.
- `supabase/schema.sql` — database schema, indexes, hybrid-search RPC, and RLS baseline.
- `docs/` — interview guide, pipeline walkthrough, evaluation guide, and focused project Q&A.
- `eval/` — small example evaluation set and CLI.
- Root [`render.yaml`](render.yaml) — Render blueprint for the API and frontend static site.

## Run locally

1. Create a Supabase project and run `supabase/schema.sql` in its SQL editor.
2. Copy `backend/.env.example` to `backend/.env` and set the required values. Use Supabase's server-side Secret key (`SUPABASE_SECRET_KEY`); the legacy `SUPABASE_SERVICE_ROLE_KEY` is also accepted for older projects. Keep either key on the server only.
3. Create an OpenRouter API key and set it in `OPENROUTER_API_KEY`; the same key powers embeddings and Gemma 4 answer generation.
4. In one terminal:

   ```bash
   cd 02-interview-prep/rag-project/backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

5. In another terminal:

   ```bash
   cd 02-interview-prep/rag-project/frontend
   npm install
   cp .env.example .env.local
   npm run dev
   ```

The frontend runs at `http://localhost:5173`; the API and generated OpenAPI docs run at `http://localhost:8000` and `/docs`.

## Required configuration

`SUPABASE_URL`, `SUPABASE_SECRET_KEY` (or legacy `SUPABASE_SERVICE_ROLE_KEY`), and `OPENROUTER_API_KEY` are required. `OPENROUTER_CHAT_MODEL`, `OPENROUTER_DAILY_REQUEST_LIMIT`, `EMBEDDING_MODEL`, and `EMBEDDING_DIMENSIONS` are configurable. The default chat model is `google/gemma-4-31b-it:free`; embeddings use `nvidia/nemotron-3.5-embed-1b:free` at 1024 dimensions. Upload embeddings are batched. A Supabase-backed shared quota allows at most 10 OpenRouter requests total per UTC day across embedding and chat calls. All chunks in an index must use the same embedding model and dimension. Re-embed documents after changing the embedding model.

Set `APP_ACCESS_KEY` to a long random value before deployment. The UI asks for it and stores it only in the browser session. If this variable is unset, the API is unauthenticated and is intended only for local development. Set `CORS_ORIGINS` to the exact deployed frontend origin.

Uploaded document text, questions, and retrieved context go to OpenRouter for embeddings and answer generation. The daily quota is shared by both model calls; other applications using the same OpenRouter account can still use its remaining free quota. Review OpenRouter and model-provider data terms before processing sensitive material, and use public or synthetic documents for this demo.

## Limits and deliberate scope

This first version supports text-based PDF, Markdown, and TXT documents, capped at 10 MB per file. Scanned PDFs need OCR and are not silently treated as readable text. It has no user accounts, OCR, background queue, web search, or multi-step agent. The upload and query caps keep the demo bounded. Supabase is the data store/vector search engine; it does not generate embeddings or LLM answers.

RAPTOR, HyDE, cross-encoder reranking, CRAG, and web fallback are discussed as architecture options in `docs/04_RAG_Architecture_Tradeoffs.md`. They are intentionally not required for the first measured baseline.

## Deployment today

See `docs/06_Deploy_Today.md`. Deployment needs access to your Supabase project, an OpenRouter key, and connected hosting accounts. Do not paste secrets into chat or commit them. Free hosting may sleep when idle; the API can take time to wake.
