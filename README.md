# TicketPilot — Multi-Agent Support Ticket Triage & Resolution

> A simple, deployable **LangGraph** support-ticket pipeline that classifies incoming tickets, retrieves matching Help Center articles, drafts grounded replies with KB citations, and escalates low-confidence or sensitive tickets to a human queue.

---

## Architecture

```text
Incoming Support Ticket (Zendesk / Intercom / Web Form)
         │
         ▼
┌─────────────────────┐
│  1. triage_agent    │  Classifies category (billing, bug, account, security,
└─────────┬───────────┘  feature_request, general) & priority (low → urgent)
          │
          ▼
┌─────────────────────┐
│  2. kb_retriever    │  TF-IDF / keyword-overlap search over Help Center KB
└─────────┬───────────┘  (top-3 articles with normalized confidence scores)
          │
          ▼
┌─────────────────────┐
│  3. drafter_agent   │  Writes grounded reply citing [KB-XXX]
└─────────┬───────────┘  (uses Gemini 2.5 Flash if key set, else deterministic)
          │
          ▼
┌─────────────────────┐
│ 4. guardrail_router │  auto_respond  if score ≥ 0.42 & policy checks pass
└─────────────────────┘  escalate_human for security, urgent, $100+ refunds,
                         or low KB confidence
```

---

## How to Integrate Into a Company's Existing System

If an interviewer asks *"how would you plug this into our support system?"*, the integration is intentionally simple:

1. **Webhook / API Drop-In:** Point your helpdesk webhook (Zendesk, Intercom, Freshdesk, or Jira Service Management) at `POST /api/v1/tickets/resolve`.
2. **Swap the KB Source:** Replace the 12 sample articles in `backend/app/kb.py` with your real Help Center export (Markdown / Notion / Confluence / Zendesk Guide API).
3. **Human-in-the-Loop Routing:**
   - When `action == "auto_respond"` → post `draft_reply` or save it as an agent macro.
   - When `action == "escalate_human"` → tag the ticket with `escalation_reason`, set priority, and route to the right team queue (Security, Billing, or L2 Support).
4. **Monitor:** Scrape `GET /api/v1/metrics` to track `escalation_rate` and auto-resolution volume.

---

## Quick Start (Local)

### 1. Backend (FastAPI + LangGraph)
```bash
cd backend
pip install -r requirements.txt
# Works out of the box in deterministic mode; optionally set GEMINI_API_KEY in .env
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

### 3. Tests & Evaluation
```bash
cd backend
pytest -v tests/test_ticketpilot.py

# Run the 20-ticket offline evaluation (saves eval/ticket_eval_results.json)
python ../eval/run_ticket_eval.py
```

---

## Evaluation Approach (Honest & Reproducible)

[eval/tickets_dataset.json](eval/tickets_dataset.json) contains **20 realistic support tickets** spanning billing, refunds, account/SSO, API bugs, security breaches, feature requests, and intentionally out-of-scope/ambiguous tickets (legal MSA redlines, iOS crash, VAT invoice update, lost 2FA phone).

Run `python eval/run_ticket_eval.py` to measure:
- **Category accuracy**
- **Routing action accuracy** (`auto_respond` vs `escalate_human`)
- **KB top-1 recall** (for tickets that have a matching article)
- **Citation validity rate** (every cited `[KB-XXX]` exists in the KB)
- **Median latency (ms)**
- **Exact list of misclassified/misrouted tickets** so failure modes are visible and never hidden.

*(No inflated `1.00 F1` claims — run the script locally and report the exact output from `eval/ticket_eval_results.json`.)*

---

## Deployment (Free Tier)

1. **Backend → Render or Hugging Face Spaces (Docker):** Deploy `backend/` using `backend/Dockerfile` (`ALLOWED_ORIGINS` set to your frontend URL, optional `GEMINI_API_KEY`).
2. **Frontend → Vercel:** Import the repo with Root Directory `frontend` and set `NEXT_PUBLIC_API_URL` to your deployed backend URL.
