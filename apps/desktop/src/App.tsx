import { Suspense, lazy, useEffect } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { useStudioStore } from "./stores/studioStore";
import { Sidebar } from "./components/Sidebar";
import { Header } from "./components/Header";

const DashboardPage = lazy(() => import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage })));
const BookLibraryPage = lazy(() => import("./pages/BookLibraryPage").then((m) => ({ default: m.BookLibraryPage })));
const HadithVaultPage = lazy(() => import("./pages/HadithVaultPage").then((m) => ({ default: m.HadithVaultPage })));
const DailyPlannerPage = lazy(() => import("./pages/DailyPlannerPage").then((m) => ({ default: m.DailyPlannerPage })));
const ScriptStudioPage = lazy(() => import("./pages/ScriptStudioPage").then((m) => ({ default: m.ScriptStudioPage })));
const VoiceStudioPage = lazy(() => import("./pages/VoiceStudioPage").then((m) => ({ default: m.VoiceStudioPage })));
const SceneStudioPage = lazy(() => import("./pages/SceneStudioPage").then((m) => ({ default: m.SceneStudioPage })));
const TimelineSubtitlesPage = lazy(() => import("./pages/TimelineSubtitlesPage").then((m) => ({ default: m.TimelineSubtitlesPage })));
const RenderQueuePage = lazy(() => import("./pages/RenderQueuePage").then((m) => ({ default: m.RenderQueuePage })));
const ModelManagerPage = lazy(() => import("./pages/ModelManagerPage").then((m) => ({ default: m.ModelManagerPage })));
const ConnectionsPage = lazy(() => import("./pages/ConnectionsPage").then((m) => ({ default: m.ConnectionsPage })));
const StorageSettingsPage = lazy(() => import("./pages/StorageSettingsPage").then((m) => ({ default: m.StorageSettingsPage })));

function isEditableElement(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName.toLowerCase();
  return tag === "input" || tag === "textarea" || tag === "select" || target.isContentEditable;
}

export function App() {
  const {
    activeRoute,
    theme,
    indexProgress,
    lastActionNotice,
    noticeTone,
    renderProgress,
    bgPublish,
    dismissBgPublish,
    setNotice,
    togglePlaying,
    undo,
    redo,
    forceSaveNotice,
    hydrateFromVault,
  } = useStudioStore();

  useEffect(() => {
    void hydrateFromVault();
  }, [hydrateFromVault]);

  // Auto-refresh live Vault while serial PDF indexer is actively running
  const hasRunningIndexer = indexProgress.some((j) => j.status === "RUNNING");
  useEffect(() => {
    if (!hasRunningIndexer) return;
    const t = window.setInterval(() => void hydrateFromVault(true), 4000);
    return () => window.clearInterval(t);
  }, [hasRunningIndexer, hydrateFromVault]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  // Auto-dismiss info/success floating toasts after 5.5s (errors stay until dismissed)
  useEffect(() => {
    if (!lastActionNotice || noticeTone === "error") return;
    const t = window.setTimeout(() => setNotice(null), 5500);
    return () => window.clearTimeout(t);
  }, [lastActionNotice, noticeTone, setNotice]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      const key = e.key.toLowerCase();
      if (mod && key === "z" && !e.shiftKey && !isEditableElement(e.target)) {
        e.preventDefault();
        undo();
        return;
      }
      if (mod && key === "z" && e.shiftKey && !isEditableElement(e.target)) {
        e.preventDefault();
        redo();
        return;
      }
      if (mod && key === "s") {
        e.preventDefault();
        forceSaveNotice();
        return;
      }
      if (e.code === "Space" && !mod && !isEditableElement(e.target)) {
        e.preventDefault();
        togglePlaying();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [undo, redo, forceSaveNotice, togglePlaying]);

  return (
    <div className="min-h-screen flex bg-studio-bg text-studio-text">
      <Sidebar />

      <div className="flex-1 min-w-0 flex flex-col">
        <Header />

        <main className="flex-1 w-full max-w-[1360px] mx-auto px-3 sm:px-5 lg:px-7 py-4 sm:py-5 space-y-5">
          {renderProgress && (renderProgress.active || renderProgress.pct === 100 || renderProgress.stage === "Failed") && (
            <section
              aria-live="polite"
              className={`p-3.5 rounded-card border space-y-2.5 ${
                renderProgress.stage === "Failed"
                  ? "border-studio-danger bg-studio-danger-soft"
                  : "border-studio-border-strong bg-studio-accent-soft"
              }`}
            >
              <div className="flex items-start justify-between gap-2 text-xs">
                <div className="min-w-0 space-y-0.5">
                  <div className={`font-semibold ${renderProgress.stage === "Failed" ? "text-studio-danger" : "text-studio-text"}`}>
                    {renderProgress.stage}{" "}
                    <span className="font-normal text-studio-muted">{renderProgress.detail}</span>
                  </div>
                  {(renderProgress.voice_model || (renderProgress.scenes_selected && renderProgress.scenes_selected.length > 0)) && (
                    <div className="flex flex-wrap gap-1.5 pt-0.5 text-[10px] font-mono text-studio-muted">
                      {renderProgress.voice_model && (
                        <span className="px-1.5 py-0.5 rounded bg-studio-surface border border-studio-border">
                          Voice: {renderProgress.voice_model}
                        </span>
                      )}
                      {renderProgress.scenes_selected && renderProgress.scenes_selected.length > 0 && (
                        <span className="px-1.5 py-0.5 rounded bg-studio-surface border border-studio-border">
                          Plates: {renderProgress.scenes_selected.length}
                        </span>
                      )}
                      {renderProgress.live_svgs_selected && renderProgress.live_svgs_selected.length > 0 && (
                        <span className="px-1.5 py-0.5 rounded bg-studio-surface border border-studio-border">
                          Live SVGs: {renderProgress.live_svgs_selected.length}
                        </span>
                      )}
                    </div>
                  )}
                </div>
                <span className="font-mono font-semibold tabular-nums text-studio-accent shrink-0">
                  {renderProgress.pct}% · {renderProgress.elapsed_sec.toFixed(0)}s
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-studio-surface overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    renderProgress.stage === "Failed" ? "bg-studio-danger" : "bg-studio-accent"
                  }`}
                  style={{ width: `${renderProgress.pct}%` }}
                />
              </div>
              {renderProgress.error_detail && (
                <div className="text-[11px] text-studio-danger bg-studio-surface/70 rounded-control px-2.5 py-1.5 border border-studio-danger/40 break-words">
                  {renderProgress.error_detail}
                </div>
              )}
              {renderProgress.steps && renderProgress.steps.length > 0 && (
                <ul className="max-h-32 overflow-y-auto space-y-1 pt-1 border-t border-studio-border/50 text-[11px]">
                  {renderProgress.steps.slice(-8).map((st, idx) => (
                    <li key={idx} className="flex items-start justify-between gap-2">
                      <span className="min-w-0 truncate">
                        <span className={`font-mono uppercase mr-1.5 text-[10px] font-semibold ${
                          st.status === "ok"
                            ? "text-studio-verified"
                            : st.status === "error"
                              ? "text-studio-danger"
                              : st.status === "warn"
                                ? "text-amber-600"
                                : "text-studio-accent"
                        }`}>
                          [{st.status}]
                        </span>
                        <span className="font-medium text-studio-text">{st.stage}:</span>{" "}
                        <span className="text-studio-muted">{st.detail}</span>
                      </span>
                      <span className="font-mono text-[10px] text-studio-muted shrink-0">
                        {st.elapsed_sec.toFixed(1)}s
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}

          <Suspense fallback={<div className="p-6 text-xs text-studio-muted">Loading studio module…</div>}>
            {activeRoute === "dashboard" && <DashboardPage />}
            {activeRoute === "books" && <BookLibraryPage />}
            {activeRoute === "vault" && <HadithVaultPage />}
            {activeRoute === "planner" && <DailyPlannerPage />}
            {activeRoute === "script_review" && <ScriptStudioPage />}
            {activeRoute === "voice" && <VoiceStudioPage />}
            {activeRoute === "scene_studio" && <SceneStudioPage />}
            {activeRoute === "timeline" && <TimelineSubtitlesPage />}
            {activeRoute === "queue" && <RenderQueuePage />}
            {activeRoute === "connections" && <ConnectionsPage />}
            {activeRoute === "models" && <ModelManagerPage />}
            {activeRoute === "settings" && <StorageSettingsPage />}
          </Suspense>
        </main>
      </div>

      {/* Minimal Floating Background Publish Pill — never blocks work */}
      {bgPublish && (
        <div
          role="status"
          aria-live="polite"
          className={`fixed bottom-4 left-4 z-50 w-[min(360px,calc(100vw-2rem))] rounded-card border shadow-studio-pop px-3.5 py-2.5 text-xs space-y-1.5 ${
            bgPublish.active
              ? "bg-studio-surface border-studio-accent"
              : bgPublish.ok
                ? "bg-studio-surface border-studio-verified"
                : "bg-studio-danger-soft border-studio-danger"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold text-studio-text truncate">
              {bgPublish.stage} · <span className="font-mono text-[11px]">{bgPublish.job_id}</span>
            </span>
            <div className="flex items-center gap-2 shrink-0">
              <span className="font-mono text-[11px] tabular-nums text-studio-accent">
                {bgPublish.pct}% · {bgPublish.elapsed_sec.toFixed(0)}s
              </span>
              {!bgPublish.active && (
                <button
                  type="button"
                  aria-label="Dismiss publish status"
                  onClick={dismissBgPublish}
                  className="p-0.5 rounded hover:bg-studio-elevated text-studio-muted"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>
          <div className="h-1 w-full rounded-full bg-studio-elevated overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                bgPublish.ok === false ? "bg-studio-danger" : bgPublish.ok ? "bg-studio-verified" : "bg-studio-accent"
              }`}
              style={{ width: `${Math.max(5, bgPublish.pct)}%` }}
            />
          </div>
          <p className="text-[11px] text-studio-muted truncate">{bgPublish.detail}</p>
          {!bgPublish.active && bgPublish.results.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {bgPublish.results.map((r, i) =>
                r.url ? (
                  <a
                    key={i}
                    href={r.url}
                    target="_blank"
                    rel="noreferrer"
                    className="px-1.5 py-0.5 rounded bg-studio-verified-soft text-studio-verified font-mono text-[10px] hover:underline"
                  >
                    {r.platform.toUpperCase()} ↗
                  </a>
                ) : (
                  <span
                    key={i}
                    title={r.error || r.status}
                    className={`px-1.5 py-0.5 rounded font-mono text-[10px] ${
                      r.status === "published" || r.status === "draft_ready"
                        ? "bg-studio-verified-soft text-studio-verified"
                        : "bg-studio-surface text-studio-danger border border-studio-danger/40"
                    }`}
                  >
                    {r.platform.toUpperCase()}: {r.status}
                  </span>
                )
              )}
            </div>
          )}
        </div>
      )}

      {/* Floating bottom-right toast — never shifts page layout */}
      {lastActionNotice && (
        <div
          role={noticeTone === "error" ? "alert" : "status"}
          aria-live="polite"
          className={`fixed bottom-4 right-4 z-50 max-w-[min(420px,calc(100vw-2rem))] flex items-start gap-2.5 px-3.5 py-2.5 rounded-card border shadow-studio-pop text-xs ${
            noticeTone === "error"
              ? "bg-studio-danger-soft border-studio-danger text-studio-danger"
              : noticeTone === "success"
                ? "bg-studio-surface border-studio-verified text-studio-text"
                : "bg-studio-surface border-studio-border-strong text-studio-text"
          }`}
        >
          {noticeTone === "error" ? (
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-studio-danger" />
          ) : noticeTone === "success" ? (
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-studio-verified" />
          ) : (
            <Info className="w-4 h-4 shrink-0 mt-0.5 text-studio-accent" />
          )}
          <span className="min-w-0 max-h-[120px] overflow-y-auto break-words leading-snug pt-0.5">
            {lastActionNotice
              .replace(/\r/g, " ")
              .split("\n")
              .filter((ln) => !ln.includes("Sampling:") && !ln.includes("it/s]"))
              .join(" ")
              .trim()
              .slice(0, 280) || "Action failed — check terminal logs for details."}
          </span>
          <button
            type="button"
            aria-label="Dismiss notification"
            onClick={() => setNotice(null)}
            className="p-0.5 rounded hover:bg-studio-elevated text-studio-muted shrink-0"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}
    </div>
  );
}

export default App;
