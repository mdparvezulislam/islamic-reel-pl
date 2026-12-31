import React from "react";
import {
  Activity,
  BookOpen,
  CalendarCheck2,
  Clapperboard,
  Cpu,
  Database,
  FileText,
  Film,
  LayoutDashboard,
  Link2,
  Mic,
  Settings as SettingsIcon,
  Sparkles,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { NAV_GROUP_LABELS, NAV_LABELS, UI_COPY, type StudioRoute } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { formatBytes } from "./StudioUi";

interface NavDef {
  id: StudioRoute;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_GROUPS: Array<{ key: "studio" | "production" | "system"; items: NavDef[] }> = [
  {
    key: "studio",
    items: [
      { id: "dashboard", icon: LayoutDashboard },
      { id: "vault", icon: Database },
      { id: "books", icon: BookOpen },
      { id: "planner", icon: CalendarCheck2 },
    ],
  },
  {
    key: "production",
    items: [
      { id: "script_review", icon: FileText },
      { id: "voice", icon: Mic },
      { id: "scene_studio", icon: Sparkles },
      { id: "timeline", icon: Clapperboard },
      { id: "queue", icon: Film },
    ],
  },
  {
    key: "system",
    items: [
      { id: "connections", icon: Link2 },
      { id: "models", icon: Cpu },
      { id: "settings", icon: SettingsIcon },
    ],
  },
];

export function Sidebar() {
  const {
    activeRoute,
    mobileNavOpen,
    metrics,
    settings,
    hadiths,
    vaultExports,
    isLiveVault,
    setActiveRoute,
    setMobileNavOpen,
    cleanCacheNow,
    freeAiRamNow,
  } = useStudioStore();

  const copy = UI_COPY[settings.locale];
  const labels = NAV_LABELS[settings.locale];
  const groups = NAV_GROUP_LABELS[settings.locale];
  const ramPct = Math.min(100, Math.round(metrics.ram_pressure_pct || 0));
  const ramBarColor =
    ramPct > 82
      ? "bg-studio-danger"
      : ramPct > 68
        ? "bg-studio-warning"
        : "bg-studio-verified";

  const rawHadithsCount = isLiveVault
    ? hadiths.filter((h) => h.verification_status !== "LOCKED").length
    : 0;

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
        className={`fixed inset-y-0 left-0 z-40 w-[240px] max-w-[85vw] flex flex-col border-r border-studio-border bg-studio-surface transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 lg:shrink-0 ${
          mobileNavOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand Identity */}
        <div className="flex items-center justify-between gap-2 px-4 h-[56px] border-b border-studio-border shrink-0">
          <button
            type="button"
            onClick={() => setActiveRoute("dashboard")}
            className="flex items-center gap-2.5 min-w-0 text-left"
          >
            <span
              aria-hidden="true"
              className="w-7 h-7 rounded-[7px] bg-studio-accent text-studio-accent-ink flex items-center justify-center shrink-0"
            >
              <svg viewBox="0 0 24 24" className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="1.9">
                <path d="M12 3L14.6 9.4L21 12L14.6 14.6L12 21L9.4 14.6L3 12L9.4 9.4L12 3Z" />
                <circle cx="12" cy="12" r="2" fill="currentColor" />
              </svg>
            </span>
            <div className="min-w-0 leading-tight">
              <p
                className={`text-[13.5px] font-semibold tracking-tight text-studio-text truncate ${
                  settings.locale === "bn" ? "font-bangla" : ""
                }`}
              >
                {copy.brandTitle}
              </p>
              <p className="text-[11px] text-studio-subtle truncate">{copy.brandSub}</p>
            </div>
          </button>
          <button
            type="button"
            aria-label={copy.closeMenu}
            onClick={() => setMobileNavOpen(false)}
            className="lg:hidden min-w-[36px] min-h-[36px] flex items-center justify-center rounded-control text-studio-muted hover:text-studio-text hover:bg-studio-elevated"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Grouped Navigation — ALL 11 Pages Reachable */}
        <nav
          aria-label="Studio Modules"
          className="studio-scroll flex-1 overflow-y-auto px-2.5 py-3 space-y-4"
        >
          {NAV_GROUPS.map((group) => (
            <div key={group.key} className="space-y-0.5">
              <p
                className={`px-2.5 pb-1 text-[11px] font-medium text-studio-subtle ${
                  settings.locale === "bn" ? "font-bangla" : ""
                }`}
              >
                {groups[group.key]}
              </p>
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = activeRoute === item.id;
                const badgeCount =
                  item.id === "vault" && rawHadithsCount > 0
                    ? rawHadithsCount
                    : item.id === "queue" && vaultExports.length > 0
                      ? vaultExports.length
                      : null;

                return (
                  <button
                    key={item.id}
                    type="button"
                    aria-current={active ? "page" : undefined}
                    onClick={() => setActiveRoute(item.id)}
                    className={`w-full flex items-center justify-between gap-2 px-2.5 py-2 lg:py-[7px] rounded-control text-[13px] transition-colors text-left ${
                      settings.locale === "bn" ? "font-bangla" : ""
                    } ${
                      active
                        ? "bg-studio-elevated text-studio-text font-semibold"
                        : "text-studio-muted hover:text-studio-text hover:bg-studio-elevated font-normal"
                    }`}
                  >
                    <span className="flex items-center gap-2.5 min-w-0">
                      <Icon
                        className={`w-4 h-4 shrink-0 ${
                          active ? "text-studio-accent" : "text-studio-subtle"
                        }`}
                      />
                      <span className="truncate">{labels[item.id]}</span>
                    </span>
                    {badgeCount !== null && (
                      <span
                        title={
                          item.id === "vault"
                            ? `${badgeCount} pending verification`
                            : `${badgeCount} rendered export(s)`
                        }
                        className={`text-[11px] font-mono tabular-nums px-1.5 py-0.2 rounded-full ${
                          item.id === "vault"
                            ? "bg-studio-warning-soft text-studio-warning"
                            : "bg-studio-surface text-studio-muted"
                        }`}
                      >
                        {badgeCount}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>

        {/* Pinned Bottom M1 RAM & Cache Control */}
        <section
          aria-label="Live RAM and Storage Monitor"
          className="shrink-0 p-3 border-t border-studio-border bg-studio-bg space-y-2"
        >
          <div className="flex items-center justify-between text-[11px] gap-2">
            <span className="flex items-center gap-1.5 text-studio-muted font-medium truncate">
              <Activity className="w-3.5 h-3.5 text-studio-accent shrink-0" />
              <span>{copy.ramLabel}</span>
            </span>
            <span className="font-mono tabular-nums text-studio-text font-semibold shrink-0">
              {ramPct}% · {(metrics.ram_used_mb / 1024).toFixed(1)}G
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-studio-border overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${ramBarColor}`}
              style={{ width: `${ramPct}%` }}
            />
          </div>
          <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-studio-subtle">
            <span>
              {copy.cacheLabel}: {formatBytes(metrics.cache_size_bytes)}
            </span>
            <span className={metrics.ollama_loaded ? "text-studio-warning" : "text-studio-verified"}>
              {metrics.ollama_loaded ? "AI in RAM" : "AI idle"}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-1.5 pt-0.5">
            <button
              type="button"
              onClick={() => void cleanCacheNow()}
              className="flex items-center justify-center gap-1 px-2 py-2 lg:py-1.5 rounded-control text-[11px] font-medium border border-studio-border bg-studio-surface text-studio-muted hover:text-studio-text hover:border-studio-border-strong transition-colors"
            >
              <Trash2 className="w-3 h-3 shrink-0" />
              <span>{copy.cleanCache}</span>
            </button>
            <button
              type="button"
              onClick={() => void freeAiRamNow()}
              className="flex items-center justify-center gap-1 px-2 py-2 lg:py-1.5 rounded-control text-[11px] font-medium border border-studio-border bg-studio-surface text-studio-muted hover:text-studio-text hover:border-studio-border-strong transition-colors"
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
