# Offline evaluation

The dataset schema is JSONL: one JSON object per line with `question`, `relevant_chunk_ids` (gold chunk IDs), and optionally `answerable` / `reference_answer`.

Use a local copy of the evaluation rows after uploading your own documents. Replace example IDs with real chunk IDs surfaced by the API trace. Do not report example rows as measured performance.

Run from `backend/` after installing dependencies and setting its `.env`:

```bash
python ../eval/run_eval.py ../eval/questions.example.jsonl --k 5
```
