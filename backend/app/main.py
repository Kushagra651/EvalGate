"""FastAPI entrypoint for TicketPilot — deployable Support Ticket Triage & Resolution API."""

from __future__ import annotations

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.graph import resolve_ticket
from app.kb import KB_ARTICLES
from app.models import KBArticle, TicketInput, TicketResult

app = FastAPI(
    title="TicketPilot API",
    description="Simple, defensible 4-node LangGraph support ticket triage & grounded resolution API.",
    version="1.0.0",
)

allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_stats = {"total": 0, "auto_responded": 0, "escalated": 0}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ticketpilot"}


@app.get("/api/v1/kb", response_model=list[KBArticle])
def list_kb() -> list[KBArticle]:
    return KB_ARTICLES


@app.get("/api/v1/metrics")
def metrics() -> dict[str, float | int]:
    total = _stats["total"]
    return {
        "total_tickets": total,
        "auto_responded": _stats["auto_responded"],
        "escalated": _stats["escalated"],
        "escalation_rate": round(_stats["escalated"] / total, 3) if total else 0.0,
    }


@app.post("/api/v1/tickets/resolve", response_model=TicketResult)
def resolve(ticket: TicketInput) -> TicketResult:
    result = resolve_ticket(ticket)
    _stats["total"] += 1
    if result.action == "escalate_human":
        _stats["escalated"] += 1
    else:
        _stats["auto_responded"] += 1
    return result
