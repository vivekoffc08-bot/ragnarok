# RAG architecture trade-offs — when to add complexity

The supplied adaptive-RAG design is a useful catalog of options, not a requirement to implement every named technique. Add a component only when a measured failure justifies its latency, cost, and operational burden.

| Method | What it does | Useful when | Cost / risk | Ragnarok status |
|---|---|---|---|---|
| Basic dense retrieval | Query vector retrieves nearby chunk vectors | Paraphrase and conceptual search | Misses exact identifiers; score calibration | Implemented as one search channel |
| BM25 / full text | Keyword term weighting retrieves lexical matches | Names, codes, exact phrases, rare tokens | Wording mismatch; stemming/language config | PostgreSQL FTS channel implemented |
| Hybrid search + RRF | Merges semantic and lexical rankings | Corpus has both natural-language and exact-term questions | Candidate size/weights need evaluation | Implemented |
| Cross-encoder reranker | Scores query and candidate together | Top-k candidate set is noisy and precision matters | Extra model call, latency, GPU/API cost | Not implemented; benchmark later |
| Query rewrite | Makes query more retrieval-friendly | Conversation references, abbreviations, vague wording | Rewrite can change intent and hide exact terms | Not implemented |
| Query decomposition | Splits multi-hop questions into subqueries | Questions need evidence from several sections | More calls; requires evidence aggregation | Not implemented |
| HyDE | Generates hypothetical answer text for vector retrieval | Query is abstract and embedding mismatch is observed | Generated text can steer search incorrectly | Not implemented |
| RAPTOR | Recursively clusters/summarizes chunks for hierarchical retrieval | Very large corpora need both local detail and global themes | Complex index build, summary errors, duplicated storage | Not implemented |
| CRAG / corrective strategy | Grades evidence and retries/refines/falls back | Retrieval misses remain common and fallback corpus exists | Judge cost, loops, unpredictable latency | Simple score-based abstention only; not full CRAG |
| Web fallback | Searches external web if corpus is insufficient | Product explicitly allows current public facts | Privacy, source quality, security, citations, API cost | Not implemented |
| Agentic retrieval | LLM chooses tools and repeated steps | Tasks require dynamic tool use and planning | Harder to bound, debug, secure, and evaluate | Not needed for single-turn document QA |

## Why not implement all methods now?

More components do not automatically mean better retrieval. Each can introduce a new failure mode and needs independent measurement. Begin with a transparent baseline and a set of real questions. Add the least complex change that addresses an observed failure. Keep an ablation record showing whether it improves the target metric enough to justify cost.

## A disciplined upgrade path

1. Build labeled questions and identify which cases the baseline misses.
2. If semantic misses exact strings, evaluate query normalization and lexical weights.
3. If top candidates contain the evidence but noisy order harms answers, evaluate a reranker.
4. If questions span multiple passages, evaluate decomposition and evidence aggregation.
5. If very large corpora need global summaries, test RAPTOR-style hierarchical retrieval against flat chunk retrieval.
6. If local documents cannot answer by design, add web retrieval only with explicit product policy, source provenance, and privacy controls.
7. Add adaptive routing only when it selects strategies based on a repeatable signal and improves held-out results.

## How to answer “What would you improve?”

> First I would create a representative labeled question set and establish retrieval and answer baselines. Then I would inspect misses. If lexical-only queries are failing, I would compare hybrid weights; if relevant evidence is present but ranked poorly, I would test a reranker. I would add one change at a time and check quality, latency, and cost on a held-out set. I would not add a more complex RAG pattern just because it is popular.
