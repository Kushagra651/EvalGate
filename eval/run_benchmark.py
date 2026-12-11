"""Run EvalGate against 12 seeded ML/RAG/Agent/MLOps benchmark cases and output real metrics."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.agents.graph import _critic_verifier, run_audit_on_files
from app.models import Finding, RepoFile

BENCHMARK_CASES: list[dict] = [
    {
        "id": "case_01_ml_leakage",
        "files": [
            RepoFile(
                path="train.py",
                content=(
                    "from sklearn.preprocessing import StandardScaler\n"
                    "from sklearn.model_selection import train_test_split\n"
                    "scaler = StandardScaler()\n"
                    "X_s = scaler.fit_transform(X)\n"
                    "X_tr, X_te = train_test_split(X_s, test_size=0.2, random_state=42)\n"
                ),
            ),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["data_leakage"],
    },
    {
        "id": "case_02_ml_missing_seed_and_baseline",
        "files": [
            RepoFile(
                path="model.py",
                content=(
                    "from sklearn.model_selection import train_test_split\n"
                    "from sklearn.linear_model import LogisticRegression\n"
                    "X_tr, X_te, y_tr, y_te = train_test_split(X, y)\n"
                    "clf = LogisticRegression()\n"
                    "clf.fit(X_tr, y_tr)\n"
                ),
            ),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["reproducibility", "missing_baseline"],
    },
    {
        "id": "case_03_agent_unbounded_loop",
        "files": [
            RepoFile(
                path="agent.py",
                content=(
                    "def run_agent(q):\n"
                    "    while True:\n"
                    "        pass\n"
                ),
            ),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["agent_guardrail"],
    },
    {
        "id": "case_04_agent_unsafe_eval",
        "files": [
            RepoFile(
                path="tool.py",
                content="def calc(expr: str):\n    return eval(expr)\n",
            ),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["security_exec"],
    },
    {
        "id": "case_05_unsafe_pickle",
        "files": [
            RepoFile(
                path="loader.py",
                content="import pickle\ndef load_m(b):\n    return pickle.loads(b)\n",
            ),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["security_deserialization"],
    },
    {
        "id": "case_06_silent_except_pass",
        "files": [
            RepoFile(
                path="api.py",
                content="def call_llm():\n    try:\n        return 1/0\n    except Exception:\n        pass\n",
            ),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["error_handling"],
    },
    {
        "id": "case_07_committed_env_and_secret",
        "files": [
            RepoFile(path=".env", content="OPENAI_API_KEY=sk-proj-1234567890abcdefghijklmnop\n"),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["security_secret"],
    },
    {
        "id": "case_08_docker_latest_tag",
        "files": [
            RepoFile(path="Dockerfile", content="FROM python:latest\nWORKDIR /app\n"),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["mlops_infra"],
    },
    {
        "id": "case_09_unpinned_requirements",
        "files": [
            RepoFile(path="requirements.txt", content="fastapi\nuvicorn\nlanggraph\npydantic\n"),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["mlops_infra"],
    },
    {
        "id": "case_10_rag_without_evals",
        "files": [
            RepoFile(
                path="rag.py",
                content="from qdrant_client import QdrantClient\nclient = QdrantClient(':memory:')\n",
            ),
            RepoFile(path="tests/test_ok.py", content="def test_x(): assert True\n"),
        ],
        "expected_categories": ["rag_eval"],
    },
    {
        "id": "case_11_clean_ml_control",
        "files": [
            RepoFile(
                path="train.py",
                content=(
                    "from sklearn.dummy import DummyClassifier\n"
                    "from sklearn.model_selection import train_test_split\n"
                    "from sklearn.preprocessing import StandardScaler\n"
                    "X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42)\n"
                    "scaler = StandardScaler()\n"
                    "X_tr_s = scaler.fit_transform(X_tr)\n"
                    "dummy = DummyClassifier().fit(X_tr_s, y_tr)\n"
                ),
            ),
            RepoFile(path="tests/test_train.py", content="def test_ok(): assert True\n"),
        ],
        "expected_categories": [],
    },
    {
        "id": "case_12_clean_agent_control",
        "files": [
            RepoFile(
                path="agent.py",
                content=(
                    "def run_agent(max_steps: int = 5):\n"
                    "    for step in range(max_steps):\n"
                    "        if step == 2:\n"
                    "            return 'done'\n"
                ),
            ),
            RepoFile(path="requirements.txt", content="langgraph==0.2.45\npydantic==2.9.0\n"),
            RepoFile(path="tests/test_agent.py", content="def test_ok(): assert True\n"),
        ],
        "expected_categories": [],
    },
]


async def main() -> None:
    tp = 0
    fp = 0
    fn = 0
    latencies: list[float] = []
    case_results: list[dict] = []

    for case in BENCHMARK_CASES:
        report = await run_audit_on_files(
            repo_url=f"benchmark://{case['id']}",
            repo_name=case["id"],
            files=case["files"],
            enable_llm_review=False,
        )
        latencies.append(report.total_latency_ms)
        detected = {f.category for f in report.findings}
        expected = set(case["expected_categories"])

        case_tp = len(detected & expected)
        case_fp = len(detected - expected)
        case_fn = len(expected - detected)
        tp += case_tp
        fp += case_fp
        fn += case_fn

        case_results.append(
            {
                "id": case["id"],
                "expected": sorted(expected),
                "detected": sorted(detected),
                "score": report.score,
                "latency_ms": report.total_latency_ms,
                "tp": case_tp,
                "fp": case_fp,
                "fn": case_fn,
            }
        )

    precision = round(tp / (tp + fp), 4) if (tp + fp) else 1.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 1.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) else 0.0

    # Adversarial Critic Gate Benchmark: 4 hallucinated + 2 valid LLM findings
    critic_files = [RepoFile(path="pipeline.py", content="x_train = split_data()\nmodel.fit(x_train)\n")]
    valid_base = Finding(
        id="V-1", category="bug", severity="HIGH", title="Valid", file_path="pipeline.py",
        line_start=1, line_end=1, evidence="split_data()", explanation="Valid", source="llm_reviewer", verified=False,
    )
    adversarial_llm = [
        valid_base,
        valid_base.model_copy(update={"id": "V-2", "line_start": 2, "line_end": 2, "evidence": "model.fit(x_train)"}),
        valid_base.model_copy(update={"id": "H-1", "file_path": "missing_file.py"}),
        valid_base.model_copy(update={"id": "H-2", "line_start": 99, "line_end": 100}),
        valid_base.model_copy(update={"id": "H-3", "evidence": "completely_fabricated_symbol"}),
        valid_base.model_copy(update={"id": "H-4", "line_start": 1, "line_end": 50}),
    ]
    critic_res = _critic_verifier({
        "files": critic_files, "static_findings": [], "llm_findings": adversarial_llm,
        "critic_iterations": 0, "critic_rejected_count": 0, "trace": [],
    })
    critic_catch_rate = round(critic_res["critic_rejected_count"] / 4, 4)
    critic_retention_rate = round(len(critic_res["verified_findings"]) / 2, 4)

    summary = {
        "benchmark_cases": len(BENCHMARK_CASES),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
        "critic_hallucination_catch_rate": critic_catch_rate,
        "critic_valid_retention_rate": critic_retention_rate,
        "median_latency_ms": round(median(latencies), 2),
        "max_latency_ms": round(max(latencies), 2),
        "cases": case_results,
    }

    out_path = Path(__file__).resolve().parent / "benchmark_results.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
