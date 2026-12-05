import { Download, Eye, History as HistoryIcon, Search, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Alert, Button, Card, EmptyState, Input, PageHeader, Pagination, Select, Spinner, StatusBadge } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { errorMessage } from "../services/api";
import { reportsApi, submissionsApi } from "../services/endpoints";
import { ANALYSIS_LABELS, formatDate, formatScore } from "../utils/format";

const PAGE_SIZE = 10;

export default function HistoryPage() {
  const { user } = useAuth();
  const staff = user?.role !== "student";
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [type, setType] = useState("");
  const [scope, setScope] = useState<"mine" | "all">(staff ? "all" : "mine");
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(query);
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [query]);

  const { data, error, loading, reload } = useAsync(
    () => submissionsApi.list({ page, page_size: PAGE_SIZE, q: search || undefined, status: status || undefined, analysis_type: type || undefined, scope }),
    [page, search, status, type, scope],
  );

  const remove = async (id: number) => {
    if (!window.confirm("Delete this submission, its files, results and report? This cannot be undone.")) return;
    try {
      await submissionsApi.remove(id);
      void reload();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  };

  return (
    <>
      <PageHeader title="Analysis history" description="Every submission with its status, scores and report." />
      <Card padded={false}>
        <div className="flex flex-wrap gap-3 border-b border-line p-4">
          <div className="relative min-w-[220px] flex-1">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
            <Input aria-label="Search submissions" placeholder="Search by title or exact file name" className="pl-9" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <Select aria-label="Status" className="w-auto" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All statuses</option>
            {["uploaded", "queued", "running", "completed", "failed"].map((s) => <option key={s} value={s}>{s}</option>)}
          </Select>
          <Select aria-label="Analysis type" className="w-auto" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }}>
            <option value="">All types</option>
            {Object.entries(ANALYSIS_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </Select>
          {staff && (
            <Select aria-label="Scope" className="w-auto" value={scope} onChange={(e) => { setScope(e.target.value as "mine" | "all"); setPage(1); }}>
              <option value="all">All users</option>
              <option value="mine">Only mine</option>
            </Select>
          )}
        </div>
        {actionError && <div className="p-4"><Alert>{actionError}</Alert></div>}
        {loading && !data ? (
          <Spinner />
        ) : error ? (
          <div className="p-4"><Alert>{error}</Alert></div>
        ) : !data || data.items.length === 0 ? (
          <EmptyState icon={HistoryIcon} title="No submissions found" description="Try changing the filters, or start a new analysis." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-sm">
              <thead className="bg-ivory-50 text-left text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-4 py-3 font-medium">Submission</th>
                  <th className="px-4 py-3 font-medium">Date</th>
                  <th className="px-4 py-3 font-medium">Type</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 text-right font-medium">Similarity</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((s) => (
                  <tr key={s.id} className="hover:bg-ivory-50/60">
                    <td className="px-4 py-3">
                      <p className="font-medium text-navy-900">{s.title}</p>
                      <p className="truncate text-xs text-muted" title={s.files.map((f) => f.filename).join(", ")}>
                        {s.files.map((f) => f.filename).join(", ")}
                        {staff && ` · ${s.owner}`}
                      </p>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-muted">{formatDate(s.created_at)}</td>
                    <td className="px-4 py-3">{ANALYSIS_LABELS[s.analysis_type]}</td>
                    <td className="px-4 py-3"><StatusBadge status={s.status} /></td>
                    <td className="px-4 py-3 text-right font-semibold tabular-nums">{formatScore(s.overall_score)}</td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1">
                        <Link to={["completed", "failed"].includes(s.status) ? `/analysis/${s.id}/results` : `/analysis/${s.id}/monitor`}>
                          <Button size="sm" variant="ghost" icon={Eye} aria-label={`View ${s.title}`}>View</Button>
                        </Link>
                        {s.report_id && (
                          <Button size="sm" variant="ghost" icon={Download} aria-label={`Download report for ${s.title}`} onClick={() => reportsApi.download(s.report_id!).catch((e) => setActionError(errorMessage(e)))}>
                            PDF
                          </Button>
                        )}
                        {(s.owner_id === user?.id || user?.role === "admin") && (
                          <Button size="sm" variant="ghost" icon={Trash2} aria-label={`Delete ${s.title}`} onClick={() => remove(s.id)} className="hover:text-rose-600" />
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onChange={setPage} />}
      </Card>
    </>
  );
}
