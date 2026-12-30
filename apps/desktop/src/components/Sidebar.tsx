import React from "react";
import {
  Activity,
  BookOpen,
  Boxes,
  CalendarClock,
  Clapperboard,
  Cpu,
  Database,
  FileCheck2,
  LayoutDashboard,
  ListVideo,
  Mic,
  Settings as SettingsIcon,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { NAV_LABELS, UI_COPY, type StudioRoute } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { formatBytes } from "./StudioUi";

export const NAV_ITEMS: Array<{
  id: StudioRoute;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "dashboard", icon: LayoutDashboard },
  { id: "books", icon: BookOpen },
  { id: "vault", icon: Database },
  { id: "planner", icon: CalendarClock },
  { id: "script_review", icon: FileCheck2 },
  { id: "voice", icon: Mic },
  { id: "scene_studio", icon: Boxes },
  { id: "timeline", icon: Clapperboard },
  { id: "queue", icon: ListVideo },
  { id: "models", icon: Cpu },
  { id: "settings", icon: SettingsIcon },
];

export function Sidebar() {
  const {
    activeRoute,
    mobileNavOpen,
    metrics,
    settings,
    setActiveRoute,
    setMobileNavOpen,
    cleanCachePlaceholder,
    freeAiRamPlaceholder,
  } = useStudioStore();

  const copy = UI_COPY[settings.locale];
  const labels = NAV_LABELS[settings.locale];
  const ramPct = Math.min(100, Math.round(metrics.ram_pressure_pct));
  const ramBarColor =
    ramPct > 80
      ? "bg-studio-danger"
      : ramPct > 65
        ? "bg-studio-warning"
        : "bg-studio-verified";

  return (
    <>
      {mobileNavOpen && (
        <button
          type="button"
          aria-label={copy.closeMenu}
          onClick={() => setMobileNavOpen(false)}
          className="fixed inset-0 z-30 lg:hidden"
          style={{ backgroundColor: "var(--studio-backdrop)" }}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[256px] max-w-[85vw] flex flex-col border-r border-studio-border bg-studio-surface transition-transform duration-200 lg:static lg:translate-x-0 lg:shrink-0 ${
          mobileNavOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between gap-2 px-4 py-4 border-b border-studio-border">
          <div className="flex items-center gap-2.5 min-w-0">
            <span
              aria-hidden="true"
              className="w-8 h-8 rounded-control bg-studio-accent-soft border border-studio-border-strong flex items-center justify-center shrink-0"
            >
              <svg
                viewBox="0 0 24 24"
                className="w-4 h-4 text-studio-accent"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M12 3L14.8 9.2L21 12L14.8 14.8L12 21L9.2 14.8L3 12L9.2 9.2L12 3Z" />
                <circle cx="12" cy="12" r="2.2" fill="currentColor" />
              </svg>
            </span>
            <div className="min-w-0">
              <p
                className={`text-[13.5px] font-semibold tracking-tight text-studio-text truncate ${
                  settings.locale === "bn" ? "font-bangla" : ""
                }`}
              >
                {copy.brandTitle}
              </p>
              <p className="text-[11px] font-mono text-studio-accent truncate">
                {copy.brandSub}
              </p>
            </div>
          </div>
          <button
            type="button"
            aria-label={copy.closeMenu}
            onClick={() => setMobileNavOpen(false)}
            className="lg:hidden min-w-[36px] min-h-[36px] flex items-center justify-center rounded-control text-studio-muted hover:text-studio-text hover:bg-studio-elevated"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav
          aria-label="Studio Modules"
          className="studio-scroll flex-1 overflow-y-auto px-2.5 py-3 space-y-0.5"
        >
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeRoute === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => setActiveRoute(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2.5 lg:py-2 rounded-control text-[13px] transition-colors text-left ${
                  settings.locale === "bn" ? "font-bangla" : ""
                } ${
                  active
                    ? "bg-studio-accent-soft text-studio-accent font-semibold border border-studio-border-strong"
                    : "text-studio-muted hover:text-studio-text hover:bg-studio-elevated border border-transparent"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{labels[item.id]}</span>
              </button>
            );
          })}
        </nav>

        <section
          aria-label="Live RAM and Storage Janitor"
          className="m-2.5 p-3 rounded-card border border-studio-border bg-studio-elevated space-y-2.5"
        >
          <div className="flex items-center justify-between text-xs gap-2">
            <span className="flex items-center gap-1.5 text-studio-muted font-medium truncate">
              <Activity className="w-3.5 h-3.5 text-studio-accent shrink-0" />
              <span className="truncate">{copy.ramLabel}</span>
            </span>
            <span className="font-mono tabular-nums text-studio-text font-semibold shrink-0">
              {ramPct}%
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-studio-surface border border-studio-border overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${ramBarColor}`}
              style={{ width: `${ramPct}%` }}
            />
          </div>
          <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-studio-subtle gap-2">
            <span>
              {(metrics.ram_used_mb / 1024).toFixed(1)}/{(metrics.ram_total_mb / 1024).toFixed(0)} GB
            </span>
            <span className="truncate">
              {copy.cacheLabel}: {formatBytes(metrics.cache_size_bytes)}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-1.5 pt-0.5">
            <button
              type="button"
              onClick={cleanCachePlaceholder}
              className="flex items-center justify-center gap-1 px-2 py-2 lg:py-1.5 rounded-control text-[11px] font-medium border border-studio-border hover:border-studio-border-strong bg-studio-surface text-studio-muted hover:text-studio-text transition-colors"
            >
              <Trash2 className="w-3 h-3 shrink-0" />
              <span>{copy.cleanCache}</span>
            </button>
            <button
              type="button"
              onClick={freeAiRamPlaceholder}
              className="flex items-center justify-center gap-1 px-2 py-2 lg:py-1.5 rounded-control text-[11px] font-medium border border-studio-border hover:border-studio-border-strong bg-studio-surface text-studio-muted hover:text-studio-text transition-colors"
            >
              <Zap className="w-3 h-3 shrink-0" />
              <span>{copy.freeRam}</span>
            </button>
          </div>
        </section>
      </aside>
    </>
  );
}
