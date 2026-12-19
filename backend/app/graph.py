"""Simple 4-node LangGraph pipeline for TicketPilot support ticket triage & resolution.

Nodes:
  1. triage_node    — classifies category & priority
  2. retriever_node — fetches top-3 matching Help Center KB articles
  3. drafter_node   — writes a grounded reply citing KB article IDs (LLM if configured, else deterministic)
  4. guardrail_node — auto-responds or escalates to a human queue based on confidence & policy rules
"""

from __future__ import annotations

import os
import re
import time
from typing import TypedDict

from app.kb import KB_ARTICLES, retrieve_articles
from app.models import (
    Action,
    Category,
    Priority,
    RetrievedArticle,
    TicketInput,
    TicketResult,
    TraceStep,
)

CONFIDENCE_THRESHOLD = 0.42

CATEGORY_KEYWORDS: dict[Category, tuple[str, ...]] = {
    "security": ("hacked", "breach", "unauthorized", "stolen", "compromised", "vulnerability", "data leak", "phishing"),
    "billing": ("refund", "charge", "charged", "invoice", "payment", "credit card", "card declined", "billing", "subscription", "cancel plan", "upgrade", "downgrade", "overcharged", "duplicate charge"),
    "bug": ("429", "500", "error", "crash", "blank screen", "timeout", "webhook", "not working", "broken", "bug", "slow", "rate limit", "failing"),
    "account": ("password", "reset", "locked", "2fa", "mfa", "sso", "saml", "login", "sign in", "invite", "team member", "export", "gdpr", "delete account"),
    "feature_request": ("feature request", "suggestion", "roadmap", "would love", "please add", "dark mode", "integration request"),
}

URGENT_KEYWORDS = ("breach", "hacked", "unauthorized", "production down", "outage", "urgent", "asap", "data leak", "compromised")
HIGH_KEYWORDS = ("500", "cannot login", "locked out", "double charged", "duplicate charge", "overcharged", "webhook failing")
HIGH_RISK_REFUND_RE = re.compile(r"\$\s*([1-9]\d{2,})")


class TicketState(TypedDict, total=False):
    ticket: TicketInput
    category: Category
    priority: Priority
    retrieved_articles: list[RetrievedArticle]
    draft_reply: str
    citations: list[str]
    confidence: float
    action: Action
    escalation_reason: str | None
    mode: str
    trace: list[TraceStep]


def triage_node(state: TicketState) -> TicketState:
    t0 = time.perf_counter()
    ticket = state["ticket"]
    text = f"{ticket.subject} {ticket.body}".lower()

    scores: dict[Category, int] = {}
    for cat, kws in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in text)
        if hits:
            scores[cat] = hits

    # Security takes precedence if mentioned
    if scores.get("security", 0) > 0:
        category: Category = "security"
    elif scores:
        category = max(scores, key=lambda c: scores[c])
    else:
        category = "general"

    if category == "security" or any(kw in text for kw in URGENT_KEYWORDS):
        priority: Priority = "urgent"
    elif any(kw in text for kw in HIGH_KEYWORDS) or (ticket.customer_tier == "enterprise" and category in {"bug", "billing"}):
        priority = "high"
    elif category == "feature_request":
        priority = "low"
    else:
        priority = "medium"

    dt = (time.perf_counter() - t0) * 1000
    trace = list(state.get("trace", []))
    trace.append(
        TraceStep(
            node="triage_agent",
            status="ok",
            latency_ms=round(dt, 2),
            detail=f"Classified as category={category}, priority={priority}",
        )
    )
    return {**state, "category": category, "priority": priority, "trace": trace}


def retriever_node(state: TicketState) -> TicketState:
    t0 = time.perf_counter()
    ticket = state["ticket"]
    query = f"{ticket.subject} {ticket.body}"
    articles = retrieve_articles(query, top_k=3)

    dt = (time.perf_counter() - t0) * 1000
    trace = list(state.get("trace", []))
    top_info = f"{articles[0].id} (score={articles[0].score})" if articles else "no matches"
    trace.append(
        TraceStep(
            node="kb_retriever",
            status="ok" if articles else "fallback",
            latency_ms=round(dt, 2),
            detail=f"Retrieved {len(articles)} articles; top={top_info}",
        )
    )
    return {**state, "retrieved_articles": articles, "trace": trace}


def drafter_node(state: TicketState) -> TicketState:
    t0 = time.perf_counter()
    ticket = state["ticket"]
    articles = state.get("retrieved_articles", [])
    category = state.get("category", "general")
    mode = "deterministic"

    if not articles:
        draft = (
            "Thanks for reaching out. I couldn't find a specific Help Center article that answers "
            "this question confidently, so I'm routing your ticket to a human support specialist "
            "who will follow up shortly."
        )
        citations: list[str] = []
    else:
        top = articles[0]
        kb_map = {a.id: a for a in KB_ARTICLES}
        full_article = kb_map[top.id]
        citations = [top.id]
        if len(articles) > 1 and articles[1].score >= 0.45:
            citations.append(articles[1].id)

        # Optional LLM polish if an API key is configured
        llm_reply = _try_llm_draft(ticket, full_article.id, full_article.title, full_article.content)
        if llm_reply:
            draft = llm_reply
            mode = "llm"
        else:
            draft = (
                f"Hi there — thanks for contacting support regarding your {category.replace('_', ' ')} request.\n\n"
                f"Based on our Help Center guide **{full_article.title}** [{full_article.id}]:\n"
                f"{full_article.content}\n\n"
                "If this doesn't resolve your issue, simply reply to this ticket and a specialist will jump in."
            )

    dt = (time.perf_counter() - t0) * 1000
    trace = list(state.get("trace", []))
    trace.append(
        TraceStep(
            node="drafter_agent",
            status="ok",
            latency_ms=round(dt, 2),
            detail=f"Drafted reply ({mode}) with citations={citations}",
        )
    )
    return {**state, "draft_reply": draft, "citations": citations, "mode": mode, "trace": trace}


def _try_llm_draft(ticket: TicketInput, kb_id: str, kb_title: str, kb_content: str) -> str | None:
    """Use Gemini if GEMINI_API_KEY is set; otherwise return None to use deterministic template."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from google import genai  # optional dependency

        client = genai.Client(api_key=api_key)
        prompt = (
            "You are a concise, polite customer support agent. Answer ONLY using the KB article below "
            f"and cite [{kb_id}]. Do not invent policies.\n\n"
            f"Ticket Subject: {ticket.subject}\n"
            f"Ticket Body: {ticket.body}\n\n"
            f"KB Article [{kb_id}] {kb_title}: {kb_content}"
        )
        resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return (resp.text or "").strip() or None
    except Exception:
        return None


def guardrail_node(state: TicketState) -> TicketState:
    t0 = time.perf_counter()
    ticket = state["ticket"]
    category = state.get("category", "general")
    priority = state.get("priority", "medium")
    articles = state.get("retrieved_articles", [])
    top_score = articles[0].score if articles else 0.0
    text = f"{ticket.subject} {ticket.body}".lower()

    escalation_reason: str | None = None
    action: Action = "auto_respond"

    if category == "security":
        action = "escalate_human"
        escalation_reason = "Security / unauthorized access tickets always escalate to a human specialist."
    elif priority == "urgent":
        action = "escalate_human"
        escalation_reason = "Urgent priority ticket requires immediate human review."
    elif category == "billing" and HIGH_RISK_REFUND_RE.search(text) and "refund" in text:
        action = "escalate_human"
        escalation_reason = "High-value refund request ($100+) requires manual billing approval."
    elif top_score < CONFIDENCE_THRESHOLD:
        action = "escalate_human"
        escalation_reason = f"Low KB retrieval confidence ({top_score:.2f} < {CONFIDENCE_THRESHOLD:.2f})."

    dt = (time.perf_counter() - t0) * 1000
    trace = list(state.get("trace", []))
    trace.append(
        TraceStep(
            node="guardrail_router",
            status="escalated" if action == "escalate_human" else "ok",
            latency_ms=round(dt, 2),
            detail=escalation_reason or f"Passed policy gate (confidence={top_score:.2f}); auto-responded.",
        )
    )
    return {
        **state,
        "confidence": top_score,
        "action": action,
        "escalation_reason": escalation_reason,
        "trace": trace,
    }


def resolve_ticket(ticket: TicketInput) -> TicketResult:
    """Run the 4-node pipeline using LangGraph if installed, otherwise sequential fallback."""
    t_start = time.perf_counter()
    initial_state: TicketState = {"ticket": ticket, "trace": []}

    try:
        from langgraph.graph import END, StateGraph

        builder = StateGraph(TicketState)
        builder.add_node("triage", triage_node)
        builder.add_node("retrieve", retriever_node)
        builder.add_node("draft", drafter_node)
        builder.add_node("guardrail", guardrail_node)
        builder.set_entry_point("triage")
        builder.add_edge("triage", "retrieve")
        builder.add_edge("retrieve", "draft")
        builder.add_edge("draft", "guardrail")
        builder.add_edge("guardrail", END)
        app_graph = builder.compile()
        final_state = app_graph.invoke(initial_state)
    except Exception:
        state = triage_node(initial_state)
        state = retriever_node(state)
        state = drafter_node(state)
        final_state = guardrail_node(state)

    total_ms = round((time.perf_counter() - t_start) * 1000, 2)
    return TicketResult(
        category=final_state["category"],
        priority=final_state["priority"],
        action=final_state["action"],
        confidence=final_state["confidence"],
        escalation_reason=final_state.get("escalation_reason"),
        draft_reply=final_state["draft_reply"],
        citations=final_state.get("citations", []),
        retrieved_articles=final_state.get("retrieved_articles", []),
        trace=final_state.get("trace", []),
        total_latency_ms=total_ms,
        mode=final_state.get("mode", "deterministic"),  # type: ignore[arg-type]
    )
