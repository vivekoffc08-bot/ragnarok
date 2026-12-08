# RAG interview answer snippets tied to Ragnarok

Use these as scaffolds. Replace generic language with an actual example from your run; never claim a metric until you measured it.

## “Tell me about the RAG project.”

> Ragnarok is a document Q&A app. The backend parses text-based PDFs, Markdown, and text files, chunks their text, generates embeddings with NVIDIA Nemotron 3.5 Embed 1B through OpenRouter, and stores passages and metadata in Supabase Postgres with pgvector. At query time it uses both vector similarity and PostgreSQL full-text search, merges ranked results with reciprocal-rank fusion, and gives a bounded evidence set to Gemma 4 through OpenRouter. The API returns citations, passages, component scores, and stage timings. I also added an offline retrieval metric script. The current version is intentionally a single-user demo and does not include OCR or multi-tenant accounts.

## “What did you personally learn while building it?”

> I learned that the vector database is only one stage. Parsing and chunk boundaries determine what can be found; query and document embedding models must match; hybrid results need a ranking method; and answer quality needs its own evaluation. I also made the retrieved passages visible so I can debug the retrieval stage separately from generation.

## “How do you know it works?”

> I would not call it reliable based on a few demos. I created a small labeled set with relevant chunk IDs and use Recall@k, Hit@k, MRR, and Precision@k to compare retrieval variants. Then I separately review answer correctness, faithfulness, citations, and abstention. I report the dataset size and treat the result as project-level evidence rather than a general benchmark.

## “What happens when nothing relevant is found?”

> The API compares the fused retrieval score with a configurable threshold. If no passage clears it, it returns an insufficient-evidence response without making a generation call. That is only a heuristic: thresholds must be calibrated on labeled data, and a missed answer can still produce an abstention.

## “How is this different from a chatbot that sends text to an LLM?”

> The app indexes user-provided sources, retrieves a question-specific evidence set, uses that evidence to answer, and exposes source passages. A chatbot can answer from model pretraining without showing which uploaded source supports a claim. RAG improves access to changing/private content but does not guarantee correctness.

## “Why hybrid search?”

> Vector similarity handles paraphrases; lexical search helps exact names, codes, and terms. I combine ranked lists with RRF rather than directly adding cosine similarity to full-text rank because those scores are on different scales. I still need a labeled evaluation set to decide whether the hybrid method improves this corpus.

## “How would you prevent hallucinations?”

> I would bound context, clearly instruct the model to use supplied evidence and abstain if unsupported, validate citation IDs, and evaluate claim support. In Ragnarok, the model gets a capped set of retrieved passages and the API avoids generation when retrieval is weak. That reduces risk but does not eliminate hallucination.

## “What is the main security issue?”

> In a document Q&A app, a serious risk is exposing one user's documents to another user. This demo has no account system, so I use a private shared access key and keep the Supabase service role on the backend; direct browser access is disabled with RLS and grants. Before multiple users, I would add authentication and tenant-scoped authorization enforced in SQL/RLS, then test isolation.

## “Why did you not use LangChain?”

> For this baseline, direct provider calls and a small number of explicit service functions make each pipeline stage visible and easy to debug. I would use a framework if orchestration, integrations, or state management made it valuable, then preserve observability and testability at the boundaries.

## “Could you add agents?”

> The current product is a bounded, single-turn retrieval flow, so a deterministic pipeline is easier to inspect and evaluate. An agent would be useful only if the task needed dynamic tool selection or iterative planning. It would also need tool permissions, iteration limits, trace logging, and evaluation.

## “What is the biggest limitation?”

> The first version is synchronous and supports only text PDFs, Markdown, and TXT. I would prioritize an evaluation set and an ingestion queue with retries before adding advanced retrieval methods. OCR, structured tables, tenant isolation, rate limits, and production observability are additional work.

## STAR-style answer outline for project questions

- **Situation:** What user task or data problem motivated the project?
- **Task:** What end-to-end behavior did you decide to implement?
- **Action:** Describe a design decision and the trade-off, plus the Python code path you personally wrote.
- **Result:** State only observed results. If you have no measured quality/usage metrics yet, say the project is implemented and show the trace/evaluation method rather than inventing impact.
- **Learning:** Explain what failed, what you changed, and what you would measure next.
