export const LANGUAGE_NAMES: Record<string, string> = {
  en: "English",
  ur: "Urdu",
  ps: "Pashto",
  pa: "Punjabi",
  bal: "Balochi",
  skr: "Saraiki",
  ar: "Arabic",
  und: "Undetermined",
  other: "Other",
};

export const ANALYSIS_LABELS: Record<string, string> = {
  document: "Document plagiarism",
  cross_lingual: "Cross-lingual",
  code: "Code similarity",
  combined: "Combined",
};

export const AGENT_LABELS: Record<string, string> = {
  supervisor: "Supervisor Agent",
  document: "Document Intelligence Agent",
  code: "Code Intelligence Agent",
  integrity: "Integrity & Reporting Agent",
  system: "System",
};

export function languageName(code: string | null | undefined): string {
  if (!code) return "—";
  return LANGUAGE_NAMES[code] ?? code;
}

export function formatScore(value: number | null | undefined, digits = 1): string {
  return value === null || value === undefined ? "n/a" : `${value.toFixed(digits)}%`;
}

export function formatDate(value: string | null | undefined, withTime = true): string {
  if (!value) return "—";
  const date = new Date(value);
  return date.toLocaleString(undefined, withTime
    ? { dateStyle: "medium", timeStyle: "short" }
    : { dateStyle: "medium" });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export type Severity = "low" | "moderate" | "high" | "none";

export function severity(score: number | null | undefined): Severity {
  if (score === null || score === undefined) return "none";
  if (score >= 60) return "high";
  if (score >= 25) return "moderate";
  return "low";
}

export const SEVERITY_STYLES: Record<Severity, { text: string; bg: string; ring: string; label: string }> = {
  high: { text: "text-rose-700", bg: "bg-rose-50", ring: "#BE123C", label: "High similarity" },
  moderate: { text: "text-amber-700", bg: "bg-amber-50", ring: "#C29D4E", label: "Moderate similarity" },
  low: { text: "text-brand-700", bg: "bg-brand-50", ring: "#047857", label: "Low similarity" },
  none: { text: "text-muted", bg: "bg-ivory-100", ring: "#94A3B8", label: "Not available" },
};

/** Text direction for scripts that read right-to-left. */
export function textDirection(language: string | null | undefined): "rtl" | "ltr" {
  return language && ["ur", "ar", "ps", "skr", "bal"].includes(language) ? "rtl" : "ltr";
}

export function scriptFontClass(language: string | null | undefined): string {
  if (language === "ur" || language === "skr" || language === "bal") return "font-urdu leading-[2.2]";
  if (language === "ar" || language === "ps") return "font-arabic leading-loose";
  return "";
}
