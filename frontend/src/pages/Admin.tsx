import {
  Activity,
  BarChart3,
  Database,
  FileDown,
  Gauge,
  ListChecks,
  ScrollText,
  Settings2,
  Trash2,
  Users,
} from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { FileDropzone } from "../components/FileDropzone";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Field,
  Input,
  PageHeader,
  Pagination,
  Select,
  Spinner,
  StatCard,
  StatusBadge,
  Tabs,
} from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { errorMessage } from "../services/api";
import { adminApi, reportsApi, submissionsApi, systemApi } from "../services/endpoints";
import type { Role, RuntimeSettings } from "../types/api";
import { AXIS, GRID, SERIES, TOOLTIP } from "../utils/chart";
import { AGENT_LABELS, ANALYSIS_LABELS, formatBytes, formatDate, formatScore, languageName } from "../utils/format";

type Tab = "overview" | "users" | "submissions" | "agents" | "datasets" | "reports" | "settings" | "audit";

export default function AdminPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [tab, setTab] = useState<Tab>("overview");
  const tabs: { id: Tab; label: string; icon: typeof Gauge }[] = [
    { id: "overview", label: "Overview", icon: Gauge },
    ...(isAdmin ? [{ id: "users" as Tab, label: "Users & roles", icon: Users }] : []),
    { id: "submissions", label: "Submissions", icon: ListChecks },
    { id: "agents", label: "Agent logs", icon: Activity },
    { id: "datasets", label: "Datasets", icon: Database },
    { id: "reports", label: "Reports", icon: FileDown },
    { id: "settings", label: "Settings", icon: Settings2 },
    ...(isAdmin ? [{ id: "audit" as Tab, label: "Audit log", icon: ScrollText }] : []),
  ];

  return (
    <>
      <PageHeader title="Administration" description="Monitor the platform, manage users and reference corpora, and tune analysis settings." />
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      <div className="mt-6">
        {tab === "overview" && <Overview />}
        {tab === "users" && isAdmin && <UsersTab currentUserId={user!.id} />}
        {tab === "submissions" && <SubmissionsTab />}
        {tab === "agents" && <AgentLogsTab />}
        {tab === "datasets" && <DatasetsTab canEdit={isAdmin} />}
        {tab === "reports" && <ReportsTab />}
        {tab === "settings" && <SettingsTab canEdit={isAdmin} />}
        {tab === "audit" && isAdmin && <AuditTab />}
      </div>
    </>
  );
}

function Overview() {
  const { data, error, loading } = useAsync(adminApi.dashboard);
  if (loading) return <Spinner />;
  if (error || !data) return <Alert>{error}</Alert>;
  const { dashboard: d, statistics: s, engine } = data;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Users" value={s.users.total} icon={Users} hint={Object.entries(s.users.by_role).map(([r, c]) => `${c} ${r}`).join(" · ")} />
        <StatCard label="Submissions" value={d.totals.submissions} icon={ListChecks} hint={`${d.totals.completed} completed · ${d.totals.failed} failed`} accent="navy" />
        <StatCard label="Reports generated" value={s.reports} icon={FileDown} accent="gold" />
        <StatCard label="Reference corpus" value={s.reference_documents + s.reference_code_files} icon={Database} hint={`${s.datasets} dataset(s)`} />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader title="Embedding engine" icon={Gauge} />
          {engine.loaded ? (
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-2"><dt className="text-muted">Engine</dt><dd className="truncate font-medium">{engine.engine}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Type</dt><dd>{engine.kind === "transformer" ? <Badge tone="green">Transformer</Badge> : <Badge tone="amber">Lexical fallback</Badge>}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Cross-lingual</dt><dd>{engine.cross_lingual ? "Available" : "Unavailable"}</dd></div>
              {engine.fallback_reason && <p className="pt-2 text-xs text-muted">{engine.fallback_reason}</p>}
            </dl>
          ) : (
            <p className="text-sm text-muted">The model loads on first use.</p>
          )}
        </Card>
        <Card>
          <CardHeader title="Documents by language" icon={BarChart3} />
          <div className="h-48">
            <ResponsiveContainer>
              <BarChart data={s.documents_by_language.map((x) => ({ ...x, name: languageName(x.language) }))} margin={{ left: -20 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="name" {...AXIS} />
                <YAxis allowDecimals={false} {...AXIS} />
                <Tooltip {...TOOLTIP} />
                <Bar dataKey="count" name="Documents" fill={SERIES.semantic} radius={[4, 4, 0, 0]} maxBarSize={28} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <CardHeader title="Code by language" icon={BarChart3} />
          <div className="h-48">
            <ResponsiveContainer>
              <BarChart data={s.code_by_language} margin={{ left: -20 }}>
                <CartesianGrid {...GRID} />
                <XAxis dataKey="language" {...AXIS} />
                <YAxis allowDecimals={false} {...AXIS} />
                <Tooltip {...TOOLTIP} />
                <Bar dataKey="count" name="Code files" fill={SERIES.code} radius={[4, 4, 0, 0]} maxBarSize={28} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Average scores" subtitle="Across all file results" />
          <div className="grid grid-cols-3 gap-4 text-center">
            {(["semantic", "cross_lingual", "code"] as const).map((k) => (
              <div key={k} className="rounded-xl bg-ivory-50 p-4">
                <p className="text-xs capitalize text-muted">{k.replace("_", "-")}</p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-navy-900">{formatScore(s.average_scores[k])}</p>
              </div>
            ))}
          </div>
        </Card>
        <Card>
          <CardHeader title="AI-writing verdicts" subtitle="Heuristic indicators, not proof" />
          {s.ai_verdicts.length === 0 ? <p className="text-sm text-muted">None yet.</p> : (
            <ul className="space-y-2 text-sm">
              {s.ai_verdicts.map((v) => (
                <li key={v.verdict} className="flex justify-between"><span className="capitalize">{v.verdict.replaceAll("_", " ")}</span><span className="tabular-nums">{v.count}</span></li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}

function UsersTab({ currentUserId }: { currentUserId: number }) {
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [error, setError] = useState<string | null>(null);
  const { data, loading, reload } = useAsync(() => adminApi.users({ page, q: q || undefined }), [page, q]);

  const update = async (id: number, body: { role?: Role; is_active?: boolean }) => {
    setError(null);
    try {
      await adminApi.updateUser(id, body);
      void reload();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <Card padded={false}>
      <div className="flex gap-3 border-b border-line p-4">
        <Input aria-label="Search users" placeholder="Search name or email" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} className="max-w-sm" />
      </div>
      {error && <div className="p-4"><Alert>{error}</Alert></div>}
      {loading && !data ? <Spinner /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-ivory-50 text-left text-xs uppercase tracking-wide text-muted">
              <tr><th className="px-4 py-3 font-medium">User</th><th className="px-4 py-3 font-medium">Role</th><th className="px-4 py-3 font-medium">Submissions</th><th className="px-4 py-3 font-medium">Last login</th><th className="px-4 py-3 font-medium">Status</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data?.items.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3"><p className="font-medium text-navy-900">{u.full_name}</p><p className="text-xs text-muted">{u.email}</p></td>
                  <td className="px-4 py-3">
                    <Select aria-label={`Role for ${u.email}`} value={u.role} disabled={u.id === currentUserId} onChange={(e) => update(u.id, { role: e.target.value as Role })} className="w-36 py-1.5">
                      <option value="student">Student</option><option value="teacher">Teacher</option><option value="admin">Admin</option>
                    </Select>
                  </td>
                  <td className="px-4 py-3 tabular-nums">{u.submissions ?? 0}</td>
                  <td className="px-4 py-3 text-muted">{formatDate(u.last_login_at)}</td>
                  <td className="px-4 py-3">
                    <Button size="sm" variant={u.is_active ? "secondary" : "primary"} disabled={u.id === currentUserId} onClick={() => update(u.id, { is_active: !u.is_active })}>
                      {u.is_active ? "Deactivate" : "Activate"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} pageSize={data.page_size} total={data.total} onChange={setPage} />}
    </Card>
  );
}

function SubmissionsTab() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("");
  const { data, loading } = useAsync(() => submissionsApi.list({ page, page_size: 15, scope: "all", status: status || undefined }), [page, status]);
  return (
    <Card padded={false}>
      <div className="flex gap-3 border-b border-line p-4">
        <Select aria-label="Status filter" className="w-48" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {["uploaded", "queued", "running", "completed", "failed"].map((s) => <option key={s} value={s}>{s}</option>)}
        </Select>
      </div>
      {loading && !data ? <Spinner /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-ivory-50 text-left text-xs uppercase tracking-wide text-muted">
              <tr><th className="px-4 py-3 font-medium">#</th><th className="px-4 py-3 font-medium">Title</th><th className="px-4 py-3 font-medium">Owner</th><th className="px-4 py-3 font-medium">Type</th><th className="px-4 py-3 font-medium">Status</th><th className="px-4 py-3 text-right font-medium">Score</th><th className="px-4 py-3 text-right font-medium">Time</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data?.items.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-3 text-muted">{s.id}</td>
                  <td className="px-4 py-3"><Link className="font-medium text-navy-900 hover:text-brand-700" to={["completed", "failed"].includes(s.status) ? `/analysis/${s.id}/results` : `/analysis/${s.id}/monitor`}>{s.title}</Link></td>
                  <td className="px-4 py-3">{s.owner}</td>
                  <td className="px-4 py-3">{ANALYSIS_LABELS[s.analysis_type]}</td>
                  <td className="px-4 py-3"><StatusBadge status={s.status} /></td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatScore(s.overall_score)}</td>
                  <td className="px-4 py-3 text-right tabular-nums text-muted">{s.processing_seconds ? `${s.processing_seconds.toFixed(1)}s` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} pageSize={15} total={data.total} onChange={setPage} />}
    </Card>
  );
}

function AgentLogsTab() {
  const [page, setPage] = useState(1);
  const [agent, setAgent] = useState("");
  const [status, setStatus] = useState("");
  const { data, loading } = useAsync(() => adminApi.agents({ page, agent: agent || undefined, status: status || undefined }), [page, agent, status]);
  return (
    <Card padded={false}>
      <div className="flex flex-wrap gap-3 border-b border-line p-4">
        <Select aria-label="Agent filter" className="w-56" value={agent} onChange={(e) => { setAgent(e.target.value); setPage(1); }}>
          <option value="">All agents</option>
          {Object.entries(AGENT_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </Select>
        <Select aria-label="Log status filter" className="w-44" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {["running", "completed", "failed", "skipped"].map((s) => <option key={s} value={s}>{s}</option>)}
        </Select>
      </div>
      {loading && !data ? <Spinner /> : !data?.items.length ? <EmptyState icon={Activity} title="No agent logs yet" /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-sm">
            <thead className="bg-ivory-50 text-left text-xs uppercase tracking-wide text-muted">
              <tr><th className="px-4 py-3 font-medium">Time</th><th className="px-4 py-3 font-medium">Submission</th><th className="px-4 py-3 font-medium">Agent</th><th className="px-4 py-3 font-medium">Task</th><th className="px-4 py-3 font-medium">Status</th><th className="px-4 py-3 text-right font-medium">Duration</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.items.map((l) => (
                <tr key={l.id} title={l.message ?? undefined}>
                  <td className="whitespace-nowrap px-4 py-2.5 text-muted">{formatDate(l.created_at)}</td>
                  <td className="px-4 py-2.5">#{l.submission_id}</td>
                  <td className="px-4 py-2.5">{AGENT_LABELS[l.agent] ?? l.agent}</td>
                  <td className="px-4 py-2.5"><p className="text-ink">{l.task}</p>{l.message && <p className="max-w-md truncate text-xs text-muted">{l.message}</p>}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={l.status} /></td>
                  <td className="px-4 py-2.5 text-right tabular-nums text-muted">{l.duration_ms !== null ? `${l.duration_ms} ms` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} pageSize={data.page_size} total={data.total} onChange={setPage} />}
    </Card>
  );
}

function DatasetsTab({ canEdit }: { canEdit: boolean }) {
  const { data, loading, reload } = useAsync(adminApi.datasets);
  const caps = useAsync(systemApi.capabilities);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [type, setType] = useState<"document" | "code">("document");
  const [files, setFiles] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const create = async () => {
    setError(null);
    if (name.trim().length < 2 || files.length === 0) return setError("Give the dataset a name and add at least one file.");
    setBusy(true);
    try {
      await adminApi.createDataset(name, description, type, files);
      setName(""); setDescription(""); setFiles([]);
      void reload();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const act = async (fn: () => Promise<unknown>) => {
    try { await fn(); void reload(); } catch (err) { setError(errorMessage(err)); }
  };

  const accept = caps.data ? (type === "document" ? caps.data.document_extensions : Object.keys(caps.data.code_extensions)) : [];
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_380px]">
      <Card>
        <CardHeader title="Reference datasets" subtitle="Active datasets are included in every analysis corpus." icon={Database} />
        {loading ? <Spinner /> : !data?.length ? <EmptyState icon={Database} title="No datasets" description="Add reference documents or code samples to compare submissions against." /> : (
          <ul className="space-y-3">
            {data.map((d) => (
              <li key={d.id} className="rounded-xl border border-line p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-medium text-navy-900">{d.name}</p>
                  <Badge tone={d.source_type === "document" ? "green" : "blue"}>{d.source_type}</Badge>
                  <Badge tone={d.is_active ? "green" : "gray"}>{d.is_active ? "Active" : "Inactive"}</Badge>
                  {canEdit && (
                    <span className="ml-auto flex gap-1">
                      <Button size="sm" variant="secondary" onClick={() => act(() => adminApi.updateDataset(d.id, { is_active: !d.is_active }))}>{d.is_active ? "Disable" : "Enable"}</Button>
                      <Button size="sm" variant="ghost" icon={Trash2} aria-label={`Delete ${d.name}`} onClick={() => window.confirm(`Delete dataset "${d.name}"?`) && act(() => adminApi.deleteDataset(d.id))} />
                    </span>
                  )}
                </div>
                {d.description && <p className="mt-1 text-sm text-muted">{d.description}</p>}
                <p className="mt-2 text-xs text-muted">{d.items.length} file(s): {d.items.slice(0, 6).map((i) => i.filename).join(", ")}{d.items.length > 6 ? "…" : ""}</p>
              </li>
            ))}
          </ul>
        )}
      </Card>
      {canEdit && (
        <Card>
          <CardHeader title="Add dataset" />
          <div className="space-y-4">
            <Field label="Name" htmlFor="ds-name"><Input id="ds-name" value={name} onChange={(e) => setName(e.target.value)} /></Field>
            <Field label="Description" htmlFor="ds-desc"><Input id="ds-desc" value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
            <Field label="Type" htmlFor="ds-type">
              <Select id="ds-type" value={type} onChange={(e) => { setType(e.target.value as "document" | "code"); setFiles([]); }}>
                <option value="document">Documents</option><option value="code">Source code</option>
              </Select>
            </Field>
            {caps.data && <FileDropzone files={files} onChange={setFiles} accept={accept} maxFiles={caps.data.max_files_per_upload} maxMb={caps.data.max_upload_mb} onReject={setError} />}
            {error && <Alert>{error}</Alert>}
            <Button className="w-full" onClick={create} loading={busy}>Create dataset</Button>
          </div>
        </Card>
      )}
    </div>
  );
}

function ReportsTab() {
  const [page, setPage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const { data, loading } = useAsync(() => reportsApi.list(page, 15), [page]);
  return (
    <Card padded={false}>
      {error && <div className="p-4"><Alert>{error}</Alert></div>}
      {loading && !data ? <Spinner /> : !data?.items.length ? <EmptyState icon={FileDown} title="No reports yet" /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[700px] text-sm">
            <thead className="bg-ivory-50 text-left text-xs uppercase tracking-wide text-muted">
              <tr><th className="px-4 py-3 font-medium">Submission</th><th className="px-4 py-3 font-medium">Owner</th><th className="px-4 py-3 font-medium">Generated</th><th className="px-4 py-3 text-right font-medium">Score</th><th className="px-4 py-3 text-right font-medium">Size</th><th className="px-4 py-3" /></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.items.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-medium text-navy-900">{r.title}</td>
                  <td className="px-4 py-3">{r.owner}</td>
                  <td className="px-4 py-3 text-muted">{formatDate(r.created_at)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatScore(r.overall_score)}</td>
                  <td className="px-4 py-3 text-right text-muted">{formatBytes(r.file_size)}</td>
                  <td className="px-4 py-3 text-right"><Button size="sm" variant="secondary" icon={FileDown} onClick={() => reportsApi.download(r.id).catch((e) => setError(errorMessage(e)))}>PDF</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} pageSize={15} total={data.total} onChange={setPage} />}
    </Card>
  );
}

function SettingsTab({ canEdit }: { canEdit: boolean }) {
  const { data, loading, error } = useAsync(adminApi.settings);
  if (loading) return <Spinner />;
  if (error || !data) return <Alert>{error}</Alert>;
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <RuntimeForm initial={data.runtime} canEdit={canEdit} />
      <Card>
        <CardHeader title="Environment configuration" subtitle="Set in .env; restart the backend to change." />
        <dl className="divide-y divide-line text-sm">
          {Object.entries(data.environment).map(([k, v]) => (
            <div key={k} className="flex justify-between gap-4 py-2.5">
              <dt className="text-muted">{k.replaceAll("_", " ")}</dt>
              <dd className="truncate font-medium text-navy-900">{v === null ? "—" : String(v)}</dd>
            </div>
          ))}
        </dl>
      </Card>
    </div>
  );
}

const FIELDS: { key: keyof RuntimeSettings; label: string; step: number; min: number; max: number; hint: string }[] = [
  { key: "semantic_threshold", label: "Semantic threshold", step: 0.01, min: 0.3, max: 0.99, hint: "Cosine similarity for transformer passage matches." },
  { key: "lexical_threshold", label: "Lexical threshold", step: 0.01, min: 0.2, max: 0.99, hint: "Used only by the lexical fallback engine." },
  { key: "code_threshold", label: "Code threshold", step: 0.01, min: 0.2, max: 0.99, hint: "Fraction (0–1) above which code is flagged." },
  { key: "retrieval_top_k", label: "Retrieval top-k", step: 1, min: 1, max: 50, hint: "Candidate passages examined per passage." },
  { key: "max_followup_rounds", label: "Max follow-up rounds", step: 1, min: 0, max: 5, hint: "Bound on Integrity Agent re-analysis requests." },
];

function RuntimeForm({ initial, canEdit }: { initial: RuntimeSettings; canEdit: boolean }) {
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<RuntimeSettings>({ defaultValues: initial });
  const submit = async (values: RuntimeSettings) => {
    setSaved(false);
    setError(null);
    try {
      await adminApi.saveSettings(values);
      setSaved(true);
    } catch (err) {
      setError(errorMessage(err));
    }
  };
  return (
    <Card>
      <CardHeader title="Analysis settings" subtitle="Applied to analyses started after saving." icon={Settings2} />
      <form className="space-y-4" onSubmit={handleSubmit(submit)}>
        {FIELDS.map((f) => (
          <Field key={f.key} label={f.label} htmlFor={f.key} hint={f.hint} error={formState.errors[f.key]?.message}>
            <Input
              id={f.key}
              type="number"
              step={f.step}
              disabled={!canEdit}
              {...register(f.key, {
                valueAsNumber: true,
                min: { value: f.min, message: `Minimum ${f.min}` },
                max: { value: f.max, message: `Maximum ${f.max}` },
                required: "Required",
              })}
            />
          </Field>
        ))}
        {error && <Alert>{error}</Alert>}
        {saved && <Alert tone="success">Settings saved.</Alert>}
        {canEdit && <Button type="submit" loading={formState.isSubmitting}>Save settings</Button>}
      </form>
    </Card>
  );
}

function AuditTab() {
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");
  const { data, loading } = useAsync(() => adminApi.audit({ page, action: action || undefined }), [page, action]);
  return (
    <Card padded={false}>
      <div className="border-b border-line p-4">
        <Input aria-label="Filter actions" placeholder="Filter by action, e.g. login" className="max-w-sm" value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }} />
      </div>
      {loading && !data ? <Spinner /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[700px] text-sm">
            <thead className="bg-ivory-50 text-left text-xs uppercase tracking-wide text-muted">
              <tr><th className="px-4 py-3 font-medium">Time</th><th className="px-4 py-3 font-medium">Action</th><th className="px-4 py-3 font-medium">User</th><th className="px-4 py-3 font-medium">Resource</th><th className="px-4 py-3 font-medium">IP</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data?.items.map((a) => (
                <tr key={a.id}>
                  <td className="whitespace-nowrap px-4 py-2.5 text-muted">{formatDate(a.created_at)}</td>
                  <td className="px-4 py-2.5"><Badge tone={a.action.includes("failed") ? "red" : "navy"}>{a.action}</Badge></td>
                  <td className="px-4 py-2.5">{a.user_id ?? "—"}</td>
                  <td className="px-4 py-2.5">{a.resource_type ? `${a.resource_type} #${a.resource_id ?? ""}` : "—"}</td>
                  <td className="px-4 py-2.5 text-muted">{a.ip_address ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination page={page} pageSize={data.page_size} total={data.total} onChange={setPage} />}
    </Card>
  );
}
