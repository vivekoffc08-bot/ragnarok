"""Measure retrieval ranking against known relevant chunk IDs; no LLM judge used."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services.providers import embed_text
from app.services.repository import hybrid_search


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.dataset.read_text().splitlines() if line.strip()]
    metrics = {"questions": len(rows), "precision_at_k": [], "recall_at_k": [], "mrr": [], "hit_at_k": []}
    used = 0
    for row in rows:
        relevant = set(row.get("relevant_chunk_ids", [])) - {"replace-with-real-chunk-uuid"}
        if not relevant:
            continue
        used += 1
        found = hybrid_search(row["question"], embed_text(row["question"], query=True), args.k)[:args.k]
        ids = [str(item["chunk_id"]) for item in found]
        hits = len(set(ids) & relevant)
        metrics["precision_at_k"].append(hits / args.k)
        metrics["recall_at_k"].append(hits / len(relevant))
        metrics["hit_at_k"].append(float(hits > 0))
        metrics["mrr"].append(next((1 / (rank + 1) for rank, chunk_id in enumerate(ids) if chunk_id in relevant), 0.0))
    print(json.dumps({
        "labeled_answerable_questions": used,
        "k": args.k,
        "metrics": {name: round(sum(values) / len(values), 4) if values else None for name, values in metrics.items() if name not in {"questions"}},
        "note": "Unanswerable rows require generation/abstention review and are not scored by this retrieval-only script.",
    }, indent=2))


if __name__ == "__main__":
    main()
