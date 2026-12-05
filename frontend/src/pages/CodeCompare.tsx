import { Code2, GitCompareArrows } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CodeView } from "../components/CodeView";
import { ComparePicker } from "../components/ComparePicker";
import { Alert, Badge, Button, Card, CardHeader, EmptyState, PageHeader, ScoreRing } from "../components/ui";
import { cx } from "../utils/cx";
import { errorMessage } from "../services/api";
import { compareApi } from "../services/endpoints";
import type { CodeCompareResult } from "../types/api";
import { linesInRanges } from "../utils/highlight";

const num = (v: string | null) => (v ? Number(v) : null);

export default function CodeComparePage() {
  const [params, setParams] = useSearchParams();
  const [left, setLeft] = useState<number | null>(num(params.get("left")));
  const [right, setRight] = useState<number | null>(num(params.get("right")));
  const [result, setResult] = useState<CodeCompareResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [focus, setFocus] = useState<number | null>(null);

  const run = async (l = left, r = right) => {
    if (!l || !r) return setError("Select two code files to compare.");
    setLoading(true);
    setError(null);
    setFocus(null);
    try {
      setResult(await compareApi.code(l, r));
      setParams({ left: String(l), right: String(r) });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (left && right) void run(left, right);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fm = focus !== null ? result?.function_matches[focus] : undefined;
  return (
    <>
      <PageHeader title="Code comparison" description="Structural comparison that ignores identifiers, literals, comments and formatting." />
      <Card>
        <ComparePicker kind="code" left={left} right={right} onChange={(l, r) => { setLeft(l); setRight(r); }} />
        <div className="mt-4 flex justify-end">
          <Button icon={GitCompareArrows} onClick={() => run()} loading={loading}>
            Compare
          </Button>
        </div>
        {error && <div className="mt-4"><Alert>{error}</Alert></div>}
      </Card>

      {!result ? (
        <Card className="mt-6">
          <EmptyState icon={Code2} title="Choose two source files" description="Files must be in the same language (C and C++ count as one family)." />
        </Card>
      ) : (
        <>
          <div className="mt-6 grid gap-6 lg:grid-cols-[260px_1fr]">
            <Card className="flex flex-col items-center justify-center">
              <ScoreRing score={result.score} label={`Code similarity (threshold ${result.threshold.toFixed(0)}%)`} />
            </Card>
            <Card>
              <CardHeader title="Structural evidence" />
              <div className="flex flex-wrap gap-2">
                <Badge tone="navy">Token fingerprints {result.token_similarity.toFixed(2)}</Badge>
                <Badge tone="navy">Containment {result.token_containment.toFixed(2)}</Badge>
                <Badge tone="green">AST structure {result.structural_similarity?.toFixed(2) ?? "n/a"}</Badge>
                <Badge tone="gold">Statements {result.statement_overlap?.toFixed(2) ?? "n/a"}</Badge>
                <Badge tone="gray">{result.regions.length} matching region(s)</Badge>
              </div>
              <p className="mt-4 text-sm leading-6 text-ink">{result.explanation}</p>
              {result.function_matches.length > 0 && (
                <div className="mt-4 flex flex-wrap gap-2">
                  {result.function_matches.map((m, i) => (
                    <button
                      key={i}
                      onClick={() => setFocus(focus === i ? null : i)}
                      className={cx("rounded-lg border px-2.5 py-1 font-mono text-xs", focus === i ? "border-gold-500 bg-gold-300/30" : "border-line hover:bg-ivory-50")}
                    >
                      {m.query_function} ↔ {m.source_function} · {m.token_similarity.toFixed(2)}
                    </button>
                  ))}
                </div>
              )}
              {result.notes.length > 0 && <p className="mt-3 text-xs text-muted">{result.notes.join(" ")}</p>}
            </Card>
          </div>
          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <CodeView
              source={result.left.source}
              title={`${result.left.label} · ${result.left.parser}`}
              highlighted={linesInRanges(result.regions.map((r) => r.query_lines))}
              activeLines={fm ? linesInRanges([fm.query_lines]) : undefined}
            />
            <CodeView
              source={result.right.source}
              title={`${result.right.label} · ${result.right.parser}`}
              highlighted={linesInRanges(result.regions.map((r) => r.source_lines))}
              activeLines={fm ? linesInRanges([fm.source_lines]) : undefined}
            />
          </div>
          <p className="mt-3 text-xs text-muted">Green lines: matching normalised token regions. Gold lines: the selected function pair.</p>
        </>
      )}
    </>
  );
}
