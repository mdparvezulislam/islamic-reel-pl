import React from "react";
import {
  Activity,
  BookOpen,
  Boxes,
  Clapperboard,
  Cpu,
  Database,
  FileCheck2,
  HardDrive,
  LayoutDashboard,
  ListVideo,
  Menu,
  Mic,
  Settings as SettingsIcon,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { SCENE_PRESET_LIST } from "@islamic-reel-pl/scene-library";
import { VISUAL_DNA_MOODS } from "@islamic-reel-pl/three-vfx-engine";
import { DEFAULT_PRONUNCIATION_LEXICON } from "@islamic-reel-pl/audio-dictionary";
import { useStudioStore, type StudioRoute } from "./stores/studioStore";

const NAV_ITEMS: Array<{ id: StudioRoute; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "books", label: "Book Library", icon: BookOpen },
  { id: "vault", label: "Hadith Vault", icon: Database },
  { id: "script_review", label: "Script Review", icon: FileCheck2 },
  { id: "voice", label: "Voice Studio", icon: Mic },
  { id: "scene_studio", label: "3D Scene Studio", icon: Boxes },
  { id: "vfx", label: "VFX Library", icon: Sparkles },
  { id: "timeline", label: "Timeline & QA", icon: Clapperboard },
  { id: "queue", label: "Render Queue", icon: ListVideo },
  { id: "models", label: "Model Manager", icon: Cpu },
  { id: "storage", label: "Storage & RAM", icon: HardDrive },
  { id: "settings", label: "Settings", icon: SettingsIcon },
];

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function App() {
  const {
    activeRoute,
    mobileNavOpen,
    metrics,
    models,
    settings,
    lastActionNotice,
    setActiveRoute,
    setMobileNavOpen,
    updateSettings,
    cleanCachePlaceholder,
    freeAiRamPlaceholder,
    toggleModelPlaceholder,
  } = useStudioStore();

  const ramPct = Math.min(100, Math.round(metrics.ram_pressure_pct));
  const ramTone = ramPct > 80 ? "bg-studio-danger" : ramPct > 65 ? "bg-studio-warning" : "bg-studio-verified";

  return (
    <div className="min-h-screen flex bg-studio-bg text-studio-text">
      {/* Mobile Sidebar Backdrop */}
      {mobileNavOpen && (
        <button
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setMobileNavOpen(false)}
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
        />
      )}

      {/* Left Sidebar Navigation */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[244px] flex flex-col border-r border-studio-border bg-studio-surface transition-transform lg:static lg:translate-x-0 ${
          mobileNavOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between px-4 py-4 border-b border-studio-border">
          <div>
            <p className="text-sm font-semibold tracking-tight text-studio-text">Hadith Motion Studio</p>
            <p className="text-[11px] font-mono text-studio-accent">islamic-reel-pl · M1 Local</p>
          </div>
          <button
            type="button"
            aria-label="Close sidebar"
            onClick={() => setMobileNavOpen(false)}
            className="lg:hidden p-1.5 rounded-md text-studio-muted hover:text-studio-text hover:bg-studio-elevated"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav aria-label="Studio Modules" className="flex-1 overflow-y-auto px-2 py-3 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeRoute === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveRoute(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-sm transition-colors text-left ${
                  active
                    ? "bg-studio-accent-soft text-studio-accent font-medium border border-studio-accent/30"
                    : "text-studio-muted hover:text-studio-text hover:bg-studio-elevated border border-transparent"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Live RAM & Storage Janitor Widget */}
        <section
          aria-label="Live RAM and Storage Janitor"
          className="m-2 p-3 rounded-lg border border-studio-border bg-studio-elevated space-y-2.5"
        >
          <div className="flex items-center justify-between text-xs">
            <span className="flex items-center gap-1.5 text-studio-muted font-medium">
              <Activity className="w-3.5 h-3.5 text-studio-accent" />
              M1 Unified RAM
            </span>
            <span className="font-mono tabular-nums text-studio-text">{ramPct}%</span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-studio-bg overflow-hidden">
            <div className={`h-full ${ramTone}`} style={{ width: `${ramPct}%` }} />
          </div>
          <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-studio-subtle">
            <span>{(metrics.ram_used_mb / 1024).toFixed(1)} / {(metrics.ram_total_mb / 1024).toFixed(0)} GB</span>
            <span>Cache: {formatBytes(metrics.cache_size_bytes)}</span>
          </div>
          <div className="grid grid-cols-2 gap-1.5 pt-1">
            <button
              type="button"
              onClick={cleanCachePlaceholder}
              className="flex items-center justify-center gap-1 px-2 py-1.5 rounded text-[11px] font-medium border border-studio-border hover:border-studio-border-strong bg-studio-surface text-studio-muted hover:text-studio-text"
            >
              <Trash2 className="w-3 h-3" />
              Clean
            </button>
            <button
              type="button"
              onClick={freeAiRamPlaceholder}
              className="flex items-center justify-center gap-1 px-2 py-1.5 rounded text-[11px] font-medium border border-studio-border hover:border-studio-border-strong bg-studio-surface text-studio-muted hover:text-studio-text"
            >
              <Zap className="w-3 h-3" />
              Free RAM
            </button>
          </div>
        </section>
      </aside>

      {/* Main Content Workspace */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="flex items-center justify-between gap-3 px-4 lg:px-6 py-3.5 border-b border-studio-border bg-studio-surface">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileNavOpen(true)}
              className="lg:hidden p-2 rounded-md border border-studio-border text-studio-muted hover:text-studio-text"
            >
              <Menu className="w-4 h-4" />
            </button>
            <h1 className="text-base font-semibold tracking-tight truncate">
              {NAV_ITEMS.find((n) => n.id === activeRoute)?.label}
            </h1>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border border-studio-verified/40 bg-studio-verified/10 text-studio-verified">
              <ShieldCheck className="w-3.5 h-3.5" />
              Phase 1 Shell Ready
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-6xl w-full space-y-6">
          {lastActionNotice && (
            <div
              role="status"
              aria-live="polite"
              className="px-3.5 py-2.5 rounded-md border border-studio-accent/40 bg-studio-accent-soft text-xs text-studio-accent"
            >
              {lastActionNotice}
            </div>
          )}

          {activeRoute === "dashboard" && (
            <div className="space-y-6">
              <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                  <p className="text-xs text-studio-muted">Hardware Target</p>
                  <p className="mt-1 text-lg font-semibold tabular-nums">Mac Mini M1</p>
                  <p className="mt-0.5 text-[11px] font-mono text-studio-subtle">8 GB Unified · Metal</p>
                </div>
                <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                  <p className="text-xs text-studio-muted">Heavy-Job Mutex</p>
                  <p className="mt-1 text-lg font-semibold text-studio-verified">Idle</p>
                  <p className="mt-0.5 text-[11px] font-mono text-studio-subtle">Ollama keep_alive: 0s</p>
                </div>
                <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                  <p className="text-xs text-studio-muted">Contract Schemas</p>
                  <p className="mt-1 text-lg font-semibold tabular-nums">8 Locked</p>
                  <p className="mt-0.5 text-[11px] font-mono text-studio-subtle">Zod + TS + Rust manifest</p>
                </div>
                <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                  <p className="text-xs text-studio-muted">Protected Vault</p>
                  <p className="mt-1 font-semibold truncate font-mono text-xs">Application Support/...</p>
                  <p className="mt-0.5 text-[11px] text-studio-subtle">Cache excluded from Time Machine</p>
                </div>
              </section>

              <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="p-5 rounded-lg border border-studio-border bg-studio-surface space-y-3">
                  <h2 className="text-sm font-semibold text-studio-text">Approved Symbolic 3D Scene Registry</h2>
                  <ul className="space-y-2">
                    {SCENE_PRESET_LIST.map((scene) => (
                      <li
                        key={scene.id}
                        className="flex items-center justify-between gap-3 px-3 py-2 rounded-md border border-studio-border bg-studio-elevated"
                      >
                        <div className="min-w-0">
                          <p className="text-sm font-medium">{scene.title_en}</p>
                          <p className="text-xs font-bangla text-studio-muted truncate">{scene.title_bn}</p>
                        </div>
                        <span className="text-[11px] font-mono text-studio-subtle shrink-0">
                          {(scene.estimated_triangles / 1000).toFixed(0)}k tris
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="p-5 rounded-lg border border-studio-border bg-studio-surface space-y-3">
                  <h2 className="text-sm font-semibold text-studio-text">Visual DNA Moods (Auto-Rotation)</h2>
                  <div className="space-y-2.5">
                    {Object.values(VISUAL_DNA_MOODS).map((mood) => (
                      <div
                        key={mood.id}
                        className="flex items-center justify-between gap-3 p-3 rounded-md border border-studio-border bg-studio-elevated"
                      >
                        <div>
                          <p className="text-xs font-mono text-studio-accent">{mood.id}</p>
                          <p className="text-sm font-bangla text-studio-text mt-0.5">{mood.label_bn}</p>
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          <span className="w-5 h-5 rounded border border-studio-border" style={{ backgroundColor: mood.skyZenith }} />
                          <span className="w-5 h-5 rounded border border-studio-border" style={{ backgroundColor: mood.horizonWash }} />
                          <span className="w-5 h-5 rounded border border-studio-border" style={{ backgroundColor: mood.keyLight }} />
                        </div>
                      </div>
                    ))}
                  </div>
                  <p className="text-xs text-studio-subtle pt-1">
                    Loaded Arabic-Bangla lexicon entries: <strong className="font-mono text-studio-text">{DEFAULT_PRONUNCIATION_LEXICON.length}</strong>
                  </p>
                </div>
              </section>
            </div>
          )}

          {activeRoute === "models" && (
            <section className="space-y-4">
              <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                <h2 className="text-sm font-semibold">Isolated Local Model Manager</h2>
                <p className="text-xs text-studio-muted mt-1">
                  Setup never blindly downloads 10–15 GB. Install or delete each essential local model strictly on-demand.
                </p>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {models.map((model) => (
                  <article
                    key={model.id}
                    className="p-4 rounded-lg border border-studio-border bg-studio-surface flex flex-col justify-between gap-4"
                  >
                    <div className="space-y-1.5">
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="text-sm font-semibold">{model.display_name}</h3>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-mono border shrink-0 ${
                            model.installed
                              ? "border-studio-verified/40 bg-studio-verified/10 text-studio-verified"
                              : "border-studio-border text-studio-subtle"
                          }`}
                        >
                          {model.installed ? "READY" : "NOT INSTALLED"}
                        </span>
                      </div>
                      <p className="text-xs text-studio-muted">{model.purpose}</p>
                      <p className="text-[11px] font-mono text-studio-subtle">
                        ~{model.disk_estimate_gb.toFixed(1)} GB · {model.runtime} · License: {model.license}
                      </p>
                      <p className="text-[10px] font-mono text-studio-subtle truncate">
                        SHA-256: {model.sha256}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleModelPlaceholder(model.id)}
                      className="w-full py-2 px-3 rounded-md text-xs font-medium border border-studio-border hover:border-studio-accent/60 bg-studio-elevated hover:text-studio-accent transition-colors"
                    >
                      {model.installed ? "Remove Model (Stub)" : "Queue Download (Stub)"}
                    </button>
                  </article>
                ))}
              </div>
            </section>
          )}

          {activeRoute === "storage" && (
            <section className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                  <p className="text-xs text-studio-muted">Tier 2 Rolling Cache</p>
                  <p className="mt-1 text-xl font-semibold font-mono tabular-nums">{formatBytes(metrics.cache_size_bytes)}</p>
                  <p className="text-[11px] text-studio-subtle mt-1">Cap: 2.00 GB / 7-day LRU</p>
                </div>
                <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                  <p className="text-xs text-studio-muted">Tier 3 Protected Vault</p>
                  <p className="mt-1 text-xl font-semibold font-mono tabular-nums">{formatBytes(metrics.vault_size_bytes)}</p>
                  <p className="text-[11px] text-studio-verified mt-1">Never auto-deleted</p>
                </div>
                <div className="p-4 rounded-lg border border-studio-border bg-studio-surface">
                  <p className="text-xs text-studio-muted">Shared Library</p>
                  <p className="mt-1 text-xl font-semibold font-mono tabular-nums">{formatBytes(metrics.library_size_bytes)}</p>
                  <p className="text-[11px] text-studio-subtle mt-1">HDRIs, GLBs, Ambience, Models</p>
                </div>
              </div>
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={cleanCachePlaceholder}
                  className="px-4 py-2 rounded-md text-xs font-medium bg-studio-accent text-studio-bg hover:bg-studio-accent-hover"
                >
                  Clean Cache Now
                </button>
                <button
                  type="button"
                  onClick={freeAiRamPlaceholder}
                  className="px-4 py-2 rounded-md text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated"
                >
                  Free AI RAM (keep_alive=0s)
                </button>
              </div>
            </section>
          )}

          {activeRoute === "settings" && (
            <form
              className="p-5 rounded-lg border border-studio-border bg-studio-surface space-y-5 max-w-2xl"
              onSubmit={(e) => {
                e.preventDefault();
                updateSettings({});
              }}
            >
              <div className="space-y-1.5">
                <label htmlFor="gemini-key" className="block text-xs font-medium text-studio-muted">
                  GEMINI_API_KEY (Primary Cloud Brain & Native TTS)
                </label>
                <input
                  id="gemini-key"
                  type="password"
                  value={settings.geminiApiKey}
                  onChange={(e) => updateSettings({ geminiApiKey: e.target.value })}
                  placeholder="AIza..."
                  className="w-full px-3 py-2 rounded-md text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="data-dir" className="block text-xs font-medium text-studio-muted">
                  HADITH_DATA_DIR (Local Vault or External SSD Path)
                </label>
                <input
                  id="data-dir"
                  type="text"
                  value={settings.dataDir}
                  onChange={(e) => updateSettings({ dataDir: e.target.value })}
                  className="w-full px-3 py-2 rounded-md text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label htmlFor="ollama-url" className="block text-xs font-medium text-studio-muted">
                    Ollama Base URL
                  </label>
                  <input
                    id="ollama-url"
                    type="url"
                    value={settings.ollamaBaseUrl}
                    onChange={(e) => updateSettings({ ollamaBaseUrl: e.target.value })}
                    className="w-full px-3 py-2 rounded-md text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="publisher-mode" className="block text-xs font-medium text-studio-muted">
                    Publisher Bridge Mode
                  </label>
                  <select
                    id="publisher-mode"
                    value={settings.publisherMode}
                    onChange={(e) =>
                      updateSettings({ publisherMode: e.target.value as "webhook" | "cli" | "manual" })
                    }
                    className="w-full px-3 py-2 rounded-md text-sm bg-studio-bg border border-studio-border text-studio-text"
                  >
                    <option value="webhook">Local HTTP Webhook</option>
                    <option value="cli">CLI Command</option>
                    <option value="manual">Manual Outbox</option>
                  </select>
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="webhook-url" className="block text-xs font-medium text-studio-muted">
                  PUBLISHER_WEBHOOK_URL
                </label>
                <input
                  id="webhook-url"
                  type="url"
                  value={settings.publisherWebhookUrl}
                  onChange={(e) => updateSettings({ publisherWebhookUrl: e.target.value })}
                  className="w-full px-3 py-2 rounded-md text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>

              <div className="space-y-1.5">
                <label htmlFor="telegram-token" className="block text-xs font-medium text-studio-muted">
                  TELEGRAM_BOT_TOKEN (Optional 1-Tap Mobile Approval)
                </label>
                <input
                  id="telegram-token"
                  type="password"
                  value={settings.telegramBotToken}
                  onChange={(e) => updateSettings({ telegramBotToken: e.target.value })}
                  placeholder="Optional"
                  className="w-full px-3 py-2 rounded-md text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>

              <button
                type="submit"
                className="px-4 py-2 rounded-md text-xs font-semibold bg-studio-accent text-studio-bg hover:bg-studio-accent-hover"
              >
                Save Local Settings
              </button>
            </form>
          )}

          {activeRoute !== "dashboard" &&
            activeRoute !== "models" &&
            activeRoute !== "storage" &&
            activeRoute !== "settings" && (
              <section className="p-6 rounded-lg border border-studio-border bg-studio-surface space-y-2">
                <p className="text-xs font-mono text-studio-accent">PHASE 1 SCAFFOLD</p>
                <h2 className="text-base font-semibold">
                  {NAV_ITEMS.find((n) => n.id === activeRoute)?.label}
                </h2>
                <p className="text-sm text-studio-muted max-w-2xl">
                  Architecture contracts, SQLite schema, Rust core boundaries, and TypeScript types are locked.
                  Functional module workflows unlock in Phases 2–5 after your approval.
                </p>
              </section>
            )}
        </main>
      </div>
    </div>
  );
}

export default App;
