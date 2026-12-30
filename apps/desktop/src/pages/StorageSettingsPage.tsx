import {
  DatabaseBackup,
  Globe,
  HardDrive,
  Moon,
  Sun,
  Trash2,
  Zap,
} from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { Pill, SectionTitle, StudioCard, formatBytes } from "../components/StudioUi";

export function StorageSettingsPage() {
  const {
    metrics,
    theme,
    settings,
    setTheme,
    setLocale,
    updateSettings,
    cleanCachePlaceholder,
    freeAiRamPlaceholder,
    triggerSqliteBackup,
  } = useStudioStore();

  return (
    <div className="space-y-5">
      {/* Storage Breakdown Tiers */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="3-Tier Storage Breakdown (macOS Vault Convention)"
          subtitle="Cache excluded from Time Machine (tmutil addexclusion). Vault & qa_thumb proofs never auto-deleted."
        />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {[
            { label: "Tier 1 · Ephemeral", val: "0 MB", note: "Auto-deleted post-stage", tone: "verified" as const },
            { label: "Tier 2 · Cache", val: formatBytes(metrics.cache_size_bytes), note: "Cap 2 GB / 7-day LRU", tone: "warning" as const },
            { label: "Tier 3 · Vault", val: formatBytes(metrics.vault_size_bytes), note: "PDFs, DB, final MP4s", tone: "verified" as const },
            { label: "Models & Assets", val: formatBytes(metrics.library_size_bytes), note: "GLBs, HDRIs, Ambience", tone: "accent" as const },
            { label: "Approval Proofs", val: formatBytes(metrics.approval_proofs_bytes), note: "qa_thumb.webp vault", tone: "rose" as const },
          ].map((tile) => (
            <div
              key={tile.label}
              className="p-3.5 rounded-card border border-studio-border bg-studio-elevated space-y-1"
            >
              <p className="text-[11px] font-medium text-studio-muted">{tile.label}</p>
              <p className="text-lg font-semibold font-mono tabular-nums text-studio-text">
                {tile.val}
              </p>
              <Pill tone={tile.tone} className="text-[10px]">
                {tile.note}
              </Pill>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap gap-2.5 pt-1">
          <button
            type="button"
            onClick={cleanCachePlaceholder}
            className="inline-flex items-center gap-1.5 min-h-[42px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Clean Cache Now</span>
          </button>
          <button
            type="button"
            onClick={freeAiRamPlaceholder}
            className="inline-flex items-center gap-1.5 min-h-[42px] px-4 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface text-studio-text hover:border-studio-accent"
          >
            <Zap className="w-3.5 h-3.5 text-studio-accent" />
            <span>Free AI RAM (keep_alive=0s)</span>
          </button>
          <button
            type="button"
            onClick={triggerSqliteBackup}
            className="inline-flex items-center gap-1.5 min-h-[42px] px-4 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface text-studio-text hover:border-studio-verified"
          >
            <DatabaseBackup className="w-3.5 h-3.5 text-studio-verified" />
            <span>SQLite Online Backup & Verify</span>
          </button>
        </div>
      </StudioCard>

      {/* Appearance & Language */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <StudioCard className="space-y-4">
          <SectionTitle
            title="Theme & UI Language"
            subtitle="Sweet Light is default for peaceful reading. Hadith/Script stays native Bangla/Arabic."
          />

          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => setTheme("light")}
              className={`flex items-center justify-center gap-2 min-h-[44px] rounded-control border text-xs font-semibold transition-colors ${
                theme === "light"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-studio-border text-studio-muted hover:text-studio-text"
              }`}
            >
              <Sun className="w-4 h-4" />
              <span>Sweet Light</span>
            </button>
            <button
              type="button"
              onClick={() => setTheme("dark")}
              className={`flex items-center justify-center gap-2 min-h-[44px] rounded-control border text-xs font-semibold transition-colors ${
                theme === "dark"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-studio-border text-studio-muted hover:text-studio-text"
              }`}
            >
              <Moon className="w-4 h-4" />
              <span>Studio Dark</span>
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => setLocale("en")}
              className={`flex items-center justify-center gap-2 min-h-[44px] rounded-control border text-xs font-semibold transition-colors ${
                settings.locale === "en"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-studio-border text-studio-muted hover:text-studio-text"
              }`}
            >
              <Globe className="w-4 h-4" />
              <span>English (EN)</span>
            </button>
            <button
              type="button"
              onClick={() => setLocale("bn")}
              className={`flex items-center justify-center gap-2 min-h-[44px] rounded-control border text-xs font-semibold font-bangla transition-colors ${
                settings.locale === "bn"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-studio-border text-studio-muted hover:text-studio-text"
              }`}
            >
              <Globe className="w-4 h-4" />
              <span>বাংলা (BN)</span>
            </button>
          </div>
        </StudioCard>

        {/* macOS launchd Overnight Scheduler */}
        <StudioCard className="space-y-4">
          <SectionTitle
            title="macOS launchd Overnight Batch"
            subtitle="Prepare renders quietly overnight on Mac Mini M1 within the 8GB budget."
            action={
              <Pill tone={settings.launchdEnabled ? "verified" : "neutral"}>
                {settings.launchdEnabled ? "ENABLED" : "OFF"}
              </Pill>
            }
          />
          <div className="flex items-center justify-between gap-3 p-3 rounded-control border border-studio-border bg-studio-elevated">
            <label htmlFor="launchd-toggle" className="text-xs font-medium text-studio-text">
              Enable nightly launchd queue
            </label>
            <input
              id="launchd-toggle"
              type="checkbox"
              checked={settings.launchdEnabled}
              onChange={(e) => updateSettings({ launchdEnabled: e.target.checked })}
              className="w-4 h-4 accent-studio-accent"
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label htmlFor="launchd-time" className="block text-xs text-studio-muted">
                Start Time (Local)
              </label>
              <input
                id="launchd-time"
                type="time"
                value={settings.launchdTime}
                onChange={(e) => updateSettings({ launchdTime: e.target.value })}
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="launchd-count" className="text-studio-muted">
                  Videos per Night
                </label>
                <span className="font-mono text-studio-text tabular-nums">
                  {settings.launchdDailyCount}
                </span>
              </div>
              <input
                id="launchd-count"
                type="range"
                min={1}
                max={6}
                step={1}
                value={settings.launchdDailyCount}
                onChange={(e) =>
                  updateSettings({ launchdDailyCount: Number(e.target.value) })
                }
                className="w-full mt-2"
              />
            </div>
          </div>
        </StudioCard>
      </div>

      {/* API Keys, External SSD, Publisher Bridge & Telegram */}
      <StudioCard>
        <form
          className="space-y-5"
          onSubmit={(e) => {
            e.preventDefault();
            updateSettings({});
          }}
        >
          <SectionTitle
            title="Keys, External SSD Archive, Publisher & Telegram"
            subtitle="Secrets stay strictly local and are automatically redacted from all Rust/Python logs."
          />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1">
              <label htmlFor="gemini-key" className="block text-xs font-medium text-studio-muted">
                GEMINI_API_KEY (Primary Brain & gemini-3.8-flash-tts)
              </label>
              <input
                id="gemini-key"
                type="password"
                value={settings.geminiApiKey}
                onChange={(e) => updateSettings({ geminiApiKey: e.target.value })}
                placeholder="AIza..."
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="eleven-key" className="block text-xs font-medium text-studio-muted">
                ELEVENLABS_API_KEY (Use <span className="font-mono text-studio-text">eleven_v3</span> ONLY for Bangla)
              </label>
              <input
                id="eleven-key"
                type="password"
                value={settings.elevenlabsApiKey}
                onChange={(e) => updateSettings({ elevenlabsApiKey: e.target.value })}
                placeholder="xi_... (never v2 / flash_v2_5)"
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="data-dir" className="block text-xs font-medium text-studio-muted">
                ISLAMIC_REEL_DATA_DIR (Local Vault)
              </label>
              <input
                id="data-dir"
                type="text"
                value={settings.dataDir}
                onChange={(e) => updateSettings({ dataDir: e.target.value })}
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="ssd-path" className="block text-xs font-medium text-studio-muted flex items-center gap-1.5">
                <HardDrive className="w-3.5 h-3.5 text-studio-accent" />
                External SSD Archive Path
              </label>
              <input
                id="ssd-path"
                type="text"
                value={settings.externalSsdPath}
                onChange={(e) => updateSettings({ externalSsdPath: e.target.value })}
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="pub-mode" className="block text-xs font-medium text-studio-muted">
                Publisher Bridge Mode
              </label>
              <select
                id="pub-mode"
                value={settings.publisherMode}
                onChange={(e) =>
                  updateSettings({
                    publisherMode: e.target.value as "webhook" | "cli" | "manual",
                  })
                }
                className="w-full min-h-[40px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
              >
                <option value="webhook">Local HTTP Webhook</option>
                <option value="cli">CLI Command</option>
                <option value="manual">Manual Outbox</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="pub-url" className="block text-xs font-medium text-studio-muted">
                PUBLISHER_WEBHOOK_URL / CLI
              </label>
              <input
                id="pub-url"
                type="text"
                value={
                  settings.publisherMode === "cli"
                    ? settings.publisherCliCmd
                    : settings.publisherWebhookUrl
                }
                onChange={(e) =>
                  updateSettings(
                    settings.publisherMode === "cli"
                      ? { publisherCliCmd: e.target.value }
                      : { publisherWebhookUrl: e.target.value }
                  )
                }
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="tg-token" className="block text-xs font-medium text-studio-muted">
                TELEGRAM_BOT_TOKEN (1-Tap Mobile Approval)
              </label>
              <input
                id="tg-token"
                type="password"
                value={settings.telegramBotToken}
                onChange={(e) => updateSettings({ telegramBotToken: e.target.value })}
                placeholder="Optional"
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="tg-chat" className="block text-xs font-medium text-studio-muted">
                TELEGRAM_CHAT_ID
              </label>
              <input
                id="tg-chat"
                type="text"
                value={settings.telegramChatId}
                onChange={(e) => updateSettings({ telegramChatId: e.target.value })}
                placeholder="Optional"
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>
          </div>

          <button
            type="submit"
            className="min-h-[44px] px-5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
          >
            Save Local Configuration
          </button>
        </form>
      </StudioCard>
    </div>
  );
}
