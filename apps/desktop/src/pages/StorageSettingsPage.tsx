import { useState } from "react";
import {
  CheckCircle2,
  Copy,
  DatabaseBackup,
  FolderOpen,
  Globe,
  HardDrive,
  Moon,
  Save,
  Sun,
  Trash2,
  Zap,
} from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { apiUrl } from "../lib/apiBase";
import { Pill, SectionTitle, StudioCard, formatBytes } from "../components/StudioUi";
import { GeminiKeyPoolCard } from "../components/GeminiKeyPoolCard";

export function StorageSettingsPage() {
  const {
    metrics,
    theme,
    settings,
    backups,
    envStatus,
    dataDirDisplay,
    cacheDirDisplay,
    setTheme,
    setLocale,
    updateSettingsLocal,
    saveSettingsToDb,
    cleanCacheNow,
    freeAiRamNow,
    triggerSqliteBackup,
    openVaultPath,
    setNotice,
  } = useStudioStore();

  const [plistText, setPlistText] = useState<string | null>(null);

  const handleGeneratePlist = async () => {
    const [hh, mm] = settings.launchdTime.split(":");
    const res = await fetch(
      apiUrl(`/api/system/plist?hour=${Number(hh) || 2}&minute=${Number(mm) || 0}&count=${settings.launchdDailyCount}`),
      { cache: "no-store" }
    );
    if (res.ok) {
      const json = await res.json();
      setPlistText(json.plist);
      setNotice("Generated macOS launchd plist preview.", "info");
    }
  };

  const envRows = [
    { key: "GEMINI_API_KEY", set: Boolean(envStatus?.gemini_configured), note: "Primary TTS & Vision OCR" },
    { key: "ELEVENLABS_API_KEY", set: Boolean(envStatus?.elevenlabs_configured), note: "Optional Tier-2 eleven_v3" },
    { key: "META_PAGE_ACCESS_TOKEN", set: Boolean(envStatus?.facebook_token_set), note: "Facebook Graph v27.0" },
    { key: "META_PAGE_ID", set: Boolean(envStatus?.facebook_page_id_set), note: "Required before live FB posting" },
    { key: "YOUTUBE_CLIENT_SECRETS_PATH", set: Boolean(envStatus?.youtube_secrets_ready), note: "YouTube Data API v3" },
    { key: "YOUTUBE_REFRESH_TOKEN", set: Boolean(envStatus?.youtube_refresh_set), note: "1-time OAuth token" },
    { key: "TELEGRAM_BOT_TOKEN", set: Boolean(envStatus?.telegram_set), note: "Optional 1-tap mobile approval" },
  ];

  return (
    <div className="space-y-5">
      {/* 3-Tier macOS Storage */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="3-Tier Storage & Backup"
          subtitle={`Vault: ${dataDirDisplay} · Cache: ${cacheDirDisplay}`}
          action={
            <Pill tone={metrics.time_machine_excluded ? "verified" : "warning"}>
              Time Machine {metrics.time_machine_excluded ? "Excluded" : "Check tmutil"}
            </Pill>
          }
        />

        <div className="grid grid-cols-2 lg:grid-cols-5 divide-y lg:divide-y-0 lg:divide-x divide-studio-border border border-studio-border rounded-control overflow-hidden">
          {[
            { label: "Tier 1 · Ephemeral", val: "0 MB", note: "Cleared per stage" },
            { label: "Tier 2 · Cache", val: formatBytes(metrics.cache_size_bytes), note: "2 GB / 7d LRU" },
            { label: "Tier 3 · Vault", val: formatBytes(metrics.vault_size_bytes), note: "Protected" },
            { label: "Models & Assets", val: formatBytes(metrics.library_size_bytes), note: "Whisper + local" },
            { label: "QA Proofs", val: formatBytes(metrics.approval_proofs_bytes), note: "Permanent" },
          ].map((tile) => (
            <div key={tile.label} className="p-3.5 bg-studio-elevated space-y-0.5">
              <p className="text-[11px] text-studio-muted truncate">{tile.label}</p>
              <p className="text-lg font-semibold font-mono tabular-nums text-studio-text">{tile.val}</p>
              <p className="text-[11px] text-studio-subtle truncate">{tile.note}</p>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void cleanCacheNow()}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
          >
            <Trash2 className="w-3.5 h-3.5" />
            <span>Clean Tier-2 Cache</span>
          </button>
          <button
            type="button"
            onClick={() => void freeAiRamNow()}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
          >
            <Zap className="w-3.5 h-3.5 text-studio-accent" />
            <span>Free AI RAM</span>
          </button>
          <button
            type="button"
            onClick={() => void triggerSqliteBackup()}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
          >
            <DatabaseBackup className="w-3.5 h-3.5 text-studio-verified" />
            <span>Backup &amp; Verify SQLite</span>
          </button>
        </div>

        {backups.length > 0 && (
          <div className="pt-2 border-t border-studio-border space-y-1.5">
            <p className="text-xs font-medium text-studio-muted">Recent Backups</p>
            <ul className="divide-y divide-studio-border text-xs">
              {backups.slice(0, 4).map((b) => (
                <li key={b.name} className="py-1.5 flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-studio-text truncate">{b.name}</span>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-[11px] text-studio-subtle tabular-nums">{b.size_kb} KB</span>
                    <button
                      type="button"
                      onClick={() => void openVaultPath(`vault/backups/${b.name}`)}
                      className="p-1 rounded hover:bg-studio-elevated text-studio-muted"
                      aria-label={`Reveal backup ${b.name}`}
                    >
                      <FolderOpen className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </StudioCard>

      {/* Appearance & Scheduler */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <StudioCard className="space-y-4">
          <SectionTitle title="Appearance & Language" subtitle="Hadith, Arabic, and scripts always stay native Bangla/Arabic." />
          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => setTheme("light")}
              className={`flex items-center justify-center gap-2 min-h-[42px] rounded-control border text-xs font-semibold ${
                theme === "light"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-transparent text-studio-muted hover:text-studio-text"
              }`}
            >
              <Sun className="w-4 h-4" />
              <span>Sweet Light</span>
            </button>
            <button
              type="button"
              onClick={() => setTheme("dark")}
              className={`flex items-center justify-center gap-2 min-h-[42px] rounded-control border text-xs font-semibold ${
                theme === "dark"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-transparent text-studio-muted hover:text-studio-text"
              }`}
            >
              <Moon className="w-4 h-4" />
              <span>Studio Dark</span>
            </button>
            <button
              type="button"
              onClick={() => setLocale("en")}
              className={`flex items-center justify-center gap-2 min-h-[42px] rounded-control border text-xs font-semibold ${
                settings.locale === "en"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-transparent text-studio-muted hover:text-studio-text"
              }`}
            >
              <Globe className="w-4 h-4" />
              <span>English (EN)</span>
            </button>
            <button
              type="button"
              onClick={() => setLocale("bn")}
              className={`flex items-center justify-center gap-2 min-h-[42px] rounded-control border text-xs font-semibold font-bangla ${
                settings.locale === "bn"
                  ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                  : "bg-studio-elevated border-transparent text-studio-muted hover:text-studio-text"
              }`}
            >
              <Globe className="w-4 h-4" />
              <span>বাংলা (BN)</span>
            </button>
          </div>
        </StudioCard>

        <StudioCard className="space-y-4">
          <SectionTitle
            title="macOS launchd Overnight Batch"
            subtitle="Generate a real LaunchAgent plist to run sequential renders within 8 GB RAM."
            action={
              <Pill tone={settings.launchdEnabled ? "verified" : "neutral"}>
                {settings.launchdEnabled ? "Enabled" : "Off"}
              </Pill>
            }
          />
          <div className="flex items-center justify-between px-3 py-2 rounded-control bg-studio-elevated">
            <label htmlFor="launchd-toggle" className="text-xs font-medium text-studio-text">
              Enable nightly queue preference
            </label>
            <input
              id="launchd-toggle"
              type="checkbox"
              checked={settings.launchdEnabled}
              onChange={(e) => updateSettingsLocal({ launchdEnabled: e.target.checked })}
              className="w-4 h-4 accent-studio-accent"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label htmlFor="launchd-time" className="block text-xs text-studio-muted">Start Time</label>
              <input
                id="launchd-time"
                type="time"
                value={settings.launchdTime}
                onChange={(e) => updateSettingsLocal({ launchdTime: e.target.value })}
                className="w-full min-h-[38px] px-2.5 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
            </div>
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="launchd-count" className="text-studio-muted">Videos / Night</label>
                <span className="font-mono text-studio-text">{settings.launchdDailyCount}</span>
              </div>
              <input
                id="launchd-count"
                type="range"
                min={1}
                max={6}
                step={1}
                value={settings.launchdDailyCount}
                onChange={(e) => updateSettingsLocal({ launchdDailyCount: Number(e.target.value) })}
                className="w-full mt-2"
              />
            </div>
          </div>
          <button
            type="button"
            onClick={() => void handleGeneratePlist()}
            className="min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
          >
            Preview launchd .plist
          </button>
        </StudioCard>
      </div>

      {plistText && (
        <StudioCard className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-studio-text">
              ~/Library/LaunchAgents/com.projuktilabs.islamic-reel-pl.daily.plist
            </span>
            <button
              type="button"
              onClick={() => {
                void navigator.clipboard.writeText(plistText);
                setNotice("Copied launchd plist to clipboard.", "success");
              }}
              className="inline-flex items-center gap-1 text-xs font-medium text-studio-accent hover:underline"
            >
              <Copy className="w-3.5 h-3.5" />
              <span>Copy</span>
            </button>
          </div>
          <pre className="p-3 rounded-control bg-studio-bg border border-studio-border font-mono text-[11px] overflow-x-auto text-studio-text">
            {plistText}
          </pre>
        </StudioCard>
      )}

      {/* Multi-Key Gemini Pool (Auto-Rotate on 429) */}
      <GeminiKeyPoolCard />

      {/* Honest .env.local Secret Status (never fakes saving raw secrets in React/SQLite) */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Secrets Status (.env.local — Redacted)"
          subtitle="API keys live strictly in .env.local in your repo root and are never sent to the browser or stored in SQLite."
        />
        <div className="grid grid-cols-1 md:grid-cols-2 gap-x-6 divide-y md:divide-y-0 border-t border-studio-border pt-2">
          {envRows.map((row) => (
            <div key={row.key} className="py-2.5 flex items-center justify-between gap-2 border-b border-studio-border text-xs">
              <div className="min-w-0">
                <p className="font-mono text-[11px] font-medium text-studio-text truncate">{row.key}</p>
                <p className="text-[11px] text-studio-subtle truncate">{row.note}</p>
              </div>
              <Pill tone={row.set ? "verified" : "warning"}>
                {row.set && <CheckCircle2 className="w-3 h-3" />}
                <span>{row.set ? "Set" : "Empty"}</span>
              </Pill>
            </div>
          ))}
        </div>
      </StudioCard>

      {/* Persisted Non-Secret App Settings */}
      <StudioCard>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            void saveSettingsToDb();
          }}
        >
          <SectionTitle
            title="Local Paths & Publisher Bridge"
            subtitle="Saved explicitly to SQLite app_settings when you press Save Settings."
          />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1">
              <label htmlFor="ssd-path" className="flex items-center gap-1.5 text-xs font-medium text-studio-muted">
                <HardDrive className="w-3.5 h-3.5 text-studio-accent" />
                External SSD Archive Path
              </label>
              <input
                id="ssd-path"
                type="text"
                value={settings.externalSsdPath}
                onChange={(e) => updateSettingsLocal({ externalSsdPath: e.target.value })}
                className="w-full min-h-[38px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="pub-mode" className="block text-xs font-medium text-studio-muted">Publisher Mode</label>
              <select
                id="pub-mode"
                value={settings.publisherMode}
                onChange={(e) =>
                  updateSettingsLocal({
                    publisherMode: e.target.value as "webhook" | "cli" | "manual",
                  })
                }
                className="w-full min-h-[38px] px-3 rounded-control text-xs bg-studio-bg border border-studio-border"
              >
                <option value="webhook">Local HTTP Webhook</option>
                <option value="cli">CLI Command</option>
                <option value="manual">Manual Outbox</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="pub-url" className="block text-xs font-medium text-studio-muted">
                Webhook URL / CLI Command
              </label>
              <input
                id="pub-url"
                type="text"
                value={settings.publisherMode === "cli" ? settings.publisherCliCmd : settings.publisherWebhookUrl}
                onChange={(e) =>
                  updateSettingsLocal(
                    settings.publisherMode === "cli"
                      ? { publisherCliCmd: e.target.value }
                      : { publisherWebhookUrl: e.target.value }
                  )
                }
                className="w-full min-h-[38px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="tg-chat" className="block text-xs font-medium text-studio-muted">
                Telegram Chat ID (Non-secret)
              </label>
              <input
                id="tg-chat"
                type="text"
                value={settings.telegramChatId}
                onChange={(e) => updateSettingsLocal({ telegramChatId: e.target.value })}
                placeholder="Optional"
                className="w-full min-h-[38px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
            </div>
          </div>

          <button
            type="submit"
            className="inline-flex items-center gap-1.5 min-h-[40px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
          >
            <Save className="w-3.5 h-3.5" />
            <span>Save Settings to SQLite</span>
          </button>
        </form>
      </StudioCard>
    </div>
  );
}
