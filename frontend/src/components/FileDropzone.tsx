import { FileCode2, FileText, UploadCloud, X } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { CODE_EXTENSIONS, extensionOf, validateFiles } from "../utils/files";
import { formatBytes } from "../utils/format";
import { cx } from "../utils/cx";

interface Props {
  files: File[];
  onChange: (files: File[]) => void;
  accept: string[];
  maxFiles: number;
  maxMb: number;
  onReject: (message: string) => void;
}

export function FileDropzone({ files, onChange, accept, maxFiles, maxMb, onReject }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const add = (incoming: File[]) => {
    const { accepted, problems } = validateFiles(incoming, files, accept, maxFiles, maxMb);
    if (problems.length) onReject(problems.join(" · "));
    if (accepted.length) onChange([...files, ...accepted]);
  };

  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    setDragging(false);
    add(Array.from(event.dataTransfer.files));
  };

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        aria-label="Upload files"
        onClick={() => input.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={cx(
          "flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-600",
          dragging ? "border-brand-600 bg-brand-50" : "border-line bg-ivory-50 hover:border-brand-500 hover:bg-white",
        )}
      >
        <span className="rounded-2xl bg-white p-3 text-brand-700 shadow-card">
          <UploadCloud size={28} aria-hidden />
        </span>
        <p className="mt-4 text-sm font-semibold text-navy-900">Drag and drop files here, or click to browse</p>
        <p className="mt-1 text-xs text-muted">
          Up to {maxFiles} files · {maxMb} MB each · uploaded code is never executed
        </p>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          data-testid="file-input"
          accept={accept.join(",")}
          onChange={(e) => {
            add(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
        />
      </div>

      {files.length > 0 && (
        <ul className="mt-4 divide-y divide-line rounded-xl border border-line bg-white">
          {files.map((file) => {
            const Icon = CODE_EXTENSIONS.has(extensionOf(file.name)) ? FileCode2 : FileText;
            return (
              <li key={`${file.name}-${file.size}`} className="flex items-center gap-3 px-4 py-2.5">
                <Icon size={18} className="shrink-0 text-brand-700" aria-hidden />
                <span className="min-w-0 flex-1 truncate text-sm text-ink">{file.name}</span>
                <span className="text-xs tabular-nums text-muted">{formatBytes(file.size)}</span>
                <button
                  type="button"
                  className="rounded-lg p-1 text-muted hover:bg-ivory-100 hover:text-rose-600"
                  onClick={() => onChange(files.filter((f) => f !== file))}
                  aria-label={`Remove ${file.name}`}
                >
                  <X size={16} />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
