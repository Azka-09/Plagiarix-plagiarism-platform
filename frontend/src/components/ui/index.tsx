import { AlertCircle, CheckCircle2, ChevronLeft, ChevronRight, Info, Loader2, type LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";
import { forwardRef } from "react";
import { SEVERITY_STYLES, severity } from "../../utils/format";

import { cx } from "../../utils/cx";


export function Card({ children, className, padded = true }: { children: ReactNode; className?: string; padded?: boolean }) {
  return (
    <section className={cx("rounded-2xl border border-line bg-white shadow-card", padded && "p-5 sm:p-6", className)}>
      {children}
    </section>
  );
}

export function CardHeader({ title, subtitle, action, icon: Icon }: { title: string; subtitle?: string; action?: ReactNode; icon?: LucideIcon }) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="flex items-start gap-3">
        {Icon && (
          <span className="mt-0.5 rounded-lg bg-brand-50 p-2 text-brand-700">
            <Icon size={18} aria-hidden />
          </span>
        )}
        <div>
          <h2 className="text-base font-semibold text-navy-900">{title}</h2>
          {subtitle && <p className="mt-0.5 text-sm text-muted">{subtitle}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

type Variant = "primary" | "secondary" | "ghost" | "danger";
const VARIANTS: Record<Variant, string> = {
  primary: "bg-brand-700 text-white hover:bg-brand-800 focus-visible:ring-brand-600 disabled:bg-brand-700/50",
  secondary: "border border-line bg-white text-navy-900 hover:bg-ivory-100 focus-visible:ring-brand-600",
  ghost: "text-navy-900 hover:bg-ivory-100 focus-visible:ring-brand-600",
  danger: "bg-rose-600 text-white hover:bg-rose-700 focus-visible:ring-rose-500",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  loading?: boolean;
  icon?: LucideIcon;
  size?: "sm" | "md";
}

export function Button({ variant = "primary", loading, icon: Icon, size = "md", className, children, disabled, ...rest }: ButtonProps) {
  return (
    <button
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-xl font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60",
        size === "sm" ? "px-3 py-1.5 text-sm" : "px-4 py-2.5 text-sm",
        VARIANTS[variant],
        className,
      )}
      disabled={disabled || loading}
      {...rest}
    >
      {loading ? <Loader2 size={16} className="animate-spin" aria-hidden /> : Icon && <Icon size={16} aria-hidden />}
      {children}
    </button>
  );
}

const BADGE_TONES = {
  green: "bg-brand-50 text-brand-700 ring-brand-600/20",
  navy: "bg-navy-900/5 text-navy-900 ring-navy-900/10",
  gold: "bg-gold-300/30 text-gold-500 ring-gold-400/40",
  red: "bg-rose-50 text-rose-700 ring-rose-600/20",
  amber: "bg-amber-50 text-amber-700 ring-amber-600/20",
  gray: "bg-slate-100 text-slate-600 ring-slate-500/20",
  blue: "bg-sky-50 text-sky-700 ring-sky-600/20",
} as const;
export type Tone = keyof typeof BADGE_TONES;

export function Badge({ tone = "gray", children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={cx("inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset", BADGE_TONES[tone], className)}>
      {children}
    </span>
  );
}

const STATUS_TONES: Record<string, Tone> = {
  completed: "green", complete: "green", running: "blue", queued: "gold", uploaded: "gray", pending: "gray",
  failed: "red", skipped: "gray",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge tone={STATUS_TONES[status] ?? "gray"}>
      {status === "running" && <Loader2 size={12} className="animate-spin" aria-hidden />}
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </Badge>
  );
}

export function Spinner({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-12 text-sm text-muted" role="status">
      <Loader2 className="animate-spin text-brand-700" size={20} aria-hidden />
      {label}
    </div>
  );
}

export function Alert({ tone = "error", title, children }: { tone?: "error" | "info" | "success" | "warning"; title?: string; children: ReactNode }) {
  const styles = {
    error: ["border-rose-200 bg-rose-50 text-rose-800", AlertCircle],
    warning: ["border-amber-200 bg-amber-50 text-amber-900", AlertCircle],
    info: ["border-sky-200 bg-sky-50 text-sky-900", Info],
    success: ["border-brand-100 bg-brand-50 text-brand-800", CheckCircle2],
  } as const;
  const [classes, Icon] = styles[tone];
  return (
    <div className={cx("flex gap-3 rounded-xl border px-4 py-3 text-sm", classes)} role={tone === "error" ? "alert" : "status"}>
      <Icon size={18} className="mt-0.5 shrink-0" aria-hidden />
      <div>
        {title && <p className="font-semibold">{title}</p>}
        <div className={title ? "mt-0.5" : ""}>{children}</div>
      </div>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }: { icon: LucideIcon; title: string; description?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <span className="rounded-2xl bg-ivory-100 p-4 text-brand-700">
        <Icon size={28} aria-hidden />
      </span>
      <h3 className="mt-4 text-base font-semibold text-navy-900">{title}</h3>
      {description && <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-navy-900">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Pagination({ page, pageSize, total, onChange }: { page: number; pageSize: number; total: number; onChange: (page: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="flex items-center justify-between gap-3 border-t border-line px-4 py-3 text-sm text-muted">
      <span>
        {total === 0 ? "No results" : `Showing ${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total}`}
      </span>
      <div className="flex items-center gap-1">
        <Button variant="ghost" size="sm" icon={ChevronLeft} disabled={page <= 1} onClick={() => onChange(page - 1)} aria-label="Previous page" />
        <span className="px-2 tabular-nums">
          {page} / {pages}
        </span>
        <Button variant="ghost" size="sm" icon={ChevronRight} disabled={page >= pages} onClick={() => onChange(page + 1)} aria-label="Next page" />
      </div>
    </div>
  );
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { id: T; label: string; icon?: LucideIcon }[]; value: T; onChange: (id: T) => void }) {
  return (
    <div className="flex gap-1 overflow-x-auto rounded-xl border border-line bg-white p-1" role="tablist">
      {tabs.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          role="tab"
          aria-selected={value === id}
          onClick={() => onChange(id)}
          className={cx(
            "flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
            value === id ? "bg-navy-900 text-white" : "text-muted hover:bg-ivory-100 hover:text-navy-900",
          )}
        >
          {Icon && <Icon size={15} aria-hidden />}
          {label}
        </button>
      ))}
    </div>
  );
}

export function StatCard({ label, value, icon: Icon, hint, accent = "brand" }: { label: string; value: ReactNode; icon: LucideIcon; hint?: string; accent?: "brand" | "navy" | "gold" }) {
  const accents = { brand: "bg-brand-50 text-brand-700", navy: "bg-navy-900/5 text-navy-900", gold: "bg-gold-300/30 text-gold-500" };
  return (
    <Card className="flex items-start justify-between gap-3">
      <div>
        <p className="text-sm font-medium text-muted">{label}</p>
        <p className="mt-2 text-2xl font-semibold tabular-nums text-navy-900">{value}</p>
        {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
      </div>
      <span className={cx("rounded-xl p-2.5", accents[accent])}>
        <Icon size={20} aria-hidden />
      </span>
    </Card>
  );
}

export function ScoreRing({ score, label, size = 112 }: { score: number | null | undefined; label: string; size?: number }) {
  const style = SEVERITY_STYLES[severity(score)];
  const radius = (size - 12) / 2;
  const circumference = 2 * Math.PI * radius;
  const pct = score ?? 0;
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90" aria-hidden>
          <circle cx={size / 2} cy={size / 2} r={radius} stroke="#E2E8F0" strokeWidth="9" fill="none" />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            stroke={style.ring}
            strokeWidth="9"
            fill="none"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - Math.min(pct, 100) / 100)}
            className="transition-[stroke-dashoffset] duration-700"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-xl font-semibold tabular-nums text-navy-900">{score === null || score === undefined ? "n/a" : `${Math.round(score)}%`}</span>
        </div>
      </div>
      <span className="text-center text-xs font-medium text-muted">{label}</span>
    </div>
  );
}

const fieldClasses =
  "w-full rounded-xl border border-line bg-white px-3.5 py-2.5 text-sm text-ink placeholder:text-slate-400 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20 disabled:bg-ivory-100";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...props }, ref) {
  return <input ref={ref} className={cx(fieldClasses, className)} {...props} />;
});

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function Select({ className, children, ...props }, ref) {
  return (
    <select ref={ref} className={cx(fieldClasses, "pr-8", className)} {...props}>
      {children}
    </select>
  );
});

export function Field({ label, htmlFor, error, hint, children }: { label: string; htmlFor: string; error?: string; hint?: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-sm font-medium text-navy-900">
        {label}
      </label>
      {children}
      {error ? (
        <p className="text-xs text-rose-600" role="alert">
          {error}
        </p>
      ) : (
        hint && <p className="text-xs text-muted">{hint}</p>
      )}
    </div>
  );
}
