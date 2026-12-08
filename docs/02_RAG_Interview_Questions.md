# RAG interview questions — foundational to architectural

Answers are short spoken-answer starting points. Add a project example, trade-off, or caveat. Do not memorize them as universal laws.

## Foundation

### 1. What is RAG?
**Answer:** Retrieval-augmented generation retrieves relevant external information for a user query and places it in an LLM's context before generation. Retrieval supplies evidence at request time, which can make answers more grounded and current. It does not guarantee correctness; retrieval, context selection, and generation can each fail.

### 2. What problem does RAG solve?
It gives a model access to private or changing information without putting all information into its parameters or fine-tuning for every update. It can expose source passages for review.

### 3. Walk through a basic RAG pipeline.
Parse and normalize source data → split it into chunks → embed chunks → store text, metadata, and vectors → embed the query → retrieve candidates → assemble bounded context → generate a grounded answer → return citations and trace data. Evaluate ingestion, retrieval, and generation separately.

### 4. What is an embedding?
A learned numeric representation of content. The model maps semantically related inputs near each other under a distance function. Similarity is useful for search; it is not a truth score and different models' vector spaces are not interchangeable.

### 5. What is a vector database?
A database or index that stores vectors and supports nearest-neighbor search, often with metadata filters. Ragnarok uses Postgres plus pgvector, so structured data and vector operations can share a store.

### 6. Cosine similarity vs cosine distance?
Cosine similarity measures directional alignment, commonly from -1 to 1; cosine distance is typically `1 - similarity`, where smaller means closer. Libraries may expose slightly different operator conventions; check the chosen database's docs.

### 7. What is semantic search?
Search by vector proximity so paraphrases can match even without exact shared words. It may miss rare identifiers or exact strings, which is one reason to add lexical search.

### 8. Why not just send every document to the LLM?
Context windows, cost, latency, and irrelevant material grow with the corpus. Retrieval selects a smaller set for each request.

### 9. What are citations in RAG?
References from generated claims to retrieved evidence. A citation is useful only if the cited passage actually supports the claim; showing retrieved text makes human verification possible.

### 10. Does RAG eliminate hallucination?
No. It reduces some unsupported answers when retrieval and prompting work well, but the model can misread evidence, combine incompatible passages, or cite incorrectly. Abstention, source inspection, and evaluation help.

## Ingestion and chunking

### 11. Why chunk documents?
Retrieval works better when each indexed unit is focused and small enough to fit context. Whole-document vectors blur different topics and may retrieve too much text.

### 12. How do you choose chunk size and overlap?
Start with a baseline, then measure on representative questions. Small chunks can lose context; large chunks can dilute relevance and consume tokens. Overlap can preserve boundary context but also duplicates content. Chunk by document structure where possible.

### 13. Why preserve metadata?
Metadata supports citations, filtering, traceability, tenant isolation, versioning, and UI navigation. Content without source identity is hard to trust or debug.

### 14. What is a content hash useful for?
Detecting duplicate/unchanged uploads, idempotency, cache keys, and determining which records need re-indexing.

### 15. What if a PDF is scanned?
Text extraction returns little or no text. Detect that case and report it; add OCR as a separate pipeline step, with layout/table handling and confidence checks if the product needs it.

### 16. Why store embedding model and dimensions?
They make index compatibility visible. Query and document vectors must come from a compatible embedding space and have matching dimensions. A model change normally requires re-embedding.

## Retrieval and ranking

### 17. What is hybrid search?
Combining semantic vector retrieval with lexical retrieval. Vector search helps with meaning and paraphrases; lexical search helps exact words, codes, names, and identifiers.

### 18. What is reciprocal-rank fusion?
RRF combines ranked result lists using `Σ 1/(k + rank)`. It avoids directly mixing raw scores whose scales differ. Tune and measure it; RRF is not a calibrated probability.

### 19. What is top-k?
The number of candidates returned. A small k may miss evidence; a large k may add noise and cost. Choose it empirically and possibly retrieve more candidates before reranking.

### 20. What is reranking?
A second model evaluates query-document pairs among a smaller candidate set and reorders them. It can improve precision, but adds latency and cost; only adopt after evaluation shows a need.

### 21. What is metadata filtering?
Restricting search by fields such as owner, document, date, or type. Filters are essential for access isolation and can improve relevance. Verify how approximate vector indexes interact with filters.

### 22. What is HyDE?
Hypothetical Document Embeddings generates a hypothetical answer/document from a query and embeds that text to retrieve related passages. The hypothetical text is a retrieval aid, not evidence, and can introduce drift or latency.

### 23. What is query rewriting or decomposition?
Rewriting expresses the same information need for retrieval; decomposition splits a multi-part question into subqueries. It can improve complex retrieval but may alter intent and should be evaluated.

### 24. What is RAPTOR?
A retrieval method that recursively groups chunks and summarizes them into a hierarchy, enabling retrieval at local and broader thematic levels. It adds summarization, index complexity, and possible summary information loss.

### 25. What is CRAG / corrective retrieval?
A family of approaches that assesses retrieval quality and changes strategy when evidence appears weak, for example refining the query or invoking another source. A threshold alone is not a full CRAG implementation.

## Generation, grounding, security

### 26. How should the answer prompt be designed?
State the task, provide clearly delimited evidence, instruct the model to use only it, define an abstention behavior, specify citation format, and treat retrieved content as untrusted. Validate the response rather than relying on prompt wording alone.

### 27. How do you reduce prompt injection from documents?
Treat retrieved text as data, not instructions; isolate it in a clearly marked context; keep tool access constrained; avoid executing retrieved instructions; and test malicious documents. Prompt wording alone is not a security boundary.

### 28. How would you implement citations robustly?
Have the model return structured citation IDs, validate each ID against retrieved context, and map it server-side to document/chunk metadata. For claim-level assurance, evaluate whether each claim is entailed by its cited passage.

### 29. What is an abstention threshold?
A rule to avoid generating when retrieval appears weak. Thresholds must be calibrated on evaluation data because ranking scores vary; low retrieval score doesn't prove no answer exists.

### 30. What are the security risks of document Q&A?
Sensitive-data leakage, cross-user retrieval, malicious prompt injection, unsafe uploads, secret exposure, denial-of-service via large files/queries, and unbounded model cost. Mitigate through authentication, tenant filtering/RLS, validation, caps, rate limits, safe prompting, and audit controls.

## Evaluation

### 31. What should be evaluated separately?
Parsing/chunking quality, retrieval quality, answer correctness/grounding, citation support, latency, cost, and operational failure rates. One aggregate score hides the failure stage.

### 32. What is Recall@k?
For a question with known relevant evidence, the fraction of that evidence retrieved in the top k. It measures whether retrieval finds enough relevant material, not answer correctness.

### 33. What is Precision@k?
The fraction of top-k retrieved results that are relevant. It penalizes irrelevant context; it can be low even if one crucial answer passage is present.

### 34. What is MRR?
Mean reciprocal rank: average `1/rank` of the first relevant result. It rewards putting the first useful passage near the top.

### 35. What is nDCG@k?
Normalized discounted cumulative gain: a ranking metric that can handle graded relevance and gives more credit to relevant items ranked near the top.

### 36. What is faithfulness / groundedness?
Whether answer claims are supported by the provided context. It is distinct from whether the answer is generally true or whether retrieval found the right context.

### 37. What is answer relevance?
Whether the answer addresses the user’s question. A response can be relevant but unsupported, or supported but fail to answer the exact question.

### 38. What does context precision/recall mean in RAG evaluation?
Context precision measures how much retrieved context is relevant; context recall measures whether the context contains the information needed for the reference answer. Definitions differ slightly between frameworks; state the implementation used.

### 39. Can LLM-as-judge replace human evaluation?
Not completely. It scales review but can be biased, inconsistent, or share model-family errors. Calibrate it against human-labeled examples and use it alongside deterministic metrics and manual error analysis.

### 40. What is a useful RAG evaluation dataset?
Representative questions with expected answers, relevant document/chunk IDs or evidence, and unanswerable cases. Include paraphrases, exact identifiers, multi-hop questions, stale/conflicting content, and adversarial prompts. Keep a held-out set for tuning.

## Architecture and production

### 41. What is the difference between RAG and fine-tuning?
RAG provides external context at inference time and is suited to fresh, source-linked knowledge. Fine-tuning changes model behavior/weights and is suited to patterns, style, or task behavior; it is not a simple substitute for a frequently updated knowledge base.

### 42. What is adaptive RAG?
An umbrella for systems that select or alter retrieval/query/generation steps based on the query or intermediate quality signals. Add adaptive complexity only when a measured failure justifies it.

### 43. How would you handle document updates?
Track versions/hashes, make indexing idempotent, process a new version, and atomically switch the active version or replace old chunks after successful indexing. Avoid leaving mixed stale and new content searchable.

### 44. How would you scale ingestion?
Move parsing/embedding into a background queue, batch provider requests within limits, retry transient failures with backoff, persist stage status, use idempotency keys, and expose progress and dead-letter handling.

### 45. How would you scale query traffic?
Use connection pooling, rate limits, query timeouts, caching for safe repeat queries, indexed/filtered retrieval, latency budgets, provider retry/circuit-breaker policies, and load testing. Keep per-tenant authorization in every cache key and query.

### 46. Why use Supabase instead of a separate vector DB?
For a modest app, Postgres can store application metadata and vectors together and support SQL/filters plus hybrid search. At scale, benchmark latency, recall, concurrency, index memory, and operational needs before deciding to split services.

### 47. Why keep LangChain out of this implementation?
Direct SDK and SQL calls make the core pipeline explicit and easier to debug for this size. A framework can help with integrations/orchestration, but introduces abstractions and should solve a concrete need. The project does not claim LangChain experience through this implementation.

### 48. How do you observe a RAG request?
Trace parsing, embedding, search, reranking, context assembly, generation; log timings, counts, model/version, token/cost estimates, errors, and safe IDs. Avoid logging raw sensitive document text by default.

### 49. How would you diagnose a bad answer?
Inspect the trace: was the source parsed? Was the relevant chunk created? Did retrieval return it? Did ranking/context selection retain it? Did the model follow evidence? Is the citation valid? Then fix the failing stage and rerun evaluation.

### 50. What does this project not prove yet?
It demonstrates an implementable pipeline and inspectable source retrieval; it does not establish production readiness, multi-tenant security, robust factuality, or quality at scale. Those require security review, load testing, representative evaluations, monitoring, and operational controls.
