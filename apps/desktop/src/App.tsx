import { useEffect } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { useStudioStore } from "./stores/studioStore";
import { Sidebar } from "./components/Sidebar";
import { Header } from "./components/Header";
import { DashboardPage } from "./pages/DashboardPage";
import { BookLibraryPage } from "./pages/BookLibraryPage";
import { HadithVaultPage } from "./pages/HadithVaultPage";
import { DailyPlannerPage } from "./pages/DailyPlannerPage";
import { ScriptStudioPage } from "./pages/ScriptStudioPage";
import { VoiceStudioPage } from "./pages/VoiceStudioPage";
import { SceneStudioPage } from "./pages/SceneStudioPage";
import { TimelineSubtitlesPage } from "./pages/TimelineSubtitlesPage";
import { RenderQueuePage } from "./pages/RenderQueuePage";
import { ModelManagerPage } from "./pages/ModelManagerPage";
import { ConnectionsPage } from "./pages/ConnectionsPage";
import { StorageSettingsPage } from "./pages/StorageSettingsPage";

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
          {renderProgress && (renderProgress.active || renderProgress.pct === 100) && (
            <section
              aria-live="polite"
              className="p-3.5 rounded-card border border-studio-border-strong bg-studio-accent-soft space-y-2"
            >
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-semibold text-studio-text truncate">
                  {renderProgress.stage}{" "}
                  <span className="font-normal text-studio-muted">{renderProgress.detail}</span>
                </span>
                <span className="font-mono font-semibold tabular-nums text-studio-accent shrink-0">
                  {renderProgress.pct}% · {renderProgress.elapsed_sec.toFixed(0)}s
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-studio-surface overflow-hidden">
                <div
                  className="h-full rounded-full bg-studio-accent transition-all duration-300"
                  style={{ width: `${renderProgress.pct}%` }}
                />
              </div>
            </section>
          )}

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
        </main>
      </div>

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
