"""Run EvalGate across famous 3rd-party open-source AI/ML/RAG/Agent repositories."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
load_dotenv(ROOT / "backend" / ".env")

from app.agents.graph import run_audit_on_files
from app.github_client import fetch_github_repo_files

FAMOUS_REPOS = [
    "https://github.com/huggingface/smolagents",
    "https://github.com/confident-ai/deepeval",
    "https://github.com/langchain-ai/langgraph",
    "https://github.com/stanfordnlp/dspy",
    "https://github.com/mlflow/mlflow",
    "https://github.com/run-llama/llama_index",
    "https://github.com/crewAIInc/crewAI",
]


async def main() -> None:
    results: list[dict] = []

    for url in FAMOUS_REPOS:
        try:
            repo_name, files, all_tree_paths = await fetch_github_repo_files(url, max_files=50)
            report = await run_audit_on_files(
                repo_url=url,
                repo_name=repo_name,
                files=files,
                enable_llm_review=True,
                all_tree_paths=all_tree_paths,
            )
            results.append(
                {
                    "repo": report.repo_name,
                    "stacks": report.detected_stacks,
                    "files_scanned": report.files_scanned,
                    "score": report.score,
                    "grade": report.grade,
                    "findings_count": len(report.findings),
                    "critic_rejected": report.critic_rejected_count,
                    "latency_ms": report.total_latency_ms,
                    "tokens": report.total_tokens,
                    "provider": report.llm_provider_used,
                    "all_findings": [
                        {
                            "id": f.id,
                            "severity": f.severity,
                            "category": f.category,
                            "title": f.title,
                            "file": f"{f.file_path}:{f.line_start}",
                            "evidence": f.evidence[:160],
                        }
                        for f in report.findings
                    ],
                }
            )
        except Exception as exc:
            results.append({"repo": url, "error": str(exc)})

    out_path = ROOT / "eval" / "public_audit_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
