import { ArrowRight, RotateCcw, Terminal } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AgentPipeline } from "../components/AgentPipeline";
import { Alert, Button, Card, CardHeader, PageHeader, Spinner, StatusBadge } from "../components/ui";
import { cx } from "../utils/cx";
import { useAnalysisStream } from "../hooks/useAnalysisStream";
import { errorMessage } from "../services/api";
import { analysisApi } from "../services/endpoints";
import { AGENT_LABELS } from "../utils/format";

const DOT: Record<string, string> = {
  completed: "bg-brand-600",
  running: "bg-sky-500",
  failed: "bg-rose-600",
  skipped: "bg-slate-300",
};

export default function MonitorPage() {
  const id = Number(useParams().id);
  const [runKey, setRunKey] = useState(0);
  const [retryError, setRetryError] = useState<string | null>(null);
  const { status, error } = useAnalysisStream(id, runKey);

  const retry = async () => {
    setRetryError(null);
    try {
      await analysisApi.retry(id);
      setRunKey((k) => k + 1);
    } catch (err) {
      setRetryError(errorMessage(err));
    }
  };

  if (!status) return error ? <Alert>{error}</Alert> : <Spinner label="Connecting to the analysis workflow…" />;

  const finished = status.status === "completed" || status.status === "failed";
  return (
    <>
      <PageHeader
        title="Live analysis"
        description="Status is streamed from the backend's agent execution log as each agent and tool runs."
        actions={
          <>
            <StatusBadge status={status.status} />
            {status.status === "completed" && (
              <Link to={`/analysis/${id}/results`}>
                <Button icon={ArrowRight}>View results</Button>
              </Link>
            )}
            {status.status === "failed" && (
              <Button icon={RotateCcw} variant="secondary" onClick={retry}>
                Retry analysis
              </Button>
            )}
          </>
        }
      />

      {status.status === "failed" && (
        <div className="mb-6">
          <Alert title="Analysis failed">{status.error_message ?? "The workflow stopped before completion."}</Alert>
        </div>
      )}
      {retryError && (
        <div className="mb-6">
          <Alert>{retryError}</Alert>
        </div>
      )}

      <AgentPipeline agents={status.agents} />

      <Card className="mt-6">
        <CardHeader
          title="Execution log"
          subtitle={finished ? "Workflow finished." : "Updating live…"}
          icon={Terminal}
        />
        {status.events.length === 0 ? (
          <p className="text-sm text-muted">Waiting for the first agent to start…</p>
        ) : (
          <ol className="relative space-y-3 border-l border-line pl-5">
            {status.events.map((e) => (
              <li key={e.id} className="relative">
                <span className={cx("absolute -left-[25px] top-1.5 h-2.5 w-2.5 rounded-full ring-4 ring-white", DOT[e.status] ?? "bg-slate-300")} />
                <div className="flex flex-wrap items-baseline gap-x-2 text-sm">
                  <span className="font-medium text-navy-900">{AGENT_LABELS[e.agent] ?? e.agent}</span>
                  <span className="text-ink">{e.task}</span>
                  {e.duration_ms !== null && <span className="text-xs tabular-nums text-muted">{e.duration_ms} ms</span>}
                </div>
                {e.message && <p className="mt-0.5 text-xs text-muted">{e.message}</p>}
              </li>
            ))}
          </ol>
        )}
      </Card>
    </>
  );
}
