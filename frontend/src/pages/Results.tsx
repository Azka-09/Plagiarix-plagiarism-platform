import { Bot, Code2, Download, FileText, GitCompareArrows, Globe2, RotateCcw, ShieldCheck, Sparkles } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AgentPipeline } from "../components/AgentPipeline";
import { CodeView } from "../components/CodeView";
import { AIIndicatorPanel, HighlightedText, Limitations, PassagePair, ReliabilityBadge } from "../components/Evidence";
import { Alert, Badge, Button, Card, CardHeader, EmptyState, PageHeader, ScoreRing, Spinner, StatusBadge } from "../components/ui";
import { cx } from "../utils/cx";
import { MATCH_STYLES } from "../utils/matchStyles";
import { useAsync } from "../hooks/useAsync";
import { errorMessage } from "../services/api";
import { analysisApi, reportsApi } from "../services/endpoints";
import type { CodeFileResult, DocumentFileResult } from "../types/api";
import { AXIS, GRID, SERIES, TOOLTIP } from "../utils/chart";
import { ANALYSIS_LABELS, formatDate, formatScore, languageName } from "../utils/format";
import { linesInRanges } from "../utils/highlight";

const maxOf = (values: (number | null | undefined)[]) => {
  const nums = values.filter((v): v is number => typeof v === "number");
  return nums.length ? Math.max(...nums) : null;
};

export default function ResultsPage() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const { data, error, loading } = useAsync(() => analysisApi.results(id), [id]);
  const [selected, setSelected] = useState(0);
  const [actionError, setActionError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const files = useMemo(() => data?.report.files ?? [], [data]);
  if (loading) return <Spinner label="Loading results…" />;
  if (error || !data) return <Alert>{error}</Alert>;

  const { submission, report } = data;
  const docs = files.filter((f): f is DocumentFileResult => f.kind === "document");
  const code = files.filter((f): f is CodeFileResult => f.kind === "code");
  const crossAvailable = docs.some((d) => d.cross_lingual_score !== null);
  const file = files[selected];

  const download = async () => {
    if (!data.report_id) return;
    setDownloading(true);
    try {
      await reportsApi.download(data.report_id);
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  const retry = async () => {
    try {
      await analysisApi.retry(id);
      navigate(`/analysis/${id}/monitor`);
    } catch (err) {
      setActionError(errorMessage(err));
    }
  };

  return (
    <>
      <PageHeader
        title={submission.title}
        description={`${ANALYSIS_LABELS[submission.analysis_type]} · ${formatDate(submission.completed_at)} · ${submission.processing_seconds?.toFixed(1) ?? "—"}s · engine ${report.engine ?? "—"}`}
        actions={
          <>
            <StatusBadge status={submission.status} />
            <Button variant="secondary" icon={RotateCcw} onClick={retry}>
              Re-run
            </Button>
            <Button icon={Download} onClick={download} loading={downloading} disabled={!data.report_id}>
              Download PDF
            </Button>
          </>
        }
      />
      {actionError && (
        <div className="mb-6">
          <Alert>{actionError}</Alert>
        </div>
      )}
      {submission.status === "failed" && (
        <div className="mb-6">
          <Alert title="Analysis did not complete">{submission.error_message}</Alert>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr]">
        <Card>
          <CardHeader title="Overall summary" icon={ShieldCheck} subtitle={report.summary_source === "llm" ? "Wording by language model; scores computed deterministically" : undefined} />
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <ScoreRing score={report.overall_score} label="Highest similarity" size={96} />
            <ScoreRing score={maxOf(docs.map((d) => d.semantic_score))} label="Semantic" size={96} />
            <ScoreRing score={crossAvailable ? maxOf(docs.map((d) => d.cross_lingual_score)) : null} label={crossAvailable ? "Cross-lingual" : "Cross-lingual (n/a)"} size={96} />
            <ScoreRing score={maxOf(code.map((c) => c.code_score))} label="Code" size={96} />
          </div>
          <p className="mt-5 text-sm leading-6 text-ink">{report.summary}</p>
        </Card>
        <Card>
          <CardHeader title="Similarity by file" />
          <div className="h-60">
            <ResponsiveContainer>
              <BarChart
                data={files.map((f) => ({
                  name: f.label.length > 13 ? `${f.label.slice(0, 12)}…` : f.label,
                  Semantic: f.kind === "document" ? f.semantic_score : null,
                  "Cross-lingual": f.kind === "document" ? f.cross_lingual_score : null,
                  Code: f.kind === "code" ? f.code_score : null,
                }))}
                margin={{ left: -20 }}
              >
                <CartesianGrid {...GRID} />
                <XAxis dataKey="name" {...AXIS} interval={0} />
                <YAxis domain={[0, 100]} {...AXIS} unit="%" />
                <Tooltip {...TOOLTIP} formatter={(v) => (typeof v === "number" ? `${v.toFixed(1)}%` : "n/a")} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="Semantic" fill={SERIES.semantic} radius={[4, 4, 0, 0]} maxBarSize={22} />
                <Bar dataKey="Cross-lingual" fill={SERIES.crossLingual} radius={[4, 4, 0, 0]} maxBarSize={22} />
                <Bar dataKey="Code" fill={SERIES.code} radius={[4, 4, 0, 0]} maxBarSize={22} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="mt-6 flex gap-2 overflow-x-auto pb-1" role="tablist" aria-label="Files">
        {files.map((f, i) => (
          <button
            key={`${f.kind}-${f.id}`}
            role="tab"
            aria-selected={selected === i}
            onClick={() => setSelected(i)}
            className={cx(
              "flex shrink-0 items-center gap-2 rounded-xl border px-3.5 py-2 text-sm font-medium transition-colors",
              selected === i ? "border-navy-900 bg-navy-900 text-white" : "border-line bg-white text-navy-900 hover:bg-ivory-100",
            )}
          >
            {f.kind === "document" ? <FileText size={15} aria-hidden /> : <Code2 size={15} aria-hidden />}
            {f.label}
            <span className="tabular-nums opacity-80">{formatScore(f.kind === "document" ? maxOf([f.semantic_score, f.cross_lingual_score]) : f.code_score, 0)}</span>
          </button>
        ))}
      </div>

      <div className="mt-4">
        {!file ? (
          <Card>
            <EmptyState icon={FileText} title="No file results" description="The analysis produced no per-file results." />
          </Card>
        ) : file.status === "failed" ? (
          <Alert title={`${file.label} could not be analysed`}>{file.error}</Alert>
        ) : file.kind === "document" ? (
          <DocumentResult file={file} />
        ) : (
          <CodeResult file={file} />
        )}
      </div>

      <Card className="mt-6">
        <CardHeader title="Agent collaboration" icon={Bot} subtitle={report.plan ?? undefined} />
        <AgentPipeline agents={data.agents} />
        {report.followup_rounds > 0 && (
          <p className="mt-4 text-sm text-muted">The Integrity Agent requested {report.followup_rounds} follow-up investigation round(s).</p>
        )}
        {(report.validation.issues?.length ?? 0) > 0 && (
          <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-muted">
            {report.validation.issues!.map((i, k) => (
              <li key={k}>
                {i.stage} #{i.file_id}: {i.issue}
              </li>
            ))}
          </ul>
        )}
      </Card>

      {report.limitations.length > 0 && (
        <div className="mt-6">
          <Limitations items={report.limitations} title="Limitations and interpretation notes" />
        </div>
      )}
    </>
  );
}

function DocumentResult({ file }: { file: DocumentFileResult }) {
  const analysis = file.analysis!;
  const [active, setActive] = useState<string | number | null>(null);
  const lang = file.language_details;
  const activeMatch = analysis.matches.find((m, i) => (m.id ?? i) === active);

  return (
    <div className="grid gap-6 xl:grid-cols-[1.4fr_1fr]">
      <div className="space-y-6">
        <Card>
          <CardHeader
            title="Submitted text"
            subtitle="Highlighted passages match other documents. Select one to see its source."
            action={
              <div className="flex flex-wrap gap-2">
                {Object.entries(MATCH_STYLES).map(([k, s]) => (
                  <span key={k} className="flex items-center gap-1.5 text-xs text-muted">
                    <span className={cx("h-3 w-3 rounded", s.mark)} /> {s.label}
                  </span>
                ))}
              </div>
            }
          />
          <div className="max-h-[28rem] overflow-y-auto rounded-xl bg-ivory-50 p-4">
            <HighlightedText text={file.text ?? ""} language={file.language} matches={analysis.matches} side="query" activeKey={active} onSelect={setActive} />
          </div>
        </Card>
        <Card>
          <CardHeader title={`Matching passages (${analysis.matches.length})`} subtitle={`Threshold ${analysis.threshold.toFixed(2)} · ${analysis.engine}`} />
          {analysis.matches.length === 0 ? (
            <p className="text-sm text-muted">No passage exceeded the similarity threshold.</p>
          ) : (
            <div className="space-y-4">
              {(activeMatch ? [activeMatch] : analysis.matches.slice(0, 8)).map((m, i) => (
                <PassagePair key={m.id ?? i} match={m} />
              ))}
              {activeMatch && (
                <Button variant="ghost" size="sm" onClick={() => setActive(null)}>
                  Show all matches
                </Button>
              )}
            </div>
          )}
        </Card>
      </div>

      <div className="space-y-6">
        <Card>
          <CardHeader title="Language" icon={Globe2} />
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <dt className="text-muted">Detected</dt>
            <dd className="font-medium text-navy-900">{lang.name}</dd>
            <dt className="text-muted">Confidence</dt>
            <dd className="tabular-nums">{lang.confidence.toFixed(2)}</dd>
            <dt className="text-muted">Reliability</dt>
            <dd>
              <ReliabilityBadge value={lang.reliability} />
            </dd>
            <dt className="text-muted">Model support</dt>
            <dd>{lang.model_support === "supported" ? <Badge tone="green">Supported</Badge> : <Badge tone="amber">Low confidence</Badge>}</dd>
          </dl>
          {lang.notes.length > 0 && <p className="mt-3 text-xs leading-5 text-muted">{lang.notes.join(" ")}</p>}
          <div className="mt-4 border-t border-line pt-4 text-sm">
            <p className="font-medium text-navy-900">Cross-lingual analysis</p>
            <p className="mt-1 text-muted">
              {analysis.cross_lingual_status === "available"
                ? `${formatScore(file.cross_lingual_score)} of the text matches documents in other languages.`
                : analysis.cross_lingual_status === "unavailable"
                  ? "Unavailable: the active engine is not multilingual."
                  : "No documents in other languages were available to compare."}
            </p>
            {file.cross_lingual?.pairs.map((p) => (
              <p key={p.pair} className="mt-2 text-xs text-ink">
                {p.pair.split("->").map(languageName).join(" → ")}: {p.matches} match(es), max {p.max_similarity.toFixed(2)}
              </p>
            ))}
          </div>
        </Card>
        <Card>
          <CardHeader title="Comparison sources" />
          {analysis.sources.length === 0 ? (
            <p className="text-sm text-muted">No similar documents found.</p>
          ) : (
            <ul className="space-y-3">
              {analysis.sources.map((s, i) => (
                <li key={i} className="rounded-xl border border-line p-3">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium text-navy-900">{s.label}</p>
                    <span className="text-sm font-semibold tabular-nums">{formatScore(s.coverage)}</span>
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {languageName(s.language)} · document similarity {s.document_similarity.toFixed(2)} · {s.matched_passages} passage(s)
                  </p>
                  {s.source_id && (
                    <Link to={`/compare/documents?left=${file.id}&right=${s.source_id}`} className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline">
                      <GitCompareArrows size={13} aria-hidden /> Compare side by side
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <CardHeader title="AI-writing indicators" icon={Sparkles} />
          <AIIndicatorPanel ai={file.ai} />
        </Card>
        <Limitations items={analysis.limitations} />
      </div>
    </div>
  );
}

function CodeResult({ file }: { file: CodeFileResult }) {
  const sim = file.similarity!;
  const [index, setIndex] = useState(0);
  const source = sim.sources[index];
  const highlighted = linesInRanges(source?.regions.map((r) => r.query_lines) ?? []);

  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_1fr]">
      <Card>
        <CardHeader title="Submitted code" subtitle={`${file.language} · parsed with ${sim.parser}`} />
        <CodeView source={file.text ?? ""} highlighted={highlighted} title={file.label} />
        {file.ast?.functions && file.ast.functions.length > 0 && (
          <p className="mt-3 text-xs text-muted">
            Functions: {file.ast.functions.map((f) => `${f.name} (${f.lines[0]}–${f.lines[1]})`).join(", ")}
          </p>
        )}
      </Card>
      <div className="space-y-6">
        <Card>
          <CardHeader title="Similar code" subtitle={`${sim.corpus_size} comparable ${file.language} files · threshold ${sim.threshold.toFixed(0)}%`} />
          {sim.sources.length === 0 ? (
            <p className="text-sm text-muted">No comparable code exceeded the prefilter.</p>
          ) : (
            <ul className="space-y-2">
              {sim.sources.map((s, i) => (
                <li key={i}>
                  <button
                    onClick={() => setIndex(i)}
                    className={cx("flex w-full items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-left text-sm", i === index ? "border-brand-600 bg-brand-50/50" : "border-line hover:bg-ivory-50")}
                  >
                    <span className="truncate font-medium text-navy-900">{s.source_label}</span>
                    <span className="font-semibold tabular-nums">{formatScore(s.score)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
        {source && (
          <Card>
            <CardHeader
              title="Structural evidence"
              action={
                source.source_id ? (
                  <Link to={`/compare/code?left=${file.id}&right=${source.source_id}`}>
                    <Button size="sm" variant="secondary" icon={GitCompareArrows}>
                      Side by side
                    </Button>
                  </Link>
                ) : undefined
              }
            />
            <dl className="grid grid-cols-2 gap-3 text-sm">
              <dt className="text-muted">Token fingerprints</dt>
              <dd className="tabular-nums">{source.token_similarity.toFixed(2)} (containment {source.token_containment.toFixed(2)})</dd>
              <dt className="text-muted">AST structure</dt>
              <dd className="tabular-nums">{source.structural_similarity?.toFixed(2) ?? "n/a"}</dd>
              <dt className="text-muted">Statements (any order)</dt>
              <dd className="tabular-nums">{source.statement_overlap?.toFixed(2) ?? "n/a"}</dd>
              <dt className="text-muted">Matching regions</dt>
              <dd>{source.regions.length}</dd>
            </dl>
            <p className="mt-4 text-sm leading-6 text-ink">{source.explanation}</p>
            {source.function_matches.length > 0 && (
              <table className="mt-4 w-full text-sm">
                <thead className="text-left text-xs uppercase tracking-wide text-muted">
                  <tr>
                    <th className="py-2 font-medium">Function</th>
                    <th className="py-2 font-medium">Matches</th>
                    <th className="py-2 text-right font-medium">Similarity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {source.function_matches.map((m, i) => (
                    <tr key={i}>
                      <td className="py-2 font-mono text-xs">
                        {m.query_function} <span className="text-muted">L{m.query_lines[0]}–{m.query_lines[1]}</span>
                      </td>
                      <td className="py-2 font-mono text-xs">
                        {m.source_function} {m.renamed && <Badge tone="gold">renamed</Badge>}
                      </td>
                      <td className="py-2 text-right tabular-nums">{m.token_similarity.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {source.notes.length > 0 && <p className="mt-3 text-xs text-muted">{source.notes.join(" ")}</p>}
          </Card>
        )}
      </div>
    </div>
  );
}

