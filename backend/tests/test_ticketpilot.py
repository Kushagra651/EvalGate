"""Unit and integration tests for TicketPilot."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.graph import resolve_ticket
from app.main import app
from app.models import TicketInput

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == "ticketpilot"


def test_duplicate_charge_auto_responds_with_citation():
    res = resolve_ticket(
        TicketInput(
            subject="Duplicate charge on invoice",
            body="I was charged twice for $49 this month and need a refund.",
            customer_tier="pro",
        )
    )
    assert res.category == "billing"
    assert res.action == "auto_respond"
    assert "KB-001" in res.citations
    assert len(res.trace) == 4


def test_security_ticket_always_escalates():
    res = resolve_ticket(
        TicketInput(
            subject="Unauthorized access",
            body="I think someone hacked our account and stole an API key.",
            customer_tier="enterprise",
        )
    )
    assert res.category == "security"
    assert res.priority == "urgent"
    assert res.action == "escalate_human"
    assert res.escalation_reason is not None


def test_high_value_refund_escalates():
    res = resolve_ticket(
        TicketInput(
            subject="Refund $250 annual plan",
            body="Please refund my $250 annual renewal charge from yesterday.",
            customer_tier="pro",
        )
    )
    assert res.category == "billing"
    assert res.action == "escalate_human"


def test_out_of_scope_ticket_escalates_on_low_confidence():
    res = resolve_ticket(
        TicketInput(
            subject="Legal MSA redlines",
            body="Can your lawyers sign our custom HIPAA addendum?",
            customer_tier="enterprise",
        )
    )
    assert res.action == "escalate_human"


def test_api_resolve_and_metrics():
    resp = client.post(
        "/api/v1/tickets/resolve",
        json={"subject": "HTTP 429 error", "body": "Our API keeps getting 429 rate limit errors."},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["category"] == "bug"
    assert data["action"] == "auto_respond"

    m = client.get("/api/v1/metrics")
    assert m.status_code == 200
    assert m.json()["total_tickets"] >= 1
