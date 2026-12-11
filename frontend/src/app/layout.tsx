import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "EvalGate — Multi-Agent ML & RAG Repo Auditor",
  description:
    "Stateful LangGraph multi-agent system that audits GitHub ML, RAG, Agent, and MLOps repositories with deterministic AST checks and Critic verification.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-slate-950 text-slate-100 antialiased">
        {children}
      </body>
    </html>
  );
}
