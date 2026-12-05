import { Code2, FileSearch, Globe2, Layers, PlayCircle, type LucideIcon } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileDropzone } from "../components/FileDropzone";
import { extensionOf } from "../utils/files";
import { Alert, Badge, Button, Card, CardHeader, Field, Input, PageHeader, Select, Spinner } from "../components/ui";
import { cx } from "../utils/cx";
import { useAsync } from "../hooks/useAsync";
import { errorMessage } from "../services/api";
import { analysisApi, submissionsApi, systemApi } from "../services/endpoints";
import type { AnalysisType } from "../types/api";

const TYPES: { id: AnalysisType; title: string; text: string; icon: LucideIcon }[] = [
  { id: "document", title: "Document plagiarism", text: "Semantic and verbatim matching for PDF, DOCX and TXT.", icon: FileSearch },
  { id: "cross_lingual", title: "Cross-lingual plagiarism", text: "Find translated content across the supported languages.", icon: Globe2 },
  { id: "code", title: "Code similarity", text: "Structural AST and fingerprint comparison of source files.", icon: Code2 },
  { id: "combined", title: "Combined analysis", text: "Documents and code in a single submission.", icon: Layers },
];

export default function NewAnalysisPage() {
  const navigate = useNavigate();
  const { data: caps, loading, error: capsError } = useAsync(systemApi.capabilities);
  const [type, setType] = useState<AnalysisType>("document");
  const [files, setFiles] = useState<File[]>([]);
  const [title, setTitle] = useState("");
  const [language, setLanguage] = useState("");
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);

  const accept = useMemo(() => {
    if (!caps) return [];
    const code = Object.keys(caps.code_extensions);
    if (type === "code") return code;
    if (type === "combined") return [...caps.document_extensions, ...code];
    return caps.document_extensions;
  }, [caps, type]);

  if (loading) return <Spinner />;
  if (capsError || !caps) return <Alert>{capsError}</Alert>;

  const changeType = (next: AnalysisType) => {
    setType(next);
    setError(null);
    setFiles((current) => current.filter((f) => {
      const code = Object.keys(caps.code_extensions);
      const allowed = next === "code" ? code : next === "combined" ? [...caps.document_extensions, ...code] : caps.document_extensions;
      return allowed.includes(extensionOf(f.name));
    }));
  };

  const start = async () => {
    setError(null);
    if (files.length === 0) return setError("Add at least one file to analyse.");
    try {
      setProgress(0);
      const { submission, warnings } = await submissionsApi.upload(
        files,
        { title, analysis_type: type, language_hint: language || undefined },
        setProgress,
      );
      setWarnings(warnings);
      await analysisApi.start(submission.id);
      navigate(`/analysis/${submission.id}/monitor`);
    } catch (err) {
      setError(errorMessage(err));
      setProgress(null);
    }
  };

  const engine = caps.engine;
  return (
    <>
      <PageHeader title="New analysis" description="Upload files, choose an analysis type and let the agents investigate." />

      {engine.loaded && engine.kind === "lexical" && (
        <div className="mb-6">
          <Alert tone="warning" title="Running with the lexical fallback engine">
            {engine.fallback_reason ?? "The multilingual embedding model is not loaded."} Copied text is still detected; paraphrase and
            cross-lingual results will be marked unavailable.
          </Alert>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Card>
            <CardHeader title="1. Analysis type" />
            <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Analysis type">
              {TYPES.map(({ id, title: label, text, icon: Icon }) => (
                <button
                  key={id}
                  role="radio"
                  aria-checked={type === id}
                  onClick={() => changeType(id)}
                  className={cx(
                    "flex gap-3 rounded-2xl border p-4 text-left transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-600",
                    type === id ? "border-brand-600 bg-brand-50/60 ring-1 ring-brand-600" : "border-line hover:border-brand-500",
                  )}
                >
                  <span className={cx("h-fit rounded-xl p-2", type === id ? "bg-brand-700 text-white" : "bg-ivory-100 text-navy-900")}>
                    <Icon size={18} aria-hidden />
                  </span>
                  <span>
                    <span className="block text-sm font-semibold text-navy-900">{label}</span>
                    <span className="mt-0.5 block text-xs leading-5 text-muted">{text}</span>
                  </span>
                </button>
              ))}
            </div>
          </Card>

          <Card>
            <CardHeader title="2. Files" subtitle={`Accepted: ${accept.join(" ")}`} />
            <FileDropzone
              files={files}
              onChange={(f) => {
                setFiles(f);
                setError(null);
              }}
              accept={accept}
              maxFiles={caps.max_files_per_upload}
              maxMb={caps.max_upload_mb}
              onReject={setError}
            />
            {type !== "code" && (
              <p className="mt-3 text-xs text-muted">
                Tip: upload two or more files to compare them with each other as well as with previous submissions and reference datasets.
              </p>
            )}
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader title="3. Details" />
            <div className="space-y-4">
              <Field label="Title" htmlFor="title" hint="Defaults to the first file name.">
                <Input id="title" value={title} maxLength={255} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Assignment 2 – Essay" />
              </Field>
              {type !== "code" && (
                <Field label="Document language" htmlFor="language" hint="Optional. Leave on auto-detect unless detection is wrong.">
                  <Select id="language" value={language} onChange={(e) => setLanguage(e.target.value)}>
                    <option value="">Auto-detect</option>
                    {caps.languages.map((l) => (
                      <option key={l.code} value={l.code}>
                        {l.name}
                      </option>
                    ))}
                  </Select>
                </Field>
              )}
              {error && <Alert>{error}</Alert>}
              {warnings.map((w) => (
                <Alert key={w} tone="warning">
                  {w}
                </Alert>
              ))}
              {progress !== null && (
                <div aria-live="polite">
                  <div className="flex justify-between text-xs text-muted">
                    <span>{progress < 100 ? "Uploading…" : "Processing files…"}</span>
                    <span className="tabular-nums">{progress}%</span>
                  </div>
                  <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-ivory-100">
                    <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${progress}%` }} />
                  </div>
                </div>
              )}
              <Button className="w-full" icon={PlayCircle} onClick={start} loading={progress !== null} disabled={files.length === 0}>
                Start analysis
              </Button>
            </div>
          </Card>

          <Card>
            <CardHeader title="Language support" subtitle={`Model: ${caps.configured_model}`} />
            <ul className="space-y-2">
              {caps.languages.map((l) => (
                <li key={l.code} className="flex items-center justify-between text-sm">
                  <span className="text-ink">{l.name}</span>
                  {l.model_support === "supported" ? (
                    <Badge tone="green">Supported</Badge>
                  ) : (
                    <Badge tone="amber" className="whitespace-nowrap">Low confidence</Badge>
                  )}
                </li>
              ))}
            </ul>
            <p className="mt-3 text-xs leading-5 text-muted">
              Balochi and Saraiki are not training languages of the embedding model; their results rely on related languages and are
              flagged as low confidence.
            </p>
          </Card>
        </div>
      </div>
    </>
  );
}
