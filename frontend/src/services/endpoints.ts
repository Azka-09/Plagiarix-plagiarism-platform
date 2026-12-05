import type {
  AgentLogRow,
  AnalysisResults,
  AnalysisStatus,
  AnalysisType,
  Capabilities,
  CodeCompareResult,
  CompareCandidate,
  DashboardData,
  Dataset,
  DocumentComparison,
  EngineStatus,
  Page,
  ReportRow,
  RuntimeSettings,
  Submission,
  TokenResponse,
  User,
} from "../types/api";
import { api } from "./api";

const data = <T,>(p: Promise<{ data: T }>) => p.then((r) => r.data);

export const authApi = {
  login: (email: string, password: string) => data<TokenResponse>(api.post("/api/auth/login", { email, password })),
  register: (full_name: string, email: string, password: string) =>
    data<TokenResponse>(api.post("/api/auth/register", { full_name, email, password })),
  me: () => data<User>(api.get("/api/auth/me")),
};

export interface SubmissionQuery {
  page?: number;
  page_size?: number;
  q?: string;
  status?: string;
  analysis_type?: string;
  scope?: "mine" | "all";
}

export const submissionsApi = {
  upload: (
    files: File[],
    options: { title: string; analysis_type: AnalysisType; language_hint?: string },
    onProgress?: (percent: number) => void,
  ) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    form.append("title", options.title);
    form.append("analysis_type", options.analysis_type);
    if (options.language_hint) form.append("language_hint", options.language_hint);
    return data<{ submission: Submission; warnings: string[] }>(
      api.post("/api/submissions/upload", form, {
        onUploadProgress: (e) => e.total && onProgress?.(Math.round((e.loaded / e.total) * 100)),
      }),
    );
  },
  list: (params: SubmissionQuery) => data<Page<Submission>>(api.get("/api/submissions", { params })),
  get: (id: number) => data<Submission>(api.get(`/api/submissions/${id}`)),
  remove: (id: number) => api.delete(`/api/submissions/${id}`),
};

export const analysisApi = {
  start: (submission_id: number) => data<{ run_id: string }>(api.post("/api/analysis/start", { submission_id })),
  retry: (id: number) => data<{ run_id: string }>(api.post(`/api/analysis/${id}/retry`)),
  status: (id: number) => data<AnalysisStatus>(api.get(`/api/analysis/${id}/status`)),
  results: (id: number) => data<AnalysisResults>(api.get(`/api/analysis/${id}/results`)),
};

export const compareApi = {
  candidates: (kind: "document" | "code", q?: string) =>
    data<CompareCandidate[]>(api.get("/api/compare/candidates", { params: { kind, q } })),
  documents: (left_id: number, right_id: number) =>
    data<DocumentComparison>(api.post("/api/compare/documents", { left_id, right_id })),
  code: (left_id: number, right_id: number) => data<CodeCompareResult>(api.post("/api/compare/code", { left_id, right_id })),
};

export const reportsApi = {
  list: (page = 1, page_size = 10) => data<Page<ReportRow>>(api.get("/api/reports", { params: { page, page_size } })),
  download: async (id: number) => {
    const response = await api.get(`/api/reports/${id}/download`, { responseType: "blob" });
    const url = URL.createObjectURL(response.data as Blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `report-${id}.pdf`;
    link.click();
    URL.revokeObjectURL(url);
  },
};

export const systemApi = {
  capabilities: () => data<Capabilities>(api.get("/api/system/capabilities")),
  dashboard: () => data<DashboardData>(api.get("/api/dashboard")),
};

export const adminApi = {
  dashboard: () =>
    data<{ dashboard: DashboardData; statistics: AdminStatistics; engine: EngineStatus }>(api.get("/api/admin/dashboard")),
  users: (params: { page?: number; q?: string; role?: string }) => data<Page<User>>(api.get("/api/admin/users", { params })),
  updateUser: (id: number, body: Partial<Pick<User, "role" | "is_active" | "full_name">>) =>
    data<User>(api.patch(`/api/admin/users/${id}`, body)),
  agents: (params: { page?: number; agent?: string; status?: string; submission_id?: number }) =>
    data<Page<AgentLogRow>>(api.get("/api/admin/agents", { params })),
  audit: (params: { page?: number; action?: string }) => data<Page<AuditRow>>(api.get("/api/admin/audit", { params })),
  datasets: () => data<Dataset[]>(api.get("/api/admin/datasets")),
  createDataset: (name: string, description: string, source_type: "document" | "code", files: File[]) => {
    const form = new FormData();
    form.append("name", name);
    form.append("description", description);
    form.append("source_type", source_type);
    files.forEach((f) => form.append("files", f));
    return data<Dataset>(api.post("/api/admin/datasets", form));
  },
  updateDataset: (id: number, body: Partial<Pick<Dataset, "name" | "description" | "is_active">>) =>
    data<Dataset>(api.patch(`/api/admin/datasets/${id}`, body)),
  deleteDataset: (id: number) => api.delete(`/api/admin/datasets/${id}`),
  settings: () =>
    data<{ runtime: RuntimeSettings; environment: Record<string, string | number | boolean | null>; engine: EngineStatus }>(
      api.get("/api/admin/settings"),
    ),
  saveSettings: (body: RuntimeSettings) => data<{ runtime: RuntimeSettings }>(api.put("/api/admin/settings", body)),
};

export interface AdminStatistics {
  users: { total: number; by_role: Record<string, number> };
  documents_by_language: { language: string; count: number }[];
  code_by_language: { language: string; count: number }[];
  ai_verdicts: { verdict: string; count: number }[];
  average_scores: { semantic: number | null; cross_lingual: number | null; code: number | null };
  reports: number;
  datasets: number;
  reference_documents: number;
  reference_code_files: number;
  audit_events_24h: number;
}

export interface AuditRow {
  id: number;
  user_id: number | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  ip_address: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}
