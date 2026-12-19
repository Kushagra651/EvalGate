"""Honest offline evaluation script for TicketPilot on 20 labeled support tickets."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.graph import resolve_ticket
from app.kb import KB_ARTICLES
from app.models import TicketInput

DATASET_PATH = Path(__file__).parent / "tickets_dataset.json"
OUTPUT_PATH = Path(__file__).parent / "ticket_eval_results.json"


def main() -> None:
    tickets = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    valid_kb_ids = {a.id for a in KB_ARTICLES}

    cat_correct = 0
    action_correct = 0
    kb_hits = 0
    kb_applicable = 0
    valid_citations = 0
    total_citations = 0
    latencies: list[float] = []
    errors: list[dict] = []

    for row in tickets:
        t = TicketInput(subject=row["subject"], body=row["body"], customer_tier=row["tier"])
        res = resolve_ticket(t)
        latencies.append(res.total_latency_ms)

        if res.category == row["expected_category"]:
            cat_correct += 1
        if res.action == row["expected_action"]:
            action_correct += 1

        if row["expected_kb"] is not None:
            kb_applicable += 1
            if res.retrieved_articles and res.retrieved_articles[0].id == row["expected_kb"]:
                kb_hits += 1

        for c in res.citations:
            total_citations += 1
            if c in valid_kb_ids:
                valid_citations += 1

        if res.category != row["expected_category"] or res.action != row["expected_action"]:
            errors.append(
                {
                    "id": row["id"],
                    "expected_category": row["expected_category"],
                    "got_category": res.category,
                    "expected_action": row["expected_action"],
                    "got_action": res.action,
                    "confidence": res.confidence,
                }
            )

    n = len(tickets)
    summary = {
        "dataset_size": n,
        "category_accuracy": round(cat_correct / n, 3),
        "routing_action_accuracy": round(action_correct / n, 3),
        "kb_top1_recall": round(kb_hits / kb_applicable, 3) if kb_applicable else 0.0,
        "citation_validity_rate": round(valid_citations / total_citations, 3) if total_citations else 1.0,
        "median_latency_ms": round(median(latencies), 2),
        "misclassified_or_misrouted": errors,
    }
    OUTPUT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
