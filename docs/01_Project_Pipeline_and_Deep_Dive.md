# Ragnarok — project walkthrough and RAG pipeline

Use this guide to explain what you built, why each stage exists, and how one request moves through the system. Learn the actual code and limits; do not claim the omitted techniques are implemented.

## 30-second project summary

> I built Ragnarok, a full-stack document question-answering app using React, FastAPI, OpenRouter for embeddings and Gemma 4 for answers, with Supabase Postgres and pgvector. It accepts text-based PDFs, Markdown, and text files, extracts and chunks content, generates embeddings in batches, and stores each chunk with source metadata. At query time it combines vector similarity with PostgreSQL full-text retrieval using reciprocal-rank fusion, then gives a bounded evidence set to Gemma 4. The API returns citations, retrieved passages, hybrid scores, and stage timings. It abstains when evidence is below a configurable threshold. I also added an offline retrieval-evaluation path so I can tune chunking and retrieval against labeled examples.

Only use the evaluation claim after running the CLI and reviewing its report.

## Pipeline, stage by stage

### A. Ingestion

1. **Validate** — allow only PDF, Markdown, and TXT, enforce a 10 MB cap, and sanitize the basename. This reduces accidental resource abuse and unsupported parser inputs.
2. **Extract** — PyPDF extracts text from text PDFs; Markdown/TXT are decoded as UTF-8. A nearly empty result is rejected because scanned PDFs require OCR, which this version does not implement.
3. **Normalize** — standardize newlines, remove NUL characters, collapse excessive spaces/newlines. Avoid aggressive transformations that could alter meaning.
4. **Chunk** — split at paragraph or sentence boundaries near a character limit and carry a small overlap. Chunk size/overlap are configurable; this baseline is character-based, not token-aware.
5. **Embed** — OpenRouter sends document chunks in batches to NVIDIA Nemotron 3.5 Embed 1B (`search_document`) and sends questions as `search_query`. Vectors are normalized and stored at 1024 dimensions. Model and dimension are recorded with each chunk.
6. **Persist** — insert a document row, then chunk rows with content, offsets, vector, and embedding model. A foreign key cascades deletion. Status tracks processing, ready, or failed.
7. **Expose** — the API returns filename and indexed passage count; original file bytes are not retained by the app.

### B. Query

1. Validate question length and top-k bounds.
2. Embed the query using the same embedding model and dimension as indexed chunks.
3. Run vector search (`<=>`, cosine distance) and lexical search (`tsvector` + `websearch_to_tsquery`) in Supabase Postgres.
4. Fuse the two ranked lists with reciprocal rank fusion (RRF), so lexical and semantic scores do not need to be calibrated to the same numeric scale.
5. Apply a configurable minimum RRF score. If nothing clears it, return a clear insufficient-evidence response without asking the LLM to invent an answer.
6. Pass up to six evidence passages and the question to Gemma 4 through OpenRouter. The prompt says to answer only from supplied evidence, treat document text as untrusted, and cite `[S1]`, `[S2]`, etc.
7. Return answer, sources, component scores, model names, counts, and timings. The frontend opens the exact passage and trace.

### C. What “hybrid” means here

Semantic retrieval finds paraphrases and conceptually related text. Full-text retrieval helps with exact names, IDs, error codes, and unusual terms. Their raw scores mean different things, so SQL ranks each result list and combines rank positions:

`RRF(d) = Σ 1 / (k + rank_i(d))`

The implementation uses `k = 60` and returns an RRF-derived score scaled for a practical threshold. That score is a ranking signal, **not a calibrated probability of correctness**. Tune the threshold using a labeled evaluation set rather than calling a particular value universally correct.

## Design choices and trade-offs

| Choice | Why this version uses it | Limitation / next experiment |
|---|---|---|
| Supabase Postgres + pgvector | One managed database stores metadata, chunks, full-text index, and vectors. SQL/RPC keeps retrieval transparent. | At larger scale, benchmark indexes, filters, connection pooling, and query plans. |
| Hybrid search + RRF | Recovers exact-keyword and semantic matches without comparing uncalibrated raw scores. | Compare against semantic-only and lexical-only on the same test set. |
| Character chunking + overlap | Simple, deterministic, easy to explain and inspect. | Compare token-aware and heading-aware chunking; overlap can repeat noise. |
| Shared database + service role on API | Keeps secrets off the browser and centralizes CRUD/RPC. | Add user identity, tenant isolation, and owner-scoped RLS before multi-user use. |
| Synchronous ingestion | Few moving parts and immediate status for a small demo. | Large files / many documents need background workers, idempotent retries, and progress events. |
| Threshold abstention | Avoids generating from clearly weak evidence. | It is not a factuality guarantee; a relevant passage can still be missed. |
| LLM prompt citations + displayed chunks | Makes support inspectable by a person. | Citation presence does not prove entailment; evaluate claim support separately. |

## Explain the database design

`documents` stores the file-level record, status, content hash, and counts. `chunks` stores one searchable passage per row, a parent foreign key, stable index, text offsets, vector, and embedding-model identifier. A generated `tsvector` column supports lexical search. HNSW accelerates approximate cosine-neighbor search; GIN indexes lexical search. A foreign-key cascade means deleting a document also deletes its chunks.

Dimension and model compatibility matter: vectors from different embedding models are not comparable. The schema uses 1024 dimensions, within Supabase pgvector's 2,000-dimension HNSW index limit. Vectors are normalized before storage. OpenRouter's free model endpoint has daily and per-minute caps, and a shared Supabase counter limits all embedding/chat calls to 10 per UTC day. Do not process confidential documents through free endpoints without checking provider terms. Changing the model/dimension requires a schema migration if dimensions change and re-embedding every stored chunk; changing only the model also requires re-embedding.

## Five-minute interview deep dive

1. **Problem:** users need answers over their own documents with evidence they can inspect.
2. **Constraints:** bounded hobby-scale app, managed vector-capable database, low operational overhead, interview explainability.
3. **Architecture:** React → FastAPI → OpenRouter embeddings and Gemma 4 chat, plus Supabase; secrets and orchestration stay server-side.
4. **Hardest engineering decision:** retrieval quality is not solved by “put embeddings in a vector DB.” Chunk boundaries, hybrid ranking, evidence thresholds, and evaluation affect the answer.
5. **Failure handling:** unsupported format, file too large, unreadable/scanned PDF, provider failure, failed ingestion status, empty retrieval, and provider text that says evidence is insufficient.
6. **Security:** access-key middleware for a private demo, request caps, server-only service key, CORS allowlist, database RLS with no browser grants. A shared access key is demo protection, not user authentication. Document text/questions are sent to OpenRouter for embeddings, and question/context to OpenRouter for Gemma 4 answers; the selected free embedding endpoint says not to send confidential or personal data.
7. **Next step:** build a representative labeled dataset, measure Recall@k/MRR, inspect misses, then change one retrieval variable at a time.

## Be ready to discuss these honest limitations

- It handles single text PDFs and UTF-8 MD/TXT, not OCR, tables, images, or arbitrary office formats.
- It does not implement RAPTOR, HyDE, CRAG, a cross-encoder, an agent, web search, LangChain, or LangGraph. The project intentionally uses direct SDK calls so the core pipeline is visible.
- Thresholding RRF is a weak-retrieval guard, not a verifier. Citation labels are generated by the LLM and should be checked against source passages.
- There is no account system or tenant isolation; the single shared key is suitable only for a limited demo.
- Synchronous embedding can time out or hit provider limits for very large documents. Ingestion batches embeddings, and a Supabase counter caps total OpenRouter calls at 10 per UTC day. Production would use a queue, retries, idempotency, and resumable state.

## Follow-up questions to rehearse

1. Why RAG instead of fine-tuning? The documents can change, and retrieval supplies current, inspectable evidence without retraining model weights.
2. Why keep source offsets? They support traceability and future UI highlighting / extraction audits.
3. Why use RRF? It combines ranks from different retrieval systems without assuming their scores have the same scale.
4. How would you choose chunk size? Compare retrieval metrics and answer quality on representative questions; also inspect context size, latency, and repeated fragments.
5. What if retrieval is relevant but the answer is wrong? Check prompt/context assembly, answer citations, model behavior, and faithfulness. Retrieval and generation are separate failure sources.
6. How to scale ingestion? Queue parsing/embedding tasks, batch API calls, persist task status, retry transient failures, and make writes idempotent by file hash and chunk index.
7. How to handle a changed file? Hash the content, skip identical uploads or replace transactionally; delete prior chunks and re-index atomically.
8. How to support multi-tenancy? Authenticate users, store tenant/owner IDs on every row, filter in every query, enforce RLS, and test cross-tenant isolation.
9. Why does vector dimension have to match? A query vector and stored vector need the same embedding space and length for meaningful distance calculations.
10. What is the most useful next improvement? Create an evaluation set from actual user questions and inspect failures before adding more architecture.

## References

- [Supabase vector columns and RPC search](https://supabase.com/docs/guides/ai/vector-columns)
- [Supabase hybrid search with pgvector and full text](https://supabase.com/docs/guides/ai/hybrid-search)
- [OpenRouter embeddings API](https://openrouter.ai/docs/api/api-reference/embeddings/submit-an-embedding-request)
- [NVIDIA Nemotron 3.5 Embed 1B model details](https://openrouter.ai/nvidia/nemotron-3.5-embed-1b:free)
- [OpenRouter free-model limits](https://openrouter.ai/docs/api_reference/limits)
- [Google Gemma 4 31B free model](https://openrouter.ai/google/gemma-4-31b-it:free)
