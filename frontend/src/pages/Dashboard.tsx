import { Activity, CheckCircle2, Clock, FileCode2, FileText, Layers, PlusCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Alert, Badge, Button, Card, CardHeader, EmptyState, PageHeader, Spinner, StatCard, StatusBadge } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { systemApi } from "../services/endpoints";
import { AGENT_LABELS, ANALYSIS_LABELS, formatDate, formatScore } from "../utils/format";
import { AXIS, GRID, SERIES, STATUS_COLORS, TOOLTIP } from "../utils/chart";

export default function DashboardPage() {
  const { user } = useAuth();
  const { data, error, loading } = useAsync(systemApi.dashboard);

  if (loading) return <Spinner />;
  if (error || !data) return <Alert>{error}</Alert>;

  const { totals } = data;
  const empty = totals.submissions === 0;

  return (
    <>
      <PageHeader
        title={`Welcome back, ${user?.full_name.split(" ")[0]}`}
        description={data.scope === "institution" ? "Institution-wide overview of analyses and agent activity." : "Overview of your submissions and analyses."}
        actions={
          <Link to="/analysis/new">
            <Button icon={PlusCircle}>New analysis</Button>
          </Link>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard label="Total submissions" value={totals.submissions} icon={Layers} />
        <StatCard label="Documents analysed" value={totals.documents} icon={FileText} accent="navy" />
        <StatCard label="Code files analysed" value={totals.code_files} icon={FileCode2} accent="navy" />
        <StatCard label="Completed analyses" value={totals.completed} icon={CheckCircle2} hint={totals.failed ? `${totals.failed} failed` : undefined} />
        <StatCard
          label="Avg. processing time"
          value={totals.avg_processing_seconds === null ? "—" : `${totals.avg_processing_seconds.toFixed(1)}s`}
          icon={Clock}
          accent="gold"
        />
      </div>

      {empty ? (
        <Card className="mt-6">
          <EmptyState
            icon={Layers}
            title="No submissions yet"
            description="Upload documents or source code to run your first multilingual similarity analysis."
            action={
              <Link to="/analysis/new">
                <Button icon={PlusCircle}>Start an analysis</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <>
          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader title="Submissions over the last 14 days" icon={Activity} />
              <div className="h-64">
                <ResponsiveContainer>
                  <BarChart data={data.timeline} margin={{ left: -20 }}>
                    <CartesianGrid {...GRID} />
                    <XAxis dataKey="date" {...AXIS} tickFormatter={(d: string) => d.slice(5)} />
                    <YAxis allowDecimals={false} {...AXIS} />
                    <Tooltip {...TOOLTIP} />
                    <Bar dataKey="submissions" name="Submissions" fill={SERIES.semantic} radius={[4, 4, 0, 0]} maxBarSize={28} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card>
              <CardHeader title="Similarity distribution" subtitle="Highest score per submission" />
              <div className="h-64">
                <ResponsiveContainer>
                  <BarChart data={data.score_distribution} margin={{ left: -20 }}>
                    <CartesianGrid {...GRID} />
                    <XAxis dataKey="range" {...AXIS} />
                    <YAxis allowDecimals={false} {...AXIS} />
                    <Tooltip {...TOOLTIP} />
                    <Bar dataKey="count" name="Submissions" fill={SERIES.code} radius={[4, 4, 0, 0]} maxBarSize={32} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2" padded={false}>
              <div className="p-5 pb-0 sm:p-6 sm:pb-0">
                <CardHeader title="Recent submissions" action={<Link to="/history" className="text-sm font-medium text-brand-700 hover:underline">View all</Link>} />
              </div>
              <ul className="divide-y divide-line">
                {data.recent_submissions.map((s) => (
                  <li key={s.id}>
                    <Link
                      to={["completed", "failed"].includes(s.status) ? `/analysis/${s.id}/results` : `/analysis/${s.id}/monitor`}
                      className="flex flex-wrap items-center gap-3 px-5 py-3.5 hover:bg-ivory-50 sm:px-6"
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium text-navy-900">{s.title}</span>
                        <span className="text-xs text-muted">
                          {ANALYSIS_LABELS[s.analysis_type]} · {formatDate(s.created_at)}
                        </span>
                      </span>
                      <span className="text-sm font-semibold tabular-nums text-navy-900">{formatScore(s.overall_score)}</span>
                      <StatusBadge status={s.status} />
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
            <Card>
              <CardHeader title="Agent activity" subtitle="Completed and failed agent runs" />
              <div className="h-56">
                <ResponsiveContainer>
                  <BarChart
                    data={data.agent_activity.map((a) => ({ ...a, name: AGENT_LABELS[a.agent]?.replace(" Agent", "") ?? a.agent }))}
                    layout="vertical"
                    margin={{ left: 10 }}
                  >
                    <CartesianGrid {...GRID} horizontal={false} vertical />
                    <XAxis type="number" allowDecimals={false} {...AXIS} />
                    <YAxis type="category" dataKey="name" width={110} {...AXIS} />
                    <Tooltip {...TOOLTIP} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="completed" name="Completed" stackId="a" fill={STATUS_COLORS.completed} />
                    <Bar dataKey="failed" name="Failed" stackId="a" fill={STATUS_COLORS.failed} radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <ul className="mt-4 space-y-2">
                {data.recent_activity.slice(0, 4).map((a) => (
                  <li key={a.id} className="flex items-center justify-between gap-2 text-xs">
                    <span className="truncate text-ink">
                      <Badge tone="navy">{a.agent}</Badge> <span className="ml-1">{a.title}</span>
                    </span>
                    <StatusBadge status={a.status} />
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </>
      )}
    </>
  );
}
