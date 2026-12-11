"""Async GitHub repository fetcher using the GitHub REST API (no local git clone needed)."""

from __future__ import annotations

import asyncio
import os
import re
from urllib.parse import urlparse

import httpx

from app.models import RepoFile

PRIORITY_NAMES = {
    "requirements.txt",
    "pyproject.toml",
    "dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    ".env",
    ".env.example",
    "readme.md",
}

ALLOWED_EXTS = (".py", ".yaml", ".yml", ".toml", ".txt", ".json", ".md")


def parse_github_repo(repo_url: str) -> tuple[str, str]:
    """Extract (owner, repo) from a GitHub URL or 'owner/repo' shorthand."""
    cleaned = repo_url.strip().rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]

    if "github.com" in cleaned:
        parsed = urlparse(cleaned)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")
        return parts[0], parts[1]

    if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", cleaned):
        owner, repo = cleaned.split("/", 1)
        return owner, repo

    raise ValueError(f"Expected GitHub URL or 'owner/repo', got: {repo_url}")


def _file_priority(path: str) -> tuple[int, str]:
    lower = path.lower()
    base = lower.rsplit("/", 1)[-1]
    if base in PRIORITY_NAMES:
        return (0, lower)
    if ".github/workflows" in lower:
        return (1, lower)
    if lower.endswith(".py") and "test" not in lower:
        return (2, lower)
    if lower.endswith((".yaml", ".yml", ".toml")):
        return (3, lower)
    if lower.endswith(".py"):
        return (4, lower)
    return (5, lower)


async def fetch_github_repo_files(repo_url: str, max_files: int = 35) -> tuple[str, list[RepoFile], list[str]]:
    """Fetch prioritized source/config files and full repo tree paths from a public GitHub repo."""
    owner, repo = parse_github_repo(repo_url)
    repo_name = f"{owner}/{repo}"

    headers = {"Accept": "application/vnd.github+json", "User-Agent": "EvalGate-Auditor"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
        meta_resp = await client.get(f"https://api.github.com/repos/{owner}/{repo}")
        if meta_resp.status_code == 404:
            raise ValueError(f"Repository '{repo_name}' not found or private.")
        meta_resp.raise_for_status()
        default_branch = meta_resp.json().get("default_branch", "main")

        tree_resp = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/{default_branch}?recursive=1"
        )
        tree_resp.raise_for_status()
        tree_items = tree_resp.json().get("tree", [])

        all_tree_paths: list[str] = []
        candidates: list[tuple[str, int]] = []
        for item in tree_items:
            if item.get("type") != "blob":
                continue
            path = item.get("path", "")
            all_tree_paths.append(path)
            size = int(item.get("size", 0))
            lower = path.lower()
            if size > 120_000:
                continue
            if any(skip in lower for skip in ("node_modules/", ".venv/", "venv/", "__pycache__/", ".git/", "_vendor/")):
                continue
            base = lower.rsplit("/", 1)[-1]
            if base in PRIORITY_NAMES or "dockerfile" in base or lower.endswith(ALLOWED_EXTS):
                candidates.append((path, size))

        candidates.sort(key=lambda x: _file_priority(x[0]))
        selected = candidates[:max_files]

        sem = asyncio.Semaphore(10)

        async def _fetch_one(path: str, size: int) -> RepoFile | None:
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{default_branch}/{path}"
            async with sem:
                r = await client.get(raw_url)
            if r.status_code == 200:
                return RepoFile(path=path, content=r.text, size_bytes=size)
            return None

        fetched = await asyncio.gather(*(_fetch_one(p, s) for p, s in selected))
        files = [rf for rf in fetched if rf is not None]

    return repo_name, files, all_tree_paths
