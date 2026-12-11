"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Code2,
  Download,
  GitBranch,
  Play,
  ShieldAlert,
  Sparkles,
  Terminal,
} from "lucide-react";

type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

interface Finding {
  id: string;
  category: string;
  severity: Severity;
  title: string;
  file_path: string;
  line_start: number;
  line_end: number;
  evidence: string;
  explanation: string;
  suggested_patch?: string | null;
  source: string;
  verified: boolean;
}

interface TraceStep {
  node: string;
  status: string;
  latency_ms: number;
  tokens_in: number;
  tokens_out: number;
  summary: string;
}

interface AuditReport {
  repo_url: string;
  repo_name: string;
  detected_stacks: string[];
  files_scanned: number;
  score: number;
  grade: string;
  findings: Finding[];
  generated_tests: string;
  runtime_unverified_notes: string[];
  critic_iterations: number;
  critic_rejected_count: number;
  total_latency_ms: number;
  total_tokens: number;
  llm_provider_used: string;
  trace: TraceStep[];
}

interface BenchmarkSummary {
  benchmark_cases?: number;
  precision?: number;
  recall?: number;
  f1_score?: number;
  median_latency_ms?: number;
  status?: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const PRESETS = [
  { label: "FintelRAG", url: "https://github.com/Kushagra651/FintelRAG", tag: "RAG" },
  { label: "SentinelML", url: "https://github.com/Kushagra651/SentinelML", tag: "MLOPS" },
  { label: "TogetherFund VC Agents", url: "https://github.com/Kushagra651/TogetherFund-VC-Agents", tag: "AGENT" },
  { label: "CustomerChurn", url: "https://github.com/Kushagra651/CustomerChurn", tag: "ML" },
];

const SEVERITY_STYLE: Record<Severity, string> = {
  CRITICAL: "bg-rose-500/15 text-rose-300 border-rose-500/40",
  HIGH: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  MEDIUM: "bg-sky-500/15 text-sky-300 border-sky-500/40",
  LOW: "bg-slate-700/40 text-slate-300 border-slate-600",
};

export default function HomePage() {
  const [repoUrl, setRepoUrl] = useState("https://github.com/Kushagra651/FintelRAG");
  const [enableLlm, setEnableLlm] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<AuditReport | null>(null);
  const [benchmark, setBenchmark] = useState<BenchmarkSummary | null>(null);
  const [activeTab, setActiveTab] = useState<"findings" | "tests" | "trace">("findings");
  const [approvedIds, setApprovedIds] = useState<Record<string, boolean>>({});

  useEffect(() => {
    fetch(`${API_BASE}/api/benchmark`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setBenchmark(d))
      .catch(() => null);
  }, []);

  async function runAudit(targetUrl?: string) {
    const url = targetUrl ?? repoUrl;
    setLoading(true);
    setError(null);
    setApprovedIds({});
    try {
      const resp = await fetch(`${API_BASE}/api/audit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repo_url: url, max_files: 35, enable_llm_review: enableLlm }),
      });
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({}));
        throw new Error(body.detail || `Request failed (${resp.status})`);
      }
      const data: AuditReport = await resp.json();
      setReport(data);
      setActiveTab("findings");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to run audit");
    } finally {
      setLoading(false);
    }
  }

  async function runOfflineDemo() {
    setLoading(true);
    setError(null);
    setApprovedIds({});
    try {
      const resp = await fetch(`${API_BASE}/api/audit/sample-buggy`, { method: "POST" });
      if (!resp.ok) throw new Error(`Demo request failed (${resp.status})`);
      const data: AuditReport = await resp.json();
      setReport(data);
      setActiveTab("findings");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to run offline demo");
    } finally {
      setLoading(false);
    }
  }

  function downloadTests() {
    if (!report) return;
    const blob = new Blob([report.generated_tests], { type: "text/x-python" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "test_evalgate_generated.py";
    a.click();
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      {/* Header */}
      <header className="mb-8 flex flex-col gap-4 border-b border-slate-800 pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2 text-emerald-400 text-sm font-medium">
            <ShieldAlert className="h-4 w-4" />
            <span>LangGraph Multi-Agent Code &amp; Eval Auditor</span>
          </div>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-white">EvalGate</h1>
          <p className="mt-1 text-sm text-slate-400">
            Router → AST/Config Scanner → LLM Reviewer ↔ Deterministic Critic Gate → Test Synthesizer
          </p>
        </div>

        {benchmark && benchmark.f1_score !== undefined && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-3 text-xs">
            <div className="font-semibold text-slate-300">
              Benchmark ({benchmark.benchmark_cases} Seeded Repos)
            </div>
            <div className="mt-1 flex gap-4 text-slate-400">
              <span>
                Precision: <strong className="text-emerald-400">{(benchmark.precision! * 100).toFixed(1)}%</strong>
              </span>
              <span>
                Recall: <strong className="text-emerald-400">{(benchmark.recall! * 100).toFixed(1)}%</strong>
              </span>
              <span>
                F1: <strong className="text-white">{(benchmark.f1_score! * 100).toFixed(1)}%</strong>
              </span>
              <span>
                p50: <strong className="text-sky-400">{benchmark.median_latency_ms} ms</strong>
              </span>
            </div>
          </div>
        )}
      </header>

      {/* Input Panel */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <GitBranch className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={repoUrl}
              onChange={(e) => setRepoUrl(e.target.value)}
              placeholder="https://github.com/owner/repo"
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2.5 pl-9 pr-4 text-sm text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
            />
          </div>
          <button
            onClick={() => runAudit()}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {loading ? "Auditing..." : "Run Multi-Agent Audit"}
          </button>
          <button
            onClick={runOfflineDemo}
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-4 py-2.5 text-sm font-medium text-slate-200 transition hover:bg-slate-700 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4 text-amber-400" />
            Seeded Buggy Demo
          </button>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-slate-500">Presets:</span>
            {PRESETS.map((p) => (
              <button
                key={p.label}
                onClick={() => {
                  setRepoUrl(p.url);
                  runAudit(p.url);
                }}
                disabled={loading}
                className="rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1 text-xs text-slate-300 hover:border-slate-600 hover:text-white"
              >
                {p.label} <span className="text-emerald-400">[{p.tag}]</span>
              </button>
            ))}
          </div>

          <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={enableLlm}
              onChange={(e) => setEnableLlm(e.target.checked)}
              className="rounded border-slate-700 bg-slate-950 text-emerald-500"
            />
            Enable Gemini/Groq Deep Review + Critic Loop
          </label>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}
      </section>

      {/* Results */}
      {report && (
        <section className="mt-8 space-y-6">
          {/* Summary Cards */}
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Health Score</div>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="text-3xl font-bold text-white">{report.score}</span>
                <span className="text-sm text-slate-400">/ 100</span>
                <span className="ml-auto rounded-lg bg-emerald-500/15 px-2.5 py-0.5 text-lg font-bold text-emerald-400">
                  {report.grade}
                </span>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Detected Stacks</div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {report.detected_stacks.map((s) => (
                  <span
                    key={s}
                    className="rounded-md border border-slate-700 bg-slate-950 px-2 py-0.5 text-xs font-medium text-sky-300"
                  >
                    {s}
                  </span>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Findings &amp; Critic Gate</div>
              <div className="mt-1 text-2xl font-bold text-white">{report.findings.length}</div>
              <div className="text-xs text-slate-400">
                Critic rejected: <span className="text-amber-400">{report.critic_rejected_count}</span> (
                {report.critic_iterations} loops)
              </div>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Telemetry</div>
              <div className="mt-1 text-2xl font-bold text-white">{report.total_latency_ms} ms</div>
              <div className="truncate text-xs text-slate-400">
                {report.files_scanned} files · {report.total_tokens} tok · {report.llm_provider_used}
              </div>
            </div>
          </div>

          {/* Runtime Boundary Notice */}
          {report.runtime_unverified_notes.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 text-xs text-amber-200/90">
              <div className="flex items-center gap-2 font-semibold text-amber-300">
                <AlertTriangle className="h-4 w-4" />
                Static vs. Runtime Scope Boundary
              </div>
              <ul className="mt-1.5 list-disc space-y-1 pl-5">
                {report.runtime_unverified_notes.map((n, i) => (
                  <li key={i}>{n}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Tabs */}
          <div className="flex gap-2 border-b border-slate-800 pb-2">
            {(
              [
                ["findings", `Findings (${report.findings.length})`, Code2],
                ["trace", `Agent Trace (${report.trace.length})`, Activity],
                ["tests", "Generated Pytest Suite", Terminal],
              ] as const
            ).map(([key, label, Icon]) => (
              <button
                key={key}
                onClick={() => setActiveTab(key)}
                className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition ${
                  activeTab === key
                    ? "bg-slate-800 text-white"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {label}
              </button>
            ))}
          </div>

          {/* Tab Content */}
          {activeTab === "findings" && (
            <div className="space-y-4">
              {report.findings.length === 0 ? (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-6 text-center text-sm text-emerald-300">
                  No issues flagged! All static and verified checks passed.
                </div>
              ) : (
                report.findings.map((f) => (
                  <div key={f.id} className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={`rounded-md border px-2 py-0.5 text-xs font-semibold ${SEVERITY_STYLE[f.severity]}`}>
                        {f.severity}
                      </span>
                      <span className="rounded-md bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                        {f.category}
                      </span>
                      <span className="text-xs text-slate-500">
                        {f.file_path}:{f.line_start}
                        {f.line_end !== f.line_start ? `-${f.line_end}` : ""}
                      </span>
                      <span className="ml-auto text-xs text-emerald-400">
                        {f.source} · {f.verified ? "verified" : "unverified"}
                      </span>
                    </div>

                    <h3 className="mt-2 text-base font-semibold text-white">{f.title}</h3>
                    <p className="mt-1 text-sm text-slate-300">{f.explanation}</p>

                    <pre className="mt-3 overflow-x-auto rounded-xl border border-slate-800 bg-slate-950 p-3 text-xs text-slate-300">
                      {f.evidence}
                    </pre>

                    {f.suggested_patch && (
                      <div className="mt-3">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-medium text-emerald-400">Suggested Patch (HITL)</span>
                          <button
                            onClick={() =>
                              setApprovedIds((prev) => ({ ...prev, [f.id]: !prev[f.id] }))
                            }
                            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium ${
                              approvedIds[f.id]
                                ? "bg-emerald-500/20 text-emerald-300"
                                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                            }`}
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            {approvedIds[f.id] ? "Approved" : "Approve Patch"}
                          </button>
                        </div>
                        <pre className="mt-1.5 overflow-x-auto rounded-xl border border-emerald-500/20 bg-slate-950 p-3 text-xs text-emerald-200">
                          {f.suggested_patch}
                        </pre>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === "trace" && (
            <div className="space-y-3">
              {report.trace.map((step, idx) => (
                <div
                  key={`${step.node}-${idx}`}
                  className="flex flex-col gap-1 rounded-xl border border-slate-800 bg-slate-900/60 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono text-slate-500">#{idx + 1}</span>
                      <span className="font-mono text-sm font-semibold text-white">{step.node}</span>
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-emerald-300">
                        {step.status}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-400">{step.summary}</p>
                  </div>
                  <div className="text-right font-mono text-xs text-slate-400">
                    <div>{step.latency_ms} ms</div>
                    {(step.tokens_in > 0 || step.tokens_out > 0) && (
                      <div>
                        {step.tokens_in} in / {step.tokens_out} out
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {activeTab === "tests" && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-sm font-medium text-slate-200">
                  Auto-generated Pytest &amp; Runtime Data Gate
                </span>
                <button
                  onClick={downloadTests}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download test_evalgate_generated.py
                </button>
              </div>
              <pre className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-950 p-4 text-xs text-slate-200">
                {report.generated_tests}
              </pre>
            </div>
          )}
        </section>
      )}
    </main>
  );
}
