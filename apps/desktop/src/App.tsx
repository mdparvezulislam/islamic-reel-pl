import { useEffect } from "react";
import { X } from "lucide-react";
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
import { StorageSettingsPage } from "./pages/StorageSettingsPage";

function isEditableElement(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName.toLowerCase();
  return (
    tag === "input" ||
    tag === "textarea" ||
    tag === "select" ||
    target.isContentEditable
  );
}

export function App() {
  const {
    activeRoute,
    theme,
    lastActionNotice,
    setNotice,
    togglePlaying,
    undo,
    redo,
    forceSaveNotice,
    approveScript,
  } = useStudioStore();

  // Keep DOM attribute synchronized with store theme
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  // Global keyboard shortcuts
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      const key = e.key.toLowerCase();

      if (mod && key === "z" && !e.shiftKey) {
        if (!isEditableElement(e.target)) {
          e.preventDefault();
          undo();
        }
        return;
      }

      if (mod && key === "z" && e.shiftKey) {
        if (!isEditableElement(e.target)) {
          e.preventDefault();
          redo();
        }
        return;
      }

      if (mod && key === "s") {
        e.preventDefault();
        forceSaveNotice();
        return;
      }

      if (mod && e.key === "Enter") {
        e.preventDefault();
        approveScript();
        return;
      }

      if (e.code === "Space" && !mod && !isEditableElement(e.target)) {
        e.preventDefault();
        togglePlaying();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [undo, redo, forceSaveNotice, approveScript, togglePlaying]);

  return (
    <div className="min-h-screen flex bg-studio-bg text-studio-text">
      <Sidebar />

      <div className="flex-1 min-w-0 flex flex-col">
        <Header />

        <main className="flex-1 w-full max-w-[1360px] mx-auto p-3 sm:p-4 lg:p-6 space-y-4">
          {lastActionNotice && (
            <div
              role="status"
              aria-live="polite"
              className="flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-control border border-studio-border-strong bg-studio-accent-soft text-xs text-studio-accent"
            >
              <span className="min-w-0 font-medium">{lastActionNotice}</span>
              <button
                type="button"
                aria-label="Dismiss notification"
                onClick={() => setNotice(null)}
                className="p-1 rounded hover:bg-studio-surface/60 text-studio-accent shrink-0"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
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
          {activeRoute === "models" && <ModelManagerPage />}
          {activeRoute === "settings" && <StorageSettingsPage />}
        </main>
      </div>
    </div>
  );
}

export default App;
