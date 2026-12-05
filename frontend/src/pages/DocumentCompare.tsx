import { GitCompareArrows } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ComparePicker } from "../components/ComparePicker";
import { HighlightedText, Limitations, PassagePair } from "../components/Evidence";
import { Alert, Badge, Button, Card, CardHeader, EmptyState, PageHeader } from "../components/ui";
import { cx } from "../utils/cx";
import { MATCH_STYLES } from "../utils/matchStyles";
import { errorMessage } from "../services/api";
import { compareApi } from "../services/endpoints";
import type { DocumentComparison } from "../types/api";
import { formatScore, languageName } from "../utils/format";

const num = (v: string | null) => (v ? Number(v) : null);

export default function DocumentComparePage() {
  const [params, setParams] = useSearchParams();
  const [left, setLeft] = useState<number | null>(num(params.get("left")));
  const [right, setRight] = useState<number | null>(num(params.get("right")));
  const [result, setResult] = useState<DocumentComparison | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState<string | number | null>(null);

  const run = async (l = left, r = right) => {
    if (!l || !r) return setError("Select two documents to compare.");
    setLoading(true);
    setError(null);
    setActive(null);
    try {
      setResult(await compareApi.documents(l, r));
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

  const activeMatch = active === null ? undefined : result?.matches[Number(active)];
  return (
    <>
      <PageHeader title="Document comparison" description="Align two documents passage by passage, including matches across languages." />
      <Card>
        <ComparePicker kind="document" left={left} right={right} onChange={(l, r) => { setLeft(l); setRight(r); }} />
        <div className="mt-4 flex justify-end">
          <Button icon={GitCompareArrows} onClick={() => run()} loading={loading}>
            Compare
          </Button>
        </div>
        {error && <div className="mt-4"><Alert>{error}</Alert></div>}
      </Card>

      {!result ? (
        <Card className="mt-6">
          <EmptyState icon={GitCompareArrows} title="Choose two documents" description="Pick any documents you can access: your submissions or reference datasets." />
        </Card>
      ) : (
        <>
          <div className="mt-6 flex flex-wrap items-center gap-3">
            <Badge tone="green">Semantic {formatScore(result.semantic_score)}</Badge>
            <Badge tone="blue">Cross-lingual {result.cross_lingual_status === "unavailable" ? "unavailable" : formatScore(result.cross_lingual_score)}</Badge>
            <Badge tone="navy">Document similarity {result.document_similarity?.toFixed(2) ?? "n/a"}</Badge>
            <Badge tone="gray">{result.matches.length} matching passage(s) · threshold {result.threshold.toFixed(2)}</Badge>
            <span className="ml-auto flex gap-3">
              {Object.entries(MATCH_STYLES).map(([k, s]) => (
                <span key={k} className="flex items-center gap-1.5 text-xs text-muted">
                  <span className={cx("h-3 w-3 rounded", s.mark)} /> {s.label}
                </span>
              ))}
            </span>
          </div>
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {(["left", "right"] as const).map((side) => (
              <Card key={side}>
                <CardHeader title={result[side].label} subtitle={languageName(result[side].language)} />
                <div className="max-h-[32rem] overflow-y-auto rounded-xl bg-ivory-50 p-4">
                  <HighlightedText
                    text={result[side].text}
                    language={result[side].language}
                    matches={result.matches.map((m, i) => ({ ...m, id: i }))}
                    side={side === "left" ? "query" : "source"}
                    activeKey={active}
                    onSelect={setActive}
                  />
                </div>
              </Card>
            ))}
          </div>
          {activeMatch && <div className="mt-4"><PassagePair match={activeMatch} /></div>}
          {result.limitations.length > 0 && <div className="mt-6"><Limitations items={result.limitations} /></div>}
        </>
      )}
    </>
  );
}
