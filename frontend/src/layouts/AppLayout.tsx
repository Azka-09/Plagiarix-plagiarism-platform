import {
  Bell,
  Code2,
  FileStack,
  GitCompareArrows,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  PlusCircle,
  ShieldCheck,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { StatusBadge } from "../components/ui";
import { cx } from "../utils/cx";
import { useAuth } from "../context/AuthContext";
import { systemApi } from "../services/endpoints";
import type { DashboardData } from "../types/api";
import { formatDate } from "../utils/format";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  staff?: boolean;
}

const NAV: NavItem[] = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/analysis/new", label: "New Analysis", icon: PlusCircle },
  { to: "/history", label: "History", icon: History },
  { to: "/compare/documents", label: "Document Comparison", icon: GitCompareArrows },
  { to: "/compare/code", label: "Code Comparison", icon: Code2 },
  { to: "/admin", label: "Administration", icon: ShieldCheck, staff: true },
];

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-2.5">
      <span className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 text-white">
        <FileStack size={18} aria-hidden />
        <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-gold-400 ring-2 ring-white" />
      </span>
      <span className={cx("text-lg font-semibold tracking-tight", light ? "text-white" : "text-navy-900")}>Plagiarix</span>
    </Link>
  );
}

function Notifications() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<DashboardData["recent_submissions"]>([]);
  const ref = useRef<HTMLDivElement>(null);
  const location = useLocation();

  useEffect(() => {
    systemApi
      .dashboard()
      .then((d) => setItems(d.recent_submissions.filter((s) => ["completed", "failed", "running"].includes(s.status))))
      .catch(() => setItems([]));
  }, [location.pathname]);

  useEffect(() => {
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const unread = items.filter((i) => i.status !== "running").length;
  return (
    <div className="relative" ref={ref}>
      <button
        className="relative rounded-xl p-2 text-navy-900 hover:bg-ivory-100"
        onClick={() => setOpen((o) => !o)}
        aria-label="Notifications"
        aria-expanded={open}
      >
        <Bell size={20} />
        {unread > 0 && <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-gold-400" />}
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-80 rounded-2xl border border-line bg-white p-2 shadow-card">
          <p className="px-3 py-2 text-xs font-semibold uppercase tracking-wide text-muted">Recent analyses</p>
          {items.length === 0 && <p className="px-3 pb-3 text-sm text-muted">No recent activity.</p>}
          {items.map((s) => (
            <Link
              key={s.id}
              to={s.status === "running" ? `/analysis/${s.id}/monitor` : `/analysis/${s.id}/results`}
              onClick={() => setOpen(false)}
              className="flex items-center justify-between gap-2 rounded-xl px-3 py-2 hover:bg-ivory-50"
            >
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium text-navy-900">{s.title}</span>
                <span className="text-xs text-muted">{formatDate(s.created_at)}</span>
              </span>
              <StatusBadge status={s.status} />
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export function AppLayout() {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const staff = user?.role === "admin" || user?.role === "teacher";

  useEffect(() => setMobileOpen(false), [location.pathname]);

  const nav = (
    <nav className="flex flex-1 flex-col gap-1" aria-label="Main">
      {NAV.filter((n) => !n.staff || staff).map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          className={({ isActive }) =>
            cx(
              "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
              isActive ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white",
            )
          }
        >
          {({ isActive }) => (
            <>
              <Icon size={18} className={isActive ? "text-gold-400" : ""} aria-hidden />
              {label}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );

  const sidebar = (
    <div className="flex h-full flex-col gap-8 bg-navy-900 px-4 py-6">
      <div className="px-2">
        <Logo light />
      </div>
      {nav}
      <div className="rounded-2xl bg-white/5 p-4 text-xs text-slate-300">
        <p className="font-semibold text-white">Evidence, not verdicts</p>
        <p className="mt-1 leading-5">Scores show similarity. Final judgement always rests with a human reviewer.</p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-ivory-50">
      <aside className="fixed inset-y-0 left-0 hidden w-64 lg:block">{sidebar}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-navy-900/40" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64">{sidebar}</aside>
        </div>
      )}
      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-white/90 px-4 backdrop-blur sm:px-6">
          <button className="rounded-xl p-2 hover:bg-ivory-100 lg:hidden" onClick={() => setMobileOpen((o) => !o)} aria-label="Toggle menu">
            {mobileOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
          <div className="flex-1" />
          <Notifications />
          <div className="flex items-center gap-3 border-l border-line pl-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-50 text-sm font-semibold text-brand-700">
              {user?.full_name.slice(0, 1).toUpperCase()}
            </span>
            <div className="hidden text-sm sm:block">
              <p className="font-medium leading-tight text-navy-900">{user?.full_name}</p>
              <p className="text-xs capitalize text-muted">{user?.role}</p>
            </div>
            <button className="rounded-xl p-2 text-muted hover:bg-ivory-100 hover:text-rose-600" onClick={logout} aria-label="Sign out" title="Sign out">
              <LogOut size={18} />
            </button>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
