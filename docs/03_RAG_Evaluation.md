# RAG evaluation — metrics, dataset, and error analysis

Evaluation answers two separate questions: did retrieval find useful evidence, and did generation use it correctly? Do not use “RAG accuracy” as if it were one universally defined score.

## Build a small gold set first

Create 30–60 questions from documents you own. For each row, record:

- question;
- expected answer or key facts;
- relevant document and chunk IDs (allow multiple relevant passages);
- answerable: yes/no;
- category: exact keyword, paraphrase, multi-hop, numeric, metadata filter, or unanswerable;
- notes about acceptable variants.

Split examples into a tuning set and a held-out set. Do not tune a threshold on the held-out examples and then report that same score as an unbiased result. Include questions with no answer in the corpus to measure false confident answers.

## Retrieval metrics

Let `R` be the relevant chunks and `TopK(q)` the first k retrieved chunks for question q.

### Precision@k

`|TopK ∩ R| / k`

Share of retrieved items that are relevant. Useful when noisy context harms generation. It can penalize a system that retrieves one crucial passage plus several helpful supporting passages.

### Recall@k

`|TopK ∩ R| / |R|`

Share of labeled relevant evidence found. Useful when missing evidence causes incomplete answers.

### Mean Reciprocal Rank (MRR)

`mean(1 / rank(first relevant result))`; questions with no relevant result contribute zero under the common convention. Rewards placing the first useful passage high.

### nDCG@k

Discounted cumulative gain normalized by the ideal ordering. Use graded relevance (for example 0 = irrelevant, 1 = related, 2 = useful, 3 = directly supports answer) when relevance is not binary.

### Hit rate / Success@k

Fraction of questions with at least one relevant chunk in the top k. Easy to explain, but ignores how many relevant chunks were found and their order.

## Answer metrics

### Answer correctness

Compare the answer with reference facts. Use exact match only for constrained outputs; for open-ended answers, use a clear rubric and human review or a calibrated judge.

### Faithfulness / groundedness

For each factual claim, ask whether the retrieved evidence supports it. Separate “supported by context” from “true in the world.” A source citation that is present but irrelevant is not faithful.

### Answer relevance

Does the response answer what was asked, at the right scope? Relevant wording alone does not establish correctness.

### Citation precision and coverage

Precision: fraction of cited passages that support the associated claim. Coverage: fraction of answer claims with at least one adequate citation. A response can have good retrieval but poor citation mapping.

### Abstention quality

For unanswerable questions, measure the rate of unsupported answers (false answer rate) and the rate of unnecessary abstentions on answerable questions. Tune this trade-off on labeled cases.

### LLM-as-judge caution

LLM judges can score semantic answer quality at scale, but are not ground truth. They may favor fluent answers, miss subtle unsupported claims, or correlate with the generation model. Compare judge decisions with human labels on a sample and version the judge prompt/model.

## Operational measures

- p50/p95 total latency and per-stage latency;
- provider/database error and timeout rate;
- input/output tokens and estimated cost per successful answer;
- ingestion success, failure, retry, and duplicate rates;
- answerable vs unanswerable behavior;
- performance by question category and document type.

## A practical experiment sequence

1. Freeze documents, question set, model versions, and baseline config.
2. Evaluate semantic-only, lexical-only, and hybrid (RRF) retrieval.
3. Compare chunk sizes/overlap with all other variables fixed.
4. Choose k and context cap from retrieval recall plus latency/noise.
5. Evaluate answer correctness, faithfulness, citation support, and abstention separately.
6. Inspect failures by stage: extraction → chunks → retrieval → ranking → context → answer.
7. Change one factor, rerun the same set, and keep a held-out final check.
8. Report dataset size and limitations next to scores. A tiny self-created set is useful engineering evidence, not a universal benchmark.

## Metrics used by Ragnarok

The `eval/run_eval.py` CLI measures Recall@k, Precision@k, MRR, and Hit@k from labeled expected chunk IDs. It does **not** score answer faithfulness or correctness automatically. Review generated answers and citations with a separate human rubric. The live API exposes stage timings and retrieval scores, but those values are diagnostic, not quality metrics.

## Example scorecard template

| Run | Dataset/split | Retrieval | Recall@5 | MRR | Hit@5 | Faithfulness review | p95 latency | Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| Baseline | Fill after building set | Hybrid RRF | — | — | — | — | — | Pin models/config |
| Variant A | Same held-out set | Vector only | — | — | — | — | — | One change only |
| Variant B | Same held-out set | Hybrid + reranker | — | — | — | — | — | Add only if justified |

## References

- [RAGAS metrics](https://docs.ragas.io/en/stable/concepts/metrics/)
- [BEIR benchmark paper](https://arxiv.org/abs/2104.08663)
- [Supabase hybrid search](https://supabase.com/docs/guides/ai/hybrid-search)
