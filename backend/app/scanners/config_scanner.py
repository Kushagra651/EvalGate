"""Deterministic config, secret, Docker, and dependency hygiene scanner."""

from __future__ import annotations

import re
from app.models import Finding, RepoFile

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("OpenAI / Anthropic-style key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("Groq API key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b")),
    ("HuggingFace token", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    ("GitHub PAT", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]


def scan_configs_and_secrets(files: list[RepoFile], counter_start: int = 1) -> list[Finding]:
    """Scan config files, Dockerfiles, requirements, and source for secrets & MLOps issues."""
    findings: list[Finding] = []
    idx = counter_start

    def next_id() -> str:
        nonlocal idx
        val = f"CFG-{idx:03d}"
        idx += 1
        return val

    for rf in files:
        lower_path = rf.path.lower()
        lines = rf.content.splitlines()

        # 1. Committed .env file (non-example)
        if lower_path == ".env" or (lower_path.endswith("/.env") and "example" not in lower_path):
            findings.append(
                Finding(
                    id=next_id(),
                    category="security_secret",
                    severity="CRITICAL",
                    title="`.env` file committed directly to repository",
                    file_path=rf.path,
                    line_start=1,
                    line_end=max(1, min(len(lines), 5)),
                    evidence="(redacted .env file presence)",
                    explanation=(
                        "Committing `.env` risks exposing API keys and database credentials in git history. "
                        "Add `.env` to `.gitignore` and keep only `.env.example` in version control."
                    ),
                    suggested_patch="# In .gitignore:\n.env\n.env.*",
                    source="config_scan",
                )
            )

        # 2. Hardcoded secret patterns
        for line_no, line in enumerate(lines, start=1):
            if "example" in lower_path or "your_" in line.lower() or "xxx" in line.lower():
                continue
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        Finding(
                            id=next_id(),
                            category="security_secret",
                            severity="CRITICAL",
                            title=f"Potential hardcoded {label} detected",
                            file_path=rf.path,
                            line_start=line_no,
                            line_end=line_no,
                            evidence=line[:40] + "...[REDACTED]",
                            explanation="Hardcoded credentials in source or config can be scraped immediately from public repos.",
                            suggested_patch='api_key = os.environ["API_KEY"]',
                            source="config_scan",
                        )
                    )

        # 3. Unpinned requirements.txt
        if lower_path.endswith("requirements.txt"):
            unpinned = [
                (i + 1, ln.strip())
                for i, ln in enumerate(lines)
                if ln.strip()
                and not ln.strip().startswith(("#", "-"))
                and not any(op in ln for op in ("==", ">=", "~=", "<="))
            ]
            if len(unpinned) >= 3:
                first_ln = unpinned[0][0]
                findings.append(
                    Finding(
                        id=next_id(),
                        category="mlops_infra",
                        severity="LOW",
                        title=f"{len(unpinned)} unpinned dependencies in `{rf.path}`",
                        file_path=rf.path,
                        line_start=first_ln,
                        line_end=unpinned[-1][0],
                        evidence=", ".join(x[1] for x in unpinned[:5]),
                        explanation="Unpinned packages cause non-reproducible builds when upstream LLM/ML libraries break APIs.",
                        source="config_scan",
                    )
                )

        # 4. Dockerfile checks
        if "dockerfile" in lower_path:
            if ":latest" in rf.content:
                line_no = next((i + 1 for i, l in enumerate(lines) if ":latest" in l), 1)
                findings.append(
                    Finding(
                        id=next_id(),
                        category="mlops_infra",
                        severity="MEDIUM",
                        title="Dockerfile uses mutable `:latest` base image tag",
                        file_path=rf.path,
                        line_start=line_no,
                        line_end=line_no,
                        evidence=lines[line_no - 1].strip(),
                        explanation="Pin a specific minor version (e.g. `python:3.11-slim`) for deterministic container builds.",
                        source="config_scan",
                    )
                )

    return findings
