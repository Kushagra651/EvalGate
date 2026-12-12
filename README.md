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

## Measured Results & Honest Limitations

* **Unit & Integration Tests (`pytest`):** **9 / 9 passed** in **2.89s** (ML leakage & baseline AST checks, prompt-injection delimiter escaping + Critic citation rejection, `scaler.fit` negative test, end-to-end LangGraph run, FastAPI endpoints).
* **12-Case Seeded Regression Suite ([eval/run_benchmark.py](eval/run_benchmark.py), static-deterministic):**
  * **11 / 11** planted ML/RAG/Agent/MLOps bugs caught, **0 / 2** false positives on clean controls (**11.2 ms** static-only median latency).
  * **Critic Adversarial Sanity Check:** Rejected **4 / 4** fabricated citations and retained **2 / 2** grounded citations.
* **Hand-Labeled Precision on 7 Famous OSS Repos ([eval/oss_labeled_precision.json](eval/oss_labeled_precision.json), 50 sampled files/repo, static-only):**
  * Audited all **37** emitted findings across `smolagents`, `deepeval`, `langgraph`, `dspy`, `mlflow`, `llama_index`, and `crewAI`: **20 True Positives / 17 False Positives → 54.1% real-world precision** on uncurated monorepos.
  * *Why the 17 FPs happened (and what's next):* `except ModuleNotFoundError: pass` (optional imports), `while True: input(...)` (CLI prompts), and deterministic XML parser loops—clear targets for AST context filtering.
* **LLM-Path Latency & Cost:** Live Gemini 2.5 Flash / Groq review latency (~1.5–4s) and token counts are tracked per-node in `AuditReport.trace` when `GEMINI_API_KEY` or `GROQ_API_KEY` is configured.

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
