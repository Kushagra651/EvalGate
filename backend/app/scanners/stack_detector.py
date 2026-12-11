"""Deterministic stack detector for ML, RAG, Agent, and MLOps repositories."""

from __future__ import annotations

from app.models import RepoCategory, RepoFile

ML_SIGNALS = {
    "sklearn", "scikit-learn", "xgboost", "lightgbm", "catboost",
    "torch", "pytorch", "tensorflow", "keras", "train_test_split", "optuna",
}
RAG_SIGNALS = {
    "qdrant", "pinecone", "chromadb", "faiss", "weaviate", "milvus",
    "bm25", "rank_bm25", "deepeval", "ragas", "rerank", "embeddings",
    "langchain_community", "llama_index",
}
AGENT_SIGNALS = {
    "langgraph", "crewai", "autogen", "smolagents", "mcp", "tool_calls",
    "function_calling", "agent", "stategraph", "tavily", "anthropic",
    "google.genai", "groq", "openai",
}
MLOPS_SIGNALS = {
    "mlflow", "airflow", "prometheus", "grafana", "dvc", "kubeflow",
    "bentoml", "sagemaker", "vertexai", "docker", "evidently",
}


def detect_stacks(files: list[RepoFile]) -> list[RepoCategory]:
    """Infer repository AI/ML stack categories from filenames, configs, and imports."""
    corpus_parts: list[str] = []
    has_mlops_files = False

    for f in files:
        lower_path = f.path.lower()
        corpus_parts.append(lower_path)
        if (
            "dockerfile" in lower_path
            or "docker-compose" in lower_path
            or ".github/workflows" in lower_path
            or "airflow" in lower_path
            or "prometheus" in lower_path
        ):
            has_mlops_files = True
        if lower_path.endswith((".py", ".txt", ".toml", ".yaml", ".yml", ".json")) and "readme" not in lower_path:
            corpus_parts.append(f.content[:6000].lower())

    blob = "\n".join(corpus_parts)
    detected: list[RepoCategory] = []

    if any(sig in blob for sig in ML_SIGNALS):
        detected.append("ML")
    if any(sig in blob for sig in RAG_SIGNALS):
        detected.append("RAG")
    if any(sig in blob for sig in AGENT_SIGNALS):
        detected.append("AGENT")
    if has_mlops_files or any(sig in blob for sig in MLOPS_SIGNALS):
        detected.append("MLOPS")

    return detected or ["GENERAL"]
