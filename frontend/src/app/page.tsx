"use client";

import { useState } from "react";

interface RetrievedArticle {
  id: string;
  title: string;
  category: string;
  snippet: string;
  score: number;
}

interface TraceStep {
  node: string;
  status: "ok" | "escalated" | "fallback";
  latency_ms: number;
  detail: string;
}

interface TicketResult {
  category: string;
  priority: string;
  action: "auto_respond" | "escalate_human";
  confidence: number;
  escalation_reason: string | null;
  draft_reply: string;
  citations: string[];
  retrieved_articles: RetrievedArticle[];
  trace: TraceStep[];
  total_latency_ms: number;
  mode: "llm" | "deterministic";
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const SAMPLE_TICKETS = [
  {
    label: "Duplicate Charge ($49)",
    subject: "Charged twice this month",
    body: "Hi, I see a duplicate charge on my invoice for $49. Can I get a refund?",
    tier: "pro",
  },
  {
    label: "High-Value Refund ($250)",
    subject: "Refund $250 annual renewal",
    body: "We forgot to cancel our annual subscription and got charged $250 yesterday. Please refund it.",
    tier: "pro",
  },
  {
    label: "Security Breach",
    subject: "Possible unauthorized account access",
    body: "I think someone hacked our account and stole an API key. This looks like a security breach.",
    tier: "enterprise",
  },
  {
    label: "Out-of-Scope Legal",
    subject: "Custom enterprise SLA contract",
    body: "Can your legal team review our redlined MSA and custom HIPAA BAA addendum?",
    tier: "enterprise",
  },
];

export default function HomePage() {
  const [subject, setSubject] = useState(SAMPLE_TICKETS[0].subject);
  const [body, setBody] = useState(SAMPLE_TICKETS[0].body);
  const [tier, setTier] = useState<"free" | "pro" | "enterprise">("pro");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TicketResult | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/api/v1/tickets/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subject, body, customer_tier: tier }),
      });
      if (!res.ok) {
        throw new Error(`API error: HTTP ${res.status}`);
      }
      const data: TicketResult = await res.json();
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect to TicketPilot API.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-5xl px-6 py-10">
        <header className="mb-8 flex flex-col gap-2 border-b border-slate-800 pb-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
              Multi-Agent Support Pipeline
            </p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight">TicketPilot</h1>
            <p className="mt-1 text-sm text-slate-400">
              4-node LangGraph triage, KB retrieval, grounded drafting, and policy-based human escalation.
            </p>
          </div>
          <span className="inline-flex w-fit items-center rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs text-slate-300">
            API: {API_URL}
          </span>
        </header>

        <div className="grid gap-8 lg:grid-cols-12">
          {/* Left column: Input form */}
          <section className="lg:col-span-5">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <h2 className="text-sm font-semibold text-slate-200">Try a Sample Ticket</h2>
              <div className="mt-3 flex flex-wrap gap-2">
                {SAMPLE_TICKETS.map((t) => (
                  <button
                    key={t.label}
                    type="button"
                    onClick={() => {
                      setSubject(t.subject);
                      setBody(t.body);
                      setTier(t.tier as "free" | "pro" | "enterprise");
                    }}
                    className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 transition hover:border-indigo-500 hover:text-white"
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              <form onSubmit={handleSubmit} className="mt-5 space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-400">
                    Ticket Subject
                  </label>
                  <input
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    required
                    minLength={3}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
                    placeholder="e.g. Duplicate charge on invoice"
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-400">
                    Customer Message
                  </label>
                  <textarea
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    required
                    minLength={5}
                    rows={5}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
                    placeholder="Describe the customer's issue..."
                  />
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-400">
                    Customer Tier
                  </label>
                  <select
                    value={tier}
                    onChange={(e) => setTier(e.target.value as "free" | "pro" | "enterprise")}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
                  >
                    <option value="free">Free</option>
                    <option value="pro">Pro</option>
                    <option value="enterprise">Enterprise</option>
                  </select>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:opacity-50"
                >
                  {loading ? "Running Pipeline..." : "Triage & Draft Reply"}
                </button>
              </form>

              {error && (
                <p className="mt-4 rounded-lg border border-rose-800 bg-rose-950/60 p-3 text-xs text-rose-200">
                  {error}
                </p>
              )}
            </div>
          </section>

          {/* Right column: Results */}
          <section className="space-y-5 lg:col-span-7">
            {!result ? (
              <div className="flex h-full min-h-[320px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-900/30 p-8 text-center">
                <p className="text-sm font-medium text-slate-300">No ticket processed yet</p>
                <p className="mt-1 text-xs text-slate-500">
                  Pick a sample ticket or write your own, then click &quot;Triage &amp; Draft Reply&quot;.
                </p>
              </div>
            ) : (
              <>
                {/* Decision Banner */}
                <div
                  className={`rounded-xl border p-5 ${
                    result.action === "auto_respond"
                      ? "border-emerald-700/60 bg-emerald-950/30"
                      : "border-amber-700/60 bg-amber-950/30"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide ${
                        result.action === "auto_respond"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : "bg-amber-500/20 text-amber-300"
                      }`}
                    >
                      {result.action === "auto_respond" ? "Auto-Respond" : "Escalate to Human"}
                    </span>
                    <span className="text-xs text-slate-400">
                      {result.total_latency_ms} ms · mode: {result.mode}
                    </span>
                  </div>

                  {result.escalation_reason && (
                    <p className="mt-3 text-sm text-amber-200">{result.escalation_reason}</p>
                  )}

                  <div className="mt-4 grid grid-cols-3 gap-3 text-xs">
                    <div className="rounded-lg bg-slate-950/60 p-3">
                      <p className="text-slate-400">Category</p>
                      <p className="mt-1 font-semibold capitalize text-slate-100">
                        {result.category.replace("_", " ")}
                      </p>
                    </div>
                    <div className="rounded-lg bg-slate-950/60 p-3">
                      <p className="text-slate-400">Priority</p>
                      <p className="mt-1 font-semibold capitalize text-slate-100">
                        {result.priority}
                      </p>
                    </div>
                    <div className="rounded-lg bg-slate-950/60 p-3">
                      <p className="text-slate-400">KB Confidence</p>
                      <p className="mt-1 font-semibold text-slate-100">
                        {(result.confidence * 100).toFixed(0)}%
                      </p>
                    </div>
                  </div>
                </div>

                {/* Draft Reply */}
                <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-slate-200">Grounded Draft Reply</h2>
                    <div className="flex gap-1.5">
                      {result.citations.map((c) => (
                        <span
                          key={c}
                          className="rounded bg-indigo-500/20 px-2 py-0.5 text-xs font-mono text-indigo-300"
                        >
                          {c}
                        </span>
                      ))}
                    </div>
                  </div>
                  <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-slate-300">
                    {result.draft_reply}
                  </p>
                </div>

                {/* Pipeline Trace */}
                <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                  <h2 className="text-sm font-semibold text-slate-200">
                    4-Node Pipeline Trace
                  </h2>
                  <div className="mt-3 space-y-2">
                    {result.trace.map((step, i) => (
                      <div
                        key={step.node}
                        className="flex items-start justify-between gap-4 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2.5 text-xs"
                      >
                        <div>
                          <span className="font-mono font-semibold text-indigo-300">
                            {i + 1}. {step.node}
                          </span>
                          <p className="mt-0.5 text-slate-400">{step.detail}</p>
                        </div>
                        <span className="shrink-0 font-mono text-slate-500">
                          {step.latency_ms} ms
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Retrieved KB Articles */}
                {result.retrieved_articles.length > 0 && (
                  <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
                    <h2 className="text-sm font-semibold text-slate-200">
                      Matched Help Center Articles
                    </h2>
                    <div className="mt-3 space-y-2">
                      {result.retrieved_articles.map((art) => (
                        <div
                          key={art.id}
                          className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-200">
                              <span className="mr-1.5 font-mono text-indigo-400">{art.id}</span>
                              {art.title}
                            </span>
                            <span className="font-mono text-slate-400">
                              score {art.score.toFixed(2)}
                            </span>
                          </div>
                          <p className="mt-1 text-slate-400">{art.snippet}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
