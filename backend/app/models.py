"""Pydantic models for TicketPilot — Multi-Agent Support Ticket Triage & Resolution."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

Category = Literal["billing", "bug", "account", "security", "feature_request", "general"]
Priority = Literal["low", "medium", "high", "urgent"]
Action = Literal["auto_respond", "escalate_human"]


class TicketInput(BaseModel):
    subject: str = Field(..., min_length=3, max_length=200)
    body: str = Field(..., min_length=5, max_length=3000)
    customer_tier: Literal["free", "pro", "enterprise"] = "pro"


class KBArticle(BaseModel):
    id: str
    title: str
    category: Category
    content: str
    tags: list[str] = Field(default_factory=list)


class RetrievedArticle(BaseModel):
    id: str
    title: str
    category: Category
    snippet: str
    score: float


class TraceStep(BaseModel):
    node: str
    status: Literal["ok", "escalated", "fallback"] = "ok"
    latency_ms: float
    detail: str


class TicketResult(BaseModel):
    category: Category
    priority: Priority
    action: Action
    confidence: float
    escalation_reason: str | None = None
    draft_reply: str
    citations: list[str] = Field(default_factory=list)
    retrieved_articles: list[RetrievedArticle] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
    total_latency_ms: float
    mode: Literal["llm", "deterministic"] = "deterministic"
