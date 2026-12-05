import { AlertTriangle, Info } from "lucide-react";
import type { AIResult, PassageMatch } from "../types/api";
import { languageName, scriptFontClass, textDirection } from "../utils/format";
import { segmentText, type Highlight } from "../utils/highlight";
import { MATCH_STYLES } from "../utils/matchStyles";
import { Badge, type Tone } from "./ui";
import { cx } from "../utils/cx";

export function MatchTypeBadge({ type }: { type: string }) {
  const style = MATCH_STYLES[type] ?? { label: type, tone: "gray" as Tone };
  return <Badge tone={style.tone}>{style.label}</Badge>;
}

export function ReliabilityBadge({ value }: { value: string | null | undefined }) {
  if (!value) return null;
  const tone: Tone = value === "high" || value === "user_provided" ? "green" : value === "medium" ? "gold" : "red";
  return <Badge tone={tone}>Reliability: {value.replace("_", " ")}</Badge>;
}

interface HighlightedTextProps {
  text: string;
  language: string | null;
  matches: PassageMatch[];
  side: "query" | "source";
  activeKey?: string | number | null;
  onSelect?: (key: string | number) => void;
}

export function HighlightedText({ text, language, matches, side, activeKey, onSelect }: HighlightedTextProps) {
  const highlights: Highlight[] = matches.map((m, i) => {
    const span = side === "query" ? m.query_span : m.source_span;
    return { start: span[0], end: span[1], kind: m.match_type, key: m.id ?? i };
  });
  return (
    <div
      dir={textDirection(language)}
      className={cx("whitespace-pre-wrap text-[15px] leading-7 text-ink", scriptFontClass(language))}
    >
      {segmentText(text, highlights).map((seg, i) =>
        seg.highlight ? (
          <mark
            key={i}
            onClick={() => onSelect?.(seg.highlight!.key)}
            className={cx(
              "cursor-pointer rounded px-0.5 underline decoration-2 underline-offset-4 transition-shadow",
              MATCH_STYLES[seg.highlight.kind]?.mark,
              activeKey === seg.highlight.key && "ring-2 ring-navy-900/60",
            )}
            data-testid="match-highlight"
          >
            {seg.text}
          </mark>
        ) : (
          <span key={i}>{seg.text}</span>
        ),
      )}
    </div>
  );
}

export function PassagePair({ match }: { match: PassageMatch }) {
  return (
    <div className="rounded-xl border border-line">
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-ivory-50 px-4 py-2.5">
        <MatchTypeBadge type={match.match_type} />
        <Badge tone="navy">Similarity {match.similarity.toFixed(2)}</Badge>
        <ReliabilityBadge value={match.reliability} />
        <span className="ml-auto truncate text-xs text-muted" title={match.source_label}>
          {match.source_label}
        </span>
      </div>
      <div className="grid gap-px bg-line md:grid-cols-2">
        {(["query", "source"] as const).map((side) => {
          const lang = side === "query" ? match.query_language : match.source_language;
          return (
            <div key={side} className="bg-white p-4">
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
                {side === "query" ? "Submitted passage" : "Matched source"} · {languageName(lang)}
              </p>
              <p dir={textDirection(lang)} className={cx("text-sm leading-6 text-ink", scriptFontClass(lang))}>
                {side === "query" ? match.query_text : match.source_text}
              </p>
            </div>
          );
        })}
      </div>
      <p className="flex gap-2 border-t border-line px-4 py-2.5 text-xs text-muted">
        <Info size={14} className="mt-0.5 shrink-0" aria-hidden />
        {match.explanation}
      </p>
    </div>
  );
}

const VERDICT: Record<string, { label: string; tone: Tone }> = {
  indicators_detected: { label: "AI-writing indicators detected", tone: "amber" },
  no_strong_indicators: { label: "No strong AI-writing indicators detected", tone: "green" },
  inconclusive: { label: "Inconclusive result", tone: "gray" },
};

export function AIIndicatorPanel({ ai }: { ai: AIResult | null }) {
  if (!ai) return <p className="text-sm text-muted">AI-writing indicators were not evaluated for this file.</p>;
  const verdict = VERDICT[ai.verdict] ?? VERDICT.inconclusive;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={verdict.tone} className="px-3 py-1 text-sm">
          {verdict.label}
        </Badge>
        <span className="text-sm text-muted">{ai.reason}</span>
      </div>
      {ai.signals.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="py-2 pr-4 font-medium">Signal</th>
                <th className="py-2 pr-4 font-medium">Value</th>
                <th className="py-2 pr-4 font-medium">Threshold</th>
                <th className="py-2 font-medium">Triggered</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {ai.signals.map((s) => (
                <tr key={s.name} title={s.description}>
                  <td className="py-2 pr-4 capitalize text-ink">{s.name.replaceAll("_", " ")}</td>
                  <td className="py-2 pr-4 tabular-nums">{s.value.toFixed(3)}</td>
                  <td className="py-2 pr-4 text-muted">{s.threshold}</td>
                  <td className="py-2">{s.triggered ? <Badge tone="amber">Yes</Badge> : <Badge tone="gray">No</Badge>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Limitations items={ai.limitations} title="Why this is not proof" />
    </div>
  );
}

export function Limitations({ items, title = "Limitations" }: { items: string[]; title?: string }) {
  if (!items.length) return null;
  return (
    <div className="rounded-xl border border-gold-400/40 bg-gold-300/10 p-4">
      <p className="flex items-center gap-2 text-sm font-semibold text-navy-900">
        <AlertTriangle size={16} className="text-gold-500" aria-hidden />
        {title}
      </p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-ink">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}
