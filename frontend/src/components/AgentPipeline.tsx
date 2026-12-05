import { Bot, CheckCircle2, Circle, Code2, FileSearch, Loader2, MinusCircle, ShieldCheck, XCircle, type LucideIcon } from "lucide-react";
import type { AgentState } from "../types/api";
import { AGENT_LABELS } from "../utils/format";
import { StatusBadge } from "./ui";
import { cx } from "../utils/cx";

const ICONS: Record<string, LucideIcon> = { supervisor: Bot, document: FileSearch, code: Code2, integrity: ShieldCheck };
const RESPONSIBILITY: Record<string, string> = {
  supervisor: "Plans the workflow and routes work between agents",
  document: "Language detection, embeddings and semantic matching",
  code: "AST parsing, normalisation and structural comparison",
  integrity: "AI-writing indicators, evidence validation and report",
};

function StatusIcon({ status }: { status: AgentState["status"] }) {
  if (status === "completed") return <CheckCircle2 size={18} className="text-brand-700" aria-hidden />;
  if (status === "running") return <Loader2 size={18} className="animate-spin text-sky-600" aria-hidden />;
  if (status === "failed") return <XCircle size={18} className="text-rose-600" aria-hidden />;
  if (status === "skipped") return <MinusCircle size={18} className="text-slate-400" aria-hidden />;
  return <Circle size={18} className="text-slate-300" aria-hidden />;
}

export function AgentPipeline({ agents }: { agents: AgentState[] }) {
  return (
    <ol className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {agents.map((agent) => {
        const Icon = ICONS[agent.agent] ?? Bot;
        return (
          <li
            key={agent.agent}
            data-testid={`agent-${agent.agent}`}
            className={cx(
              "relative rounded-2xl border bg-white p-5 shadow-card transition-colors",
              agent.status === "running" ? "border-sky-300 ring-2 ring-sky-100" : "border-line",
              agent.status === "failed" && "border-rose-200",
            )}
          >
            <div className="flex items-start justify-between gap-2">
              <span className={cx("rounded-xl p-2.5", agent.status === "completed" ? "bg-brand-50 text-brand-700" : "bg-ivory-100 text-navy-900")}>
                <Icon size={20} aria-hidden />
              </span>
              <StatusIcon status={agent.status} />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-navy-900">{AGENT_LABELS[agent.agent]}</h3>
            <p className="mt-1 text-xs text-muted">{RESPONSIBILITY[agent.agent]}</p>
            <div className="mt-4 flex items-center justify-between">
              <StatusBadge status={agent.status} />
              <span className="text-xs tabular-nums text-muted">
                {agent.tasks > 0 && `${agent.tasks} tool calls`}
                {agent.duration_ms > 0 && ` · ${(agent.duration_ms / 1000).toFixed(1)}s`}
              </span>
            </div>
            {agent.current_task && (
              <p className="mt-3 line-clamp-2 rounded-lg bg-ivory-50 px-3 py-2 text-xs text-ink" title={agent.current_task}>
                {agent.current_task}
              </p>
            )}
          </li>
        );
      })}
    </ol>
  );
}
