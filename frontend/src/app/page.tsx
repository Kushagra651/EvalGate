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
    label: "Duplicate Charge",
    meta: "$49 · Billing",
    subject: "Charged twice this month",
    body: "Hi, I see a duplicate charge on my invoice for $49. Can I get a refund?",
    tier: "pro",
  },
  {
    label: "High-Value Refund",
    meta: "$250 · Escalate",
    subject: "Refund $250 annual renewal",
    body: "We forgot to cancel our annual subscription and got charged $250 yesterday. Please refund it.",
    tier: "pro",
  },
  {
    label: "Security Breach",
    meta: "Urgent · Escalate",
    subject: "Possible unauthorized account access",
    body: "I think someone hacked our account and stole an API key. This looks like a security breach.",
    tier: "enterprise",
  },
  {
    label: "Legal MSA",
    meta: "Out-of-scope",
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
      setError(err instanceof Error ? err.message : "Failed to connect to QueueZero API.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#09090b] text-zinc-100 antialiased selection:bg-zinc-200 selection:text-zinc-950">
      <style>{`
        @keyframes fadeSlideUp {
          from { opacity: 0; transform: translateY(10px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .animate-reveal {
          animation: fadeSlideUp 0.35s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }
      `}</style>

      {/* Subtle radial top vignette */}
      <div
        className="pointer-events-none fixed inset-x-0 top-0 h-72 opacity-40"
        style={{
          background:
            "radial-gradient(60% 60% at 50% 0%, rgba(161,161,170,0.14) 0%, rgba(9,9,11,0) 100%)",
        }}
      />

      <div className="relative mx-auto max-w-5xl px-6 py-12">
        {/* Header */}
        <header className="mb-10 flex flex-col gap-4 border-b border-zinc-800/80 pb-7 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.2em] text-zinc-500">
              <span className="h-1.5 w-1.5 rounded-full bg-zinc-300 animate-pulse" />
              Automated Support Triage
            </div>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight text-zinc-50">
              QueueZero
            </h1>
            <p className="mt-1.5 max-w-xl text-sm text-zinc-400">
              4-node LangGraph pipeline for ticket classification, grounded KB drafting, and policy-based human escalation.
            </p>
          </div>

          <div className="inline-flex w-fit items-center gap-2 rounded-full border border-zinc-800 bg-zinc-900/70 px-3 py-1.5 font-mono text-[11px] text-zinc-400 backdrop-blur">
            <span className="h-1.5 w-1.5 rounded-full bg-zinc-400" />
            {API_URL.replace(/^https?:\/\//, "")}
          </div>
        </header>

        <div className="grid gap-8 lg:grid-cols-12">
          {/* Left column: Input */}
          <section className="lg:col-span-5">
            <div className="rounded-2xl border border-zinc-800/90 bg-zinc-950/80 p-5 shadow-2xl shadow-black/40 backdrop-blur">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                  Sample Tickets
                </h2>
                <span className="text-[11px] text-zinc-600">Click to fill</span>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2">
                {SAMPLE_TICKETS.map((t) => {
                  const active = subject === t.subject;
                  return (
                    <button
                      key={t.label}
                      type="button"
                      onClick={() => {
                        setSubject(t.subject);
                        setBody(t.body);
                        setTier(t.tier as "free" | "pro" | "enterprise");
                      }}
                      className={`group rounded-xl border px-3 py-2 text-left transition-all duration-200 hover:-translate-y-0.5 ${
                        active
                          ? "border-zinc-500 bg-zinc-800/80 text-zinc-100"
                          : "border-zinc-800/80 bg-zinc-900/40 text-zinc-300 hover:border-zinc-700 hover:bg-zinc-900"
                      }`}
                    >
                      <div className="text-xs font-medium">{t.label}</div>
                      <div className="mt-0.5 text-[10px] text-zinc-500 group-hover:text-zinc-400">
                        {t.meta}
                      </div>
                    </button>
                  );
                })}
              </div>

              <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-400">
                    Subject
                  </label>
                  <input
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    required
                    minLength={3}
                    className="w-full rounded-xl border border-zinc-800 bg-zinc-900/60 px-3.5 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 outline-none transition focus:border-zinc-500 focus:bg-zinc-900"
                    placeholder="e.g. Duplicate charge on invoice"
                  />
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-400">
                    Message
                  </label>
                  <textarea
                    value={body}
                    onChange={(e) => setBody(e.target.value)}
                    required
                    minLength={5}
                    rows={5}
                    className="w-full resize-none rounded-xl border border-zinc-800 bg-zinc-900/60 px-3.5 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 outline-none transition focus:border-zinc-500 focus:bg-zinc-900"
                    placeholder="Describe the customer's issue..."
                  />
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-medium text-zinc-400">
                    Customer Tier
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {(["free", "pro", "enterprise"] as const).map((t) => (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setTier(t)}
                        className={`rounded-lg border py-2 text-xs font-medium capitalize transition ${
                          tier === t
                            ? "border-zinc-300 bg-zinc-100 text-zinc-950"
                            : "border-zinc-800 bg-zinc-900/50 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
                        }`}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-zinc-100 px-4 py-2.5 text-sm font-semibold text-zinc-950 transition-all duration-200 hover:bg-white active:scale-[0.99] disabled:opacity-50"
                >
                  {loading ? (
                    <>
                      <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-zinc-400 border-t-zinc-950" />
                      Processing...
                    </>
                  ) : (
                    "Triage & Draft Reply"
                  )}
                </button>
              </form>

              {error && (
                <p className="mt-4 rounded-xl border border-zinc-700 bg-zinc-900 px-3.5 py-2.5 text-xs text-zinc-300">
                  {error}
                </p>
              )}
            </div>
          </section>

          {/* Right column: Output */}
          <section className="space-y-4 lg:col-span-7">
            {!result ? (
              <div className="flex h-full min-h-[380px] flex-col items-center justify-center rounded-2xl border border-dashed border-zinc-800 bg-zinc-950/40 p-10 text-center">
                <div className="mb-3 h-10 w-10 rounded-full border border-zinc-800 bg-zinc-900/80 flex items-center justify-center text-zinc-500 text-sm">
                  Q0
                </div>
                <p className="text-sm font-medium text-zinc-300">Ready to triage</p>
                <p className="mt-1 max-w-xs text-xs text-zinc-500">
                  Select a sample ticket or type your own to inspect routing decisions, citations, and execution trace.
                </p>
              </div>
            ) : (
              <>
                {/* Decision Banner */}
                <div className="animate-reveal rounded-2xl border border-zinc-800 bg-zinc-900/50 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span
                      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-[11px] font-semibold uppercase tracking-wider ${
                        result.action === "auto_respond"
                          ? "border-zinc-300 bg-zinc-100 text-zinc-950"
                          : "border-zinc-600 bg-zinc-800 text-zinc-100"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          result.action === "auto_respond" ? "bg-zinc-950" : "bg-zinc-300"
                        }`}
                      />
                      {result.action === "auto_respond" ? "Auto-Respond" : "Escalate to Human"}
                    </span>
                    <span className="font-mono text-[11px] text-zinc-500">
                      {result.total_latency_ms} ms · {result.mode}
                    </span>
                  </div>

                  {result.escalation_reason && (
                    <p className="mt-3 rounded-lg border border-zinc-800 bg-zinc-950/70 px-3 py-2 text-xs text-zinc-300">
                      {result.escalation_reason}
                    </p>
                  )}

                  <div className="mt-4 grid grid-cols-3 gap-3 text-xs">
                    <div className="rounded-xl border border-zinc-800/80 bg-zinc-950/80 p-3">
                      <p className="text-[11px] text-zinc-500">Category</p>
                      <p className="mt-1 font-medium capitalize text-zinc-100">
                        {result.category.replace("_", " ")}
                      </p>
                    </div>
                    <div className="rounded-xl border border-zinc-800/80 bg-zinc-950/80 p-3">
                      <p className="text-[11px] text-zinc-500">Priority</p>
                      <p className="mt-1 font-medium capitalize text-zinc-100">
                        {result.priority}
                      </p>
                    </div>
                    <div className="rounded-xl border border-zinc-800/80 bg-zinc-950/80 p-3">
                      <p className="text-[11px] text-zinc-500">KB Confidence</p>
                      <p className="mt-1 font-mono font-medium text-zinc-100">
                        {(result.confidence * 100).toFixed(0)}%
                      </p>
                      <div className="mt-1.5 h-1 w-full overflow-hidden rounded-full bg-zinc-800">
                        <div
                          className="h-full rounded-full bg-zinc-200 transition-all duration-500 ease-out"
                          style={{ width: `${Math.min(100, Math.round(result.confidence * 100))}%` }}
                        />
                      </div>
                    </div>
                  </div>
                </div>

                {/* Draft Reply */}
                <div
                  className="animate-reveal rounded-2xl border border-zinc-800 bg-zinc-950/80 p-5"
                  style={{ animationDelay: "60ms" }}
                >
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                      Grounded Draft Reply
                    </h2>
                    <div className="flex gap-1.5">
                      {result.citations.map((c) => (
                        <span
                          key={c}
                          className="rounded-md border border-zinc-700 bg-zinc-900 px-2 py-0.5 font-mono text-[11px] text-zinc-200"
                        >
                          {c}
                        </span>
                      ))}
                    </div>
                  </div>
                  <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-zinc-300">
                    {result.draft_reply}
                  </p>
                </div>

                {/* Pipeline Trace */}
                <div
                  className="animate-reveal rounded-2xl border border-zinc-800 bg-zinc-950/80 p-5"
                  style={{ animationDelay: "120ms" }}
                >
                  <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                    Pipeline Execution Trace
                  </h2>
                  <div className="mt-3 space-y-2">
                    {result.trace.map((step, i) => (
                      <div
                        key={step.node}
                        className="flex items-start justify-between gap-4 rounded-xl border border-zinc-800/80 bg-zinc-900/40 px-3.5 py-2.5 text-xs transition hover:border-zinc-700"
                      >
                        <div className="flex items-start gap-2.5">
                          <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-zinc-700 bg-zinc-950 font-mono text-[10px] text-zinc-400">
                            {i + 1}
                          </span>
                          <div>
                            <span className="font-mono font-medium text-zinc-200">
                              {step.node}
                            </span>
                            <p className="mt-0.5 text-zinc-400">{step.detail}</p>
                          </div>
                        </div>
                        <span className="shrink-0 font-mono text-[11px] text-zinc-500">
                          {step.latency_ms} ms
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Matched KB Articles */}
                {result.retrieved_articles.length > 0 && (
                  <div
                    className="animate-reveal rounded-2xl border border-zinc-800 bg-zinc-950/80 p-5"
                    style={{ animationDelay: "180ms" }}
                  >
                    <h2 className="text-xs font-medium uppercase tracking-wider text-zinc-400">
                      Matched Knowledge Base
                    </h2>
                    <div className="mt-3 space-y-2">
                      {result.retrieved_articles.map((art) => (
                        <div
                          key={art.id}
                          className="rounded-xl border border-zinc-800/80 bg-zinc-900/40 p-3 text-xs transition hover:border-zinc-700"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-zinc-200">
                              <span className="mr-2 font-mono text-[11px] text-zinc-500">
                                {art.id}
                              </span>
                              {art.title}
                            </span>
                            <span className="font-mono text-[11px] text-zinc-400">
                              {art.score.toFixed(2)}
                            </span>
                          </div>
                          <p className="mt-1 text-zinc-500">{art.snippet}</p>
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
