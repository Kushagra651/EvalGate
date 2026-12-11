# EvalGate — Multi-Agent ML, RAG & Agent Repo Auditor

> Stateful **LangGraph** multi-agent system that audits GitHub ML, RAG, AI Agent, and MLOps repositories using deterministic Python `ast` + config/secret scanners, LLM deep review (Gemini 2.5 Flash / Groq fallback), and a deterministic **Critic self-correction gate** that rejects ungrounded findings.

---

## Architecture

```text
GitHub URL / Local Repo
         │
         ▼
┌─────────────────────┐
│  1. profiler_router │  Detects ML / RAG / AGENT / MLOPS stack signals
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  2. static_auditor  │  Deterministic Python AST (leakage, missing baseline,
└─────────┬───────────┘  unbounded loops, eval/pickle) + .env/Docker/secret scan
          │
          ▼
┌─────────────────────┐
│  3. llm_reviewer    │◄──┐ Gemini 2.5 Flash / Groq Llama 3.3 70B JSON review
└─────────┬───────────┘   │
          │               │ (Retry with exact hallucination feedback, max 2x)
          ▼               │
┌─────────────────────┐   │
│  4. critic_verifier │───┘ Deterministic grounding check: file exists + line
└─────────┬───────────┘     bounds + evidence token match
          │
          ▼
┌─────────────────────┐
│ 5. test_synthesizer │  Generates runnable pytest + runtime data-boundary checks
└─────────────────────┘
```

---

## Measured Results (Local Run)

* **Unit & Integration Tests (`pytest`):** **8 / 8 passed** in **2.39s** (AST/config scanners, Critic rejection of hallucinated findings, `scaler.fit` negative test, end-to-end LangGraph run, FastAPI endpoints).
* **12-Case Seeded Benchmark ([eval/run_benchmark.py](eval/run_benchmark.py)):**
  * **True Positives:** 11 | **False Positives:** 0 | **False Negatives:** 0
  * **Precision:** 1.00 | **Recall:** 1.00 | **F1:** 1.00
  * **Critic Adversarial Gate:** **1.00** Hallucination Catch Rate (4/4 rejected) | **1.00** Valid Retention Rate (2/2 kept)
  * **Median Latency:** 9.79 ms | **Max Latency:** 23.39 ms
* **5 Famous Open-Source AI Repos ([eval/eval_public_repos.py](eval/eval_public_repos.py), static-deterministic mode, 35 sampled files each):**
  * `confident-ai/deepeval` → **100 / A** (0 findings, 1,115 ms)
  * `langchain-ai/langgraph` → **98 / A** (2 findings, 1,026 ms)
  * `mlflow/mlflow` → **98 / A** (1 finding, 1,207 ms)
  * `huggingface/smolagents` → **92 / A** (11 findings, 1,387 ms)
  * `stanfordnlp/dspy` → **82 / B** (2 findings, 1,408 ms)

*(Note: Seeded and 5-repo runs above measure the deterministic AST/config/Critic gates; live LLM deep-review latency and token usage are recorded per-step in `AuditReport.trace` when `GEMINI_API_KEY` or `GROQ_API_KEY` is configured.)*

---

## Quick Start (Local)

### 1. Backend (FastAPI + LangGraph + MCP)
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env   # add GEMINI_API_KEY or GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```
Optional MCP server:
```bash
python -m app.mcp_server
```

### 2. Frontend (Next.js)
```bash
cd frontend
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev
```

---

## Deployment (Free Tier)

1. **Backend → Hugging Face Spaces (Docker) or Render:**
   * Deploy using `backend/Dockerfile` (exposes port `7860` / `$PORT`).
   * Set `GEMINI_API_KEY` (and optionally `GROQ_API_KEY`, `GITHUB_TOKEN`, `ALLOWED_ORIGINS`).
2. **Frontend → Vercel:**
   * Import the repo on Vercel with Root Directory set to `frontend`.
   * Set environment variable `NEXT_PUBLIC_API_URL` to your deployed backend URL.
