"""FastAPI entrypoint for EvalGate Multi-Agent Repo Auditor."""

from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
from fastapi.middleware.cors import CORSMiddleware

from app.agents.graph import run_audit_on_files
from app.github_client import fetch_github_repo_files
from app.models import AuditReport, AuditRequest, RepoFile

app = FastAPI(
    title="EvalGate API",
    description="Multi-Agent ML, RAG, Agent, and MLOps Repository Auditor",
    version="1.0.0",
)

allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BENCHMARK_FILE = Path(__file__).resolve().parents[2] / "eval" / "benchmark_results.json"

SAMPLE_BUGGY_FILES = [
    RepoFile(
        path="train.py",
        content=(
            "import pandas as pd\n"
            "from sklearn.model_selection import train_test_split\n"
            "from sklearn.preprocessing import StandardScaler\n"
            "from sklearn.ensemble import RandomForestClassifier\n\n"
            "df = pd.read_csv('data.csv')\n"
            "X, y = df.drop('target', axis=1), df['target']\n"
            "scaler = StandardScaler()\n"
            "X_scaled = scaler.fit_transform(X)\n"
            "X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2)\n"
            "clf = RandomForestClassifier()\n"
            "clf.fit(X_train, y_train)\n"
        ),
    ),
    RepoFile(
        path="agent_loop.py",
        content=(
            "import os\n\n"
            "def run_agent(prompt: str):\n"
            "    while True:\n"
            "        try:\n"
            "            result = eval(prompt)\n"
            "            return result\n"
            "        except Exception:\n"
            "            pass\n"
        ),
    ),
    RepoFile(
        path=".env",
        content="OPENAI_API_KEY=sk-proj-1234567890abcdefghijklmnop\n",
    ),
]


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "evalgate"}


@app.get("/api/presets")
async def get_presets() -> list[dict[str, str]]:
    return [
        {
            "label": "FintelRAG (SEC 10-K RAG)",
            "repo_url": "https://github.com/Kushagra651/FintelRAG",
            "tag": "RAG",
        },
        {
            "label": "SentinelML (MLOps + Drift)",
            "repo_url": "https://github.com/Kushagra651/SentinelML",
            "tag": "MLOPS",
        },
        {
            "label": "TogetherFund VC Agents",
            "repo_url": "https://github.com/Kushagra651/TogetherFund-VC-Agents",
            "tag": "AGENT",
        },
        {
            "label": "CustomerChurn (Pipeline)",
            "repo_url": "https://github.com/Kushagra651/CustomerChurn",
            "tag": "ML",
        },
    ]


@app.get("/api/benchmark")
async def get_benchmark() -> dict:
    if BENCHMARK_FILE.exists():
        return json.loads(BENCHMARK_FILE.read_text(encoding="utf-8"))
    return {"status": "not_run", "message": "Run eval/run_benchmark.py to generate metrics."}


@app.post("/api/audit/sample-buggy", response_model=AuditReport)
async def audit_sample_buggy(enable_llm_review: bool = False) -> AuditReport:
    """Instant offline demo auditing a deliberately buggy ML + Agent + Secret repo."""
    return await run_audit_on_files(
        repo_url="demo://seeded-buggy-ml-agent",
        repo_name="demo/seeded-buggy-ml-agent",
        files=SAMPLE_BUGGY_FILES,
        enable_llm_review=enable_llm_review,
    )


@app.post("/api/audit", response_model=AuditReport)
async def audit_repo(req: AuditRequest) -> AuditReport:
    try:
        repo_name, files, all_tree_paths = await fetch_github_repo_files(req.repo_url, max_files=req.max_files)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"GitHub fetch failed: {exc}") from exc

    if not files:
        raise HTTPException(status_code=400, detail="No scannable source or config files found in repository.")

    return await run_audit_on_files(
        repo_url=req.repo_url,
        repo_name=repo_name,
        files=files,
        enable_llm_review=req.enable_llm_review,
        all_tree_paths=all_tree_paths,
    )
