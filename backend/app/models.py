"""Strict Pydantic v2 schemas for EvalGate multi-agent repo auditing."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

RepoCategory = Literal["ML", "RAG", "AGENT", "MLOPS", "GENERAL"]
Severity = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]


class RepoFile(BaseModel):
    """In-memory representation of a repository file."""

    path: str
    content: str
    size_bytes: int = 0


class Finding(BaseModel):
    """Single audit finding with deterministic file/line grounding."""

    id: str
    category: str
    severity: Severity
    title: str
    file_path: str
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    evidence: str
    explanation: str
    suggested_patch: Optional[str] = None
    source: Literal["static_ast", "config_scan", "llm_reviewer"] = "static_ast"
    verified: bool = True


class TraceStep(BaseModel):
    """Execution telemetry for a single LangGraph node."""

    node: str
    status: Literal["ok", "retry", "skipped", "fallback", "error"] = "ok"
    latency_ms: float
    tokens_in: int = 0
    tokens_out: int = 0
    summary: str


class AuditRequest(BaseModel):
    """Request payload for auditing a public GitHub repository."""

    repo_url: str = Field(..., description="Public GitHub repository URL or owner/repo")
    max_files: int = Field(default=35, ge=5, le=80)
    enable_llm_review: bool = Field(
        default=True,
        description="Run LLM deep-review + patch/test generation when API keys are configured",
    )


class AuditReport(BaseModel):
    """Complete structured output of an EvalGate multi-agent audit."""

    repo_url: str
    repo_name: str
    detected_stacks: list[RepoCategory]
    files_scanned: int
    score: int = Field(ge=0, le=100)
    grade: Literal["A", "B", "C", "D", "F"]
    findings: list[Finding]
    generated_tests: str
    runtime_unverified_notes: list[str]
    critic_iterations: int = 0
    critic_rejected_count: int = 0
    total_latency_ms: float = 0.0
    total_tokens: int = 0
    llm_provider_used: str = "none (static-only)"
    trace: list[TraceStep] = Field(default_factory=list)
