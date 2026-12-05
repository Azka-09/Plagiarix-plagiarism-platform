export type Role = "admin" | "teacher" | "student";
export type AnalysisType = "document" | "cross_lingual" | "code" | "combined";
export type SubmissionStatus = "uploaded" | "queued" | "running" | "completed" | "failed";
export type AgentStatus = "pending" | "running" | "completed" | "failed" | "skipped";
export type AIVerdict = "indicators_detected" | "no_strong_indicators" | "inconclusive";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  last_login_at?: string | null;
  submissions?: number;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface SubmissionFile {
  id: number;
  kind: "document" | "code";
  filename: string;
  size_bytes: number;
  language: string | null;
  word_count?: number;
  line_count?: number;
}

export interface Submission {
  id: number;
  title: string;
  owner_id: number;
  owner: string;
  analysis_type: AnalysisType;
  language_hint: string | null;
  status: SubmissionStatus;
  error_message: string | null;
  overall_score: number | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  processing_seconds: number | null;
  followup_rounds: number;
  run_id: string | null;
  files: SubmissionFile[];
  report_id?: number | null;
}

export interface AgentState {
  agent: "supervisor" | "document" | "code" | "integrity";
  status: AgentStatus;
  current_task: string | null;
  tasks: number;
  duration_ms: number;
}

export interface AgentEvent {
  id: number;
  agent: string;
  task: string;
  status: AgentStatus;
  message: string | null;
  duration_ms: number | null;
  created_at: string;
}

export interface AnalysisStatus {
  submission_id: number;
  status: SubmissionStatus;
  error_message: string | null;
  run_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  agents: AgentState[];
  events: AgentEvent[];
}

export interface LanguageInfo {
  code: string;
  name: string;
  confidence: number;
  reliability: "high" | "medium" | "low" | "user_provided";
  script: string;
  model_support: string;
  notes: string[];
}

export interface PassageMatch {
  id?: number;
  match_type: "exact" | "paraphrase" | "cross_lingual";
  similarity: number;
  source_id: number | null;
  source_label: string;
  query_text: string;
  source_text: string;
  query_language: string;
  source_language: string;
  query_span: [number, number];
  source_span: [number, number];
  reliability: string;
  lexical_overlap: number;
  explanation: string;
}

export interface SourceSummary {
  source_id: number | null;
  label: string;
  language: string;
  document_similarity: number;
  matched_passages: number;
  coverage: number;
  match_types: string[];
}

export interface AISignal {
  name: string;
  value: number;
  threshold: string;
  triggered: boolean;
  description: string;
}

export interface AIResult {
  verdict: AIVerdict;
  signals: AISignal[];
  triggered: number;
  evaluated: number;
  word_count: number;
  reason: string;
  limitations: string[];
}

export interface FunctionMatch {
  query_function: string;
  query_lines: [number, number];
  source_function: string;
  source_lines: [number, number];
  token_similarity: number;
  structural_similarity: number | null;
  renamed: boolean;
}

export interface CodeRegion {
  query_lines: [number, number];
  source_lines: [number, number];
  tokens: number;
}

export interface CodeComparison {
  score: number;
  token_similarity: number;
  token_containment: number;
  structural_similarity: number | null;
  statement_overlap: number | null;
  function_matches: FunctionMatch[];
  regions: CodeRegion[];
  explanation: string;
  notes: string[];
}

export interface CodeSource extends CodeComparison {
  source_id: number | null;
  source_label: string;
  source_language: string;
}

export interface DocumentFileResult {
  kind: "document";
  id: number;
  label: string;
  status: "complete" | "failed";
  error: string | null;
  language: string | null;
  language_details: LanguageInfo;
  semantic_score: number | null;
  cross_lingual_score: number | null;
  max_similarity: number | null;
  ai: AIResult | null;
  cross_lingual: { status: string; pairs: { pair: string; matches: number; max_similarity: number; reliability: string[] }[] } | null;
  analysis: {
    engine: string;
    engine_kind: string;
    threshold: number;
    passage_count: number;
    word_count: number;
    cross_lingual_status: string;
    sources: SourceSummary[];
    limitations: string[];
    matches: PassageMatch[];
  } | null;
  text: string | null;
}

export interface CodeFileResult {
  kind: "code";
  id: number;
  label: string;
  status: "complete" | "failed";
  error: string | null;
  language: string | null;
  code_score: number | null;
  similarity: {
    language: string;
    parser: string;
    code_score: number;
    best_source: string | null;
    flagged_sources: number;
    corpus_size: number;
    threshold: number;
    sources: CodeSource[];
  } | null;
  ast: { available: boolean; node_count: number; functions: { name: string; lines: [number, number] }[] } | null;
  text: string | null;
}

export type FileResult = DocumentFileResult | CodeFileResult;

export interface AnalysisResults {
  submission: Submission;
  report: {
    overall_score: number | null;
    files: FileResult[];
    summary: string;
    summary_source: "llm" | "template" | null;
    limitations: string[];
    validation: { issues?: { stage: string; file_id: string; issue: string }[] };
    engine: string | null;
    plan: string | null;
    errors: string[];
    followup_rounds: number;
  };
  agents: AgentState[];
  report_id: number | null;
}

export interface DashboardData {
  scope?: "personal" | "institution";
  totals: {
    submissions: number;
    documents: number;
    code_files: number;
    completed: number;
    failed: number;
    avg_processing_seconds: number | null;
  };
  recent_submissions: Pick<Submission, "id" | "title" | "status" | "analysis_type" | "overall_score" | "created_at">[];
  timeline: { date: string; submissions: number }[];
  score_distribution: { range: string; count: number }[];
  analysis_types: { type: string; count: number }[];
  agent_activity: { agent: string; completed: number; failed: number; avg_ms: number }[];
  recent_activity: { id: number; agent: string; task: string; status: string; submission_id: number; title: string; created_at: string }[];
}

export interface EngineStatus {
  loaded: boolean;
  engine: string | null;
  kind: "transformer" | "lexical" | null;
  cross_lingual: boolean | null;
  threshold: number | null;
  fallback_reason: string | null;
}

export interface Capabilities {
  languages: { code: string; name: string; script: string; model_support: string }[];
  document_extensions: string[];
  code_extensions: Record<string, string>;
  max_upload_mb: number;
  max_files_per_upload: number;
  engine: EngineStatus;
  configured_model: string;
  llm_enabled: boolean;
}

export interface DocumentComparison {
  engine: string;
  engine_kind: string;
  threshold: number;
  semantic_score: number;
  cross_lingual_score: number | null;
  cross_lingual_status: string;
  document_similarity: number | null;
  limitations: string[];
  left: { id: number; label: string; language: string; text: string };
  right: { id: number; label: string; language: string; text: string };
  matches: PassageMatch[];
}

export interface CodeFileView {
  id: number;
  label: string;
  language: string;
  parser: string;
  source: string;
  functions: { name: string; start_line: number; end_line: number }[];
}

export interface CodeCompareResult extends CodeComparison {
  threshold: number;
  left: CodeFileView;
  right: CodeFileView;
}

export interface CompareCandidate {
  id: number;
  label: string;
  language: string | null;
}

export interface AgentLogRow {
  id: number;
  submission_id: number;
  run_id: string;
  agent: string;
  task: string;
  status: AgentStatus;
  message: string | null;
  duration_ms: number | null;
  created_at: string;
}

export interface Dataset {
  id: number;
  name: string;
  description: string | null;
  source_type: "document" | "code";
  is_active: boolean;
  created_at: string;
  items: { id: number; filename: string; size_bytes: number; language: string | null }[];
}

export interface RuntimeSettings {
  semantic_threshold: number;
  lexical_threshold: number;
  code_threshold: number;
  retrieval_top_k: number;
  max_followup_rounds: number;
}

export interface ReportRow {
  id: number;
  submission_id: number;
  title: string;
  owner: string;
  analysis_type: AnalysisType;
  overall_score: number | null;
  file_size: number;
  created_at: string;
}
