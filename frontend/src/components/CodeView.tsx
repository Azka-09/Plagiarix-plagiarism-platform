import { cx } from "../utils/cx";

interface Props {
  source: string;
  highlighted: Set<number>;
  activeLines?: Set<number>;
  title?: string;
  maxHeight?: string;
}

export function CodeView({ source, highlighted, activeLines, title, maxHeight = "32rem" }: Props) {
  const lines = source.split("\n");
  return (
    <div className="overflow-hidden rounded-xl border border-navy-900/20 bg-[#0F2236]">
      {title && <div className="truncate border-b border-white/10 px-4 py-2 font-mono text-xs text-slate-300">{title}</div>}
      <pre className="overflow-auto py-3 font-mono text-[13px] leading-6" style={{ maxHeight }}>
        <code>
          {lines.map((line, i) => {
            const n = i + 1;
            const active = activeLines?.has(n);
            return (
              <div
                key={n}
                data-line={n}
                className={cx(
                  "flex pr-4",
                  highlighted.has(n) && "bg-brand-600/25",
                  active && "bg-gold-400/30",
                )}
              >
                <span className="w-12 shrink-0 select-none pr-3 text-right text-slate-500">{n}</span>
                <span className="whitespace-pre text-slate-100">{line || " "}</span>
              </div>
            );
          })}
        </code>
      </pre>
    </div>
  );
}
