"""MCP (Model Context Protocol) server exposing EvalGate as an agent tool."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from app.agents.graph import run_audit_on_files
from app.github_client import fetch_github_repo_files

mcp = FastMCP("evalgate-auditor")


@mcp.tool()
async def audit_github_repo(repo_url: str, max_files: int = 30, enable_llm_review: bool = True) -> dict:
    """Audit a public GitHub ML, RAG, Agent, or MLOps repository and return a structured scorecard."""
    repo_name, files, all_tree_paths = await fetch_github_repo_files(repo_url, max_files=max_files)
    report = await run_audit_on_files(
        repo_url=repo_url,
        repo_name=repo_name,
        files=files,
        enable_llm_review=enable_llm_review,
        all_tree_paths=all_tree_paths,
    )
    return report.model_dump()


if __name__ == "__main__":
    mcp.run()
