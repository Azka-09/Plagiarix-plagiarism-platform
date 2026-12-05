import type { Tone } from "../components/ui";

export const MATCH_STYLES: Record<string, { label: string; tone: Tone; mark: string }> = {
  exact: { label: "Exact / near-verbatim", tone: "red", mark: "bg-rose-100 decoration-rose-400" },
  paraphrase: { label: "Paraphrase", tone: "amber", mark: "bg-amber-100 decoration-amber-400" },
  cross_lingual: { label: "Cross-lingual", tone: "blue", mark: "bg-sky-100 decoration-sky-400" },
};
