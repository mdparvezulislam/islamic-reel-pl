import { useEffect, useState } from "react";
import {
  Bot,
  CalendarClock,
  CheckCircle2,
  DatabaseBackup,
  ExternalLink,
  KeyRound,
  Loader2,
  Pause,
  Play,
  RefreshCw,
  Send,
  ShieldCheck,
  Video,
  Youtube,
} from "lucide-react";
import { apiUrl } from "../lib/apiBase";
import { useStudioStore } from "../stores/studioStore";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";
import { GeminiKeyPoolCard } from "../components/GeminiKeyPoolCard";

interface TelegramStatus {
  ok: boolean;
  connected?: boolean;
  token_set?: boolean;
  token_hint?: string;
  username?: string;
  bot_name?: string;
  bot_url?: string;
  chat_id_set?: boolean;
  chat_id?: string;
  error?: string;
}

interface PublishCheck {
  ok: boolean;
  publish_mode: string;
  gemini_ready: boolean;
  facebook_token_present: boolean;
  facebook_page_id_set: boolean;
  facebook_graph_version: string;
  youtube_client_secrets_exists: boolean;
  youtube_refresh_token_present: boolean;
  missing_for_live: string[];
  facebook_health?: {
    status: string;
    name?: string;
    token_hint?: string;
    pages?: Array<{ id: string; name: string }>;
  };
}

interface AutomationResult {
  hadith_id: string;
  job_id: string;
  status: string;
  duration_sec?: number;
  telegram_sent?: boolean;
  telegram_note?: string;
  error?: string;
}

interface AutomationStatus {
  status: "IDLE" | "RUNNING" | "PAUSED" | "COMPLETED";
  target_count: number;
  completed_count: number;
  failed_count: number;
  current_hadith_id: string;
  current_step: string;
  last_message: string;
  results: AutomationResult[];
  config: {
    daily_count: number;
    daily_time: string;
    send_telegram: boolean;
    backup_telegram: boolean;
  };
  launchd: {
    installed: boolean;
    loaded: boolean;
    plist_path: string;
  };
}

export function ConnectionsPage() {
  const { vaultExports, envStatus, hydrateFromVault, setNotice, setActiveRoute } = useStudioStore();

  const [tg, setTg] = useState<TelegramStatus | null>(null);
  const [tgChats, setTgChats] = useState<Array<{ chat_id: string; title: string; username: string; type: string }>>([]);
  const [tgChatInput, setTgChatInput] = useState("");
  const [tgTokenInput, setTgTokenInput] = useState("");
  const [tgBusy, setTgBusy] = useState<string | null>(null);

  const [pub, setPub] = useState<PublishCheck | null>(null);
  const [pubBusy, setPubBusy] = useState(false);

  const [auto, setAuto] = useState<AutomationStatus | null>(null);
  const [autoCount, setAutoCount] = useState(10);
  const [autoTime, setAutoTime] = useState("02:00");
  const [autoSendTg, setAutoSendTg] = useState(true);
  const [autoBackupTg, setAutoBackupTg] = useState(true);
  const [autoBusy, setAutoBusy] = useState(false);

  const [fbTokenInput, setFbTokenInput] = useState("");
  const [ytRefreshInput, setYtRefreshInput] = useState("");
  const [geminiInput, setGeminiInput] = useState("");
  const [elevenInput, setElevenInput] = useState("");
  const [groqKeyInput, setGroqKeyInput] = useState("");
  const [groqModelInput, setGroqModelInput] = useState("");
  const [orKeyInput, setOrKeyInput] = useState("");
  const [orModelInput, setOrModelInput] = useState("");
  const [llmBackup, setLlmBackup] = useState<{
    groq: { configured: boolean; hint: string; model: string };
    openrouter: { configured: boolean; hint: string; model: string };
  } | null>(null);
  const [savingKey, setSavingKey] = useState<string | null>(null);

  const loadAll = async (verifyFb = false) => {
    try {
      const [tgRes, pubRes, autoRes, llmRes] = await Promise.all([
        fetch(apiUrl("/api/telegram/status"), { cache: "no-store" }),
        fetch(apiUrl(`/api/publish/check${verifyFb ? "?verifyFb=1" : ""}`), { cache: "no-store" }),
        fetch(apiUrl("/api/automation/status"), { cache: "no-store" }),
        fetch(apiUrl("/api/llm-backup/status"), { cache: "no-store" }),
      ]);
      if (tgRes.ok) {
        const d: TelegramStatus = await tgRes.json();
        setTg(d);
        if (d.chat_id) setTgChatInput(d.chat_id);
      }
      if (pubRes.ok) setPub(await pubRes.json());
      if (llmRes.ok) {
        const l = await llmRes.json();
        setLlmBackup({ groq: l.groq, openrouter: l.openrouter });
      }
      if (autoRes.ok) {
        const a: AutomationStatus = await autoRes.json();
        setAuto(a);
        setAutoCount(a.config?.daily_count || 10);
        setAutoTime(a.config?.daily_time || "02:00");
        setAutoSendTg(a.config?.send_telegram ?? true);
        setAutoBackupTg(a.config?.backup_telegram ?? true);
      }
    } catch {
      // ignore offline
    }
  };

  useEffect(() => {
    void loadAll(true);
  }, []);

  // Poll automation status while actively running
  useEffect(() => {
    if (auto?.status !== "RUNNING") return;
    const t = window.setInterval(() => {
      void fetch(apiUrl("/api/automation/status"), { cache: "no-store" })
        .then((r) => r.json())
        .then((a: AutomationStatus) => setAuto(a))
        .catch(() => {});
    }, 4000);
    return () => window.clearInterval(t);
  }, [auto?.status]);

  const saveEnvKey = async (key: string, value: string, label: string, clearFn?: () => void) => {
    if (!value.trim()) {
      setNotice(`Enter a value for ${label} first.`, "error");
      return;
    }
    setSavingKey(key);
    try {
      const res = await fetch(apiUrl("/api/env/save"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ key, value: value.trim() }),
      });
      const json = await res.json();
      if (json.ok) {
        clearFn?.();
        setNotice(`${label} saved securely to .env.local.`, "success");
        await loadAll(true);
        await hydrateFromVault(true);
      } else {
        setNotice(json.error || `Failed to save ${label}`, "error");
      }
    } finally {
      setSavingKey(null);
    }
  };

  const handleTgAction = async (action: "discover" | "test" | "backup" | "latest") => {
    setTgBusy(action);
    try {
      let endpoint = "/api/telegram/discover";
      let body: Record<string, unknown> = {};
      if (action === "test") endpoint = "/api/telegram/test";
      if (action === "backup") endpoint = "/api/telegram/backup";
      if (action === "latest") {
        const latest = vaultExports[0];
        if (!latest) {
          setNotice("No rendered export MP4 found yet.", "error");
          return;
        }
        endpoint = "/api/telegram/send-export";
        body = { jobId: latest.job_id };
      }
      const res = await fetch(apiUrl(endpoint), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const json = await res.json();
      if (action === "discover") {
        setTgChats(json.chats || []);
        if (json.saved_chat_id) setTgChatInput(json.saved_chat_id);
        setNotice(json.hint || (json.ok ? "Checked Telegram updates." : json.error), json.chats?.length ? "success" : "info");
      } else if (json.ok) {
        setNotice(
          action === "backup"
            ? `SQLite backup sent to Telegram (${json.hadiths} Hadiths, integrity OK).`
            : action === "latest"
              ? `Sent ${json.job_id} full video + Arabic comment to Telegram!`
              : "Test message sent to Telegram!",
          "success"
        );
      } else {
        setNotice(json.error || "Telegram action failed.", "error");
      }
      await loadAll(false);
    } finally {
      setTgBusy(null);
    }
  };

  const handleStartAuto = async () => {
    setAutoBusy(true);
    try {
      const res = await fetch(apiUrl("/api/automation/start"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          count: autoCount,
          sendTelegram: autoSendTg,
          backupDb: autoBackupTg,
        }),
      });
      const json = await res.json();
      if (json.status) setAuto(json.status);
      setNotice(
        json.already_running
          ? "Daily automation batch is already running."
          : `Started automated batch for ${autoCount} reel(s)!`,
        "success"
      );
    } finally {
      setAutoBusy(false);
    }
  };

  const handlePauseAuto = async () => {
    setAutoBusy(true);
    try {
      const res = await fetch(apiUrl("/api/automation/pause"), { method: "POST" });
      const json = await res.json();
      if (json.status) setAuto(json.status);
      setNotice("Pause requested — stops cleanly after current reel.", "info");
    } finally {
      setAutoBusy(false);
    }
  };

  const handleInstallSchedule = async () => {
    setAutoBusy(true);
    try {
      const [hh, mm] = autoTime.split(":");
      const res = await fetch(apiUrl("/api/automation/schedule"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          hour: Number(hh) || 2,
          minute: Number(mm) || 0,
          count: autoCount,
        }),
      });
      const json = await res.json();
      setNotice(json.message || "Schedule updated.", "success");
      await loadAll(false);
    } finally {
      setAutoBusy(false);
    }
  };

  const handleRemoveSchedule = async () => {
    setAutoBusy(true);
    try {
      const res = await fetch(apiUrl("/api/automation/unschedule"), { method: "POST" });
      const json = await res.json();
      setNotice(json.message || "Schedule removed.", "info");
      await loadAll(false);
    } finally {
      setAutoBusy(false);
    }
  };

  const handleVerifyFb = async () => {
    setPubBusy(true);
    try {
      await loadAll(true);
      setNotice("Checked Facebook Graph v27.0 & YouTube readiness.", "info");
    } finally {
      setPubBusy(false);
    }
  };

  const pct =
    auto && auto.target_count > 0
      ? Math.min(100, Math.round((auto.completed_count / auto.target_count) * 100))
      : 0;

  return (
    <div className="space-y-5">
      {/* FULL DAILY AUTOMATION — 10 Reels/Day */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Daily Automation · Auto-Generate Reels"
          subtitle="Sequentially renders natural 35–55s Bangladeshi Bangla reels (M1 8GB safe), sends full videos to Telegram ready to publish, and sends a verified SQLite backup."
          action={
            <Pill
              tone={
                auto?.status === "RUNNING"
                  ? "accent"
                  : auto?.status === "COMPLETED"
                    ? "verified"
                    : auto?.status === "PAUSED"
                      ? "warning"
                      : "neutral"
              }
            >
              {auto?.status === "RUNNING" && <Loader2 className="w-3 h-3 animate-spin" />}
              <span>{auto?.status || "IDLE"}</span>
            </Pill>
          }
        />

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 p-3.5 rounded-control bg-studio-elevated border border-studio-border">
          <div className="space-y-1">
            <div className="flex justify-between text-xs">
              <label htmlFor="auto-count" className="font-medium text-studio-text">Reels per Day</label>
              <span className="font-mono font-semibold text-studio-accent tabular-nums">{autoCount}</span>
            </div>
            <input
              id="auto-count"
              type="range"
              min={1}
              max={20}
              step={1}
              value={autoCount}
              onChange={(e) => setAutoCount(Number(e.target.value))}
              className="w-full"
            />
            <p className="text-[11px] text-studio-subtle">Recommended: 10 reels/day (sequentially rendered)</p>
          </div>

          <div className="space-y-1">
            <label htmlFor="auto-time" className="block text-xs font-medium text-studio-text">Daily Schedule Time</label>
            <input
              id="auto-time"
              type="time"
              value={autoTime}
              onChange={(e) => setAutoTime(e.target.value)}
              className="w-full min-h-[38px] px-2.5 rounded-control text-xs font-mono bg-studio-surface border border-studio-border"
            />
            <p className="text-[11px] text-studio-subtle">
              launchd: {auto?.launchd?.loaded ? "Active & loaded" : auto?.launchd?.installed ? "Installed" : "Not scheduled"}
            </p>
          </div>

          <div className="space-y-2 flex flex-col justify-center text-xs">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoSendTg}
                onChange={(e) => setAutoSendTg(e.target.checked)}
                className="w-4 h-4 accent-studio-accent"
              />
              <span className="text-studio-text">Send full videos + captions to Telegram</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={autoBackupTg}
                onChange={(e) => setAutoBackupTg(e.target.checked)}
                className="w-4 h-4 accent-studio-accent"
              />
              <span className="text-studio-text">Send SQLite DB backup after batch</span>
            </label>
          </div>
        </div>

        {/* Live Progress */}
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="text-studio-muted truncate">{auto?.last_message || "Ready to run daily batch."}</span>
            <span className="font-mono font-semibold tabular-nums text-studio-text shrink-0">
              {auto?.completed_count ?? 0} / {auto?.target_count ?? autoCount} ({pct}%)
            </span>
          </div>
          <div className="h-2 w-full rounded-full bg-studio-border overflow-hidden">
            <div
              className="h-full rounded-full bg-studio-accent transition-all duration-300"
              style={{ width: `${auto?.status === "RUNNING" ? Math.max(4, pct) : pct}%` }}
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {auto?.status === "RUNNING" ? (
            <button
              type="button"
              disabled={autoBusy}
              onClick={() => void handlePauseAuto()}
              className="inline-flex items-center gap-1.5 min-h-[38px] px-4 rounded-control text-xs font-semibold bg-studio-warning text-studio-accent-ink"
            >
              <Pause className="w-3.5 h-3.5" />
              <span>Pause After Current Reel</span>
            </button>
          ) : (
            <button
              type="button"
              disabled={autoBusy}
              onClick={() => void handleStartAuto()}
              className="inline-flex items-center gap-1.5 min-h-[38px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
            >
              <Play className="w-3.5 h-3.5" />
              <span>Run {autoCount}-Reel Batch Now</span>
            </button>
          )}
          <button
            type="button"
            disabled={autoBusy}
            onClick={() => void handleInstallSchedule()}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
          >
            <CalendarClock className="w-3.5 h-3.5 text-studio-verified" />
            <span>{auto?.launchd?.installed ? "Update Daily Schedule" : "Activate macOS Daily Schedule"}</span>
          </button>
          {auto?.launchd?.installed && (
            <button
              type="button"
              disabled={autoBusy}
              onClick={() => void handleRemoveSchedule()}
              className="inline-flex items-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-medium text-studio-danger hover:bg-studio-danger-soft"
            >
              <span>Remove Schedule</span>
            </button>
          )}
        </div>

        {auto && auto.results && auto.results.length > 0 && (
          <div className="pt-2 border-t border-studio-border overflow-x-auto">
            <table className="w-full text-left text-xs min-w-[480px]">
              <thead className="text-studio-subtle border-b border-studio-border">
                <tr>
                  <th className="py-1.5 pr-3 font-medium">Job</th>
                  <th className="py-1.5 px-3 font-medium">Status</th>
                  <th className="py-1.5 px-3 font-medium">Render Time</th>
                  <th className="py-1.5 pl-3 font-medium text-right">Telegram</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-studio-border">
                {auto.results.slice(-10).map((r) => (
                  <tr key={r.job_id}>
                    <td className="py-1.5 pr-3 font-mono text-[11px]">{r.job_id}</td>
                    <td className="py-1.5 px-3">
                      <Pill tone={r.status === "ok" ? "verified" : "danger"}>{r.status}</Pill>
                    </td>
                    <td className="py-1.5 px-3 font-mono tabular-nums text-studio-muted">
                      {r.duration_sec ? `${r.duration_sec}s` : "—"}
                    </td>
                    <td className="py-1.5 pl-3 text-right text-[11px] text-studio-muted">
                      {r.telegram_sent ? "Sent ✓" : r.telegram_note || r.error?.slice(0, 40) || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </StudioCard>

      {/* TELEGRAM BOT CARD */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Telegram Bot · Backup & Ready-to-Publish Delivery"
          subtitle="Receives every generated full video (auto-compressed under 47 MB if needed), verbatim Arabic first comment, and verified SQLite .db.gz backups."
          action={
            <Pill tone={tg?.connected && tg?.chat_id_set ? "verified" : tg?.connected ? "warning" : "danger"}>
              <Bot className="w-3 h-3" />
              <span>
                {tg?.connected && tg?.chat_id_set
                  ? "Connected & Ready"
                  : tg?.connected
                    ? `@${tg.username} · Needs Chat ID`
                    : "Disconnected"}
              </span>
            </Pill>
          }
        />

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="p-3 rounded-control bg-studio-elevated border border-studio-border space-y-1">
            <p className="text-studio-subtle">Bot Identity</p>
            <p className="font-semibold text-studio-text">
              {tg?.connected ? `@${tg.username}` : "Not verified"}
            </p>
            {tg?.bot_url && (
              <a
                href={tg.bot_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] text-studio-accent hover:underline"
              >
                <span>Open in Telegram</span>
                <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>
          <div className="p-3 rounded-control bg-studio-elevated border border-studio-border space-y-1">
            <p className="text-studio-subtle">Token (Redacted)</p>
            <p className="font-mono text-studio-text">{tg?.token_hint || "Not set"}</p>
            <p className="text-[11px] text-studio-subtle">Stored only in .env.local</p>
          </div>
          <div className="p-3 rounded-control bg-studio-elevated border border-studio-border space-y-1">
            <p className="text-studio-subtle">Destination Chat ID</p>
            <p className="font-mono text-studio-text">{tg?.chat_id || "Tap Start in bot first"}</p>
            <p className="text-[11px] text-studio-subtle">DM, Group, or Backup Channel</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={tgBusy !== null}
            onClick={() => void handleTgAction("discover")}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
          >
            {tgBusy === "discover" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            <span>Discover Chat ID</span>
          </button>
          <button
            type="button"
            disabled={tgBusy !== null || !tg?.chat_id_set}
            onClick={() => void handleTgAction("test")}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated disabled:opacity-50"
          >
            {tgBusy === "test" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5 text-studio-accent" />}
            <span>Send Test Message</span>
          </button>
          <button
            type="button"
            disabled={tgBusy !== null || !tg?.chat_id_set}
            onClick={() => void handleTgAction("backup")}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated disabled:opacity-50"
          >
            {tgBusy === "backup" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <DatabaseBackup className="w-3.5 h-3.5 text-studio-verified" />}
            <span>Send DB Backup Now</span>
          </button>
          <button
            type="button"
            disabled={tgBusy !== null || !tg?.chat_id_set || vaultExports.length === 0}
            onClick={() => void handleTgAction("latest")}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated disabled:opacity-50"
          >
            {tgBusy === "latest" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Video className="w-3.5 h-3.5 text-studio-accent" />}
            <span>Send Latest Reel</span>
          </button>
        </div>

        {tgChats.length > 0 && (
          <div className="p-3 rounded-control bg-studio-bg border border-studio-border space-y-2 text-xs">
            <p className="font-medium text-studio-text">Discovered Telegram Chats</p>
            <div className="flex flex-wrap gap-2">
              {tgChats.map((ch) => (
                <button
                  key={ch.chat_id}
                  type="button"
                  onClick={() => void saveEnvKey("TELEGRAM_CHAT_ID", ch.chat_id, "Telegram Chat ID")}
                  className="px-3 py-1.5 rounded-control border border-studio-border-strong bg-studio-surface hover:border-studio-accent"
                >
                  Use {ch.title} ({ch.chat_id})
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-studio-border">
          <div className="flex gap-2">
            <input
              type="text"
              value={tgChatInput}
              onChange={(e) => setTgChatInput(e.target.value)}
              placeholder="TELEGRAM_CHAT_ID (e.g. 123456789)"
              aria-label="Telegram Chat ID"
              className="flex-1 min-w-0 min-h-[36px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
            />
            <button
              type="button"
              disabled={savingKey === "TELEGRAM_CHAT_ID"}
              onClick={() => void saveEnvKey("TELEGRAM_CHAT_ID", tgChatInput, "Telegram Chat ID")}
              className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
            >
              Save
            </button>
          </div>
          <div className="flex gap-2">
            <input
              type="password"
              value={tgTokenInput}
              onChange={(e) => setTgTokenInput(e.target.value)}
              placeholder="Update bot token (write-only)"
              aria-label="Update Telegram Bot Token"
              className="flex-1 min-w-0 min-h-[36px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
            />
            <button
              type="button"
              disabled={savingKey === "TELEGRAM_BOT_TOKEN"}
              onClick={() => void saveEnvKey("TELEGRAM_BOT_TOKEN", tgTokenInput, "Telegram Bot Token", () => setTgTokenInput(""))}
              className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
            >
              Update
            </button>
          </div>
        </div>
      </StudioCard>

      {/* FACEBOOK & YOUTUBE & OTHER PLATFORMS */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <StudioCard className="space-y-4">
          <SectionTitle
            title="Facebook Reels (Graph v27.0)"
            subtitle="Auto-uploads 9:16 Reels and posts verbatim Arabic Matn as First Comment."
            action={
              <Pill tone={pub?.facebook_page_id_set && pub?.facebook_token_present ? "verified" : "warning"}>
                <ShieldCheck className="w-3 h-3" />
                <span>{pub?.facebook_page_id_set && pub?.facebook_token_present ? "Ready" : "Needs Setup"}</span>
              </Pill>
            }
          />
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={pubBusy}
              onClick={() => void handleVerifyFb()}
              className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
            >
              {pubBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
              <span>Test &amp; Discover Pages</span>
            </button>
            <button
              type="button"
              onClick={() =>
                void saveEnvKey(
                  "PUBLISH_MODE",
                  pub?.publish_mode === "live" ? "draft" : "live",
                  "Publish Mode"
                )
              }
              className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-elevated"
            >
              <span>Mode: {(pub?.publish_mode || "draft").toUpperCase()}</span>
            </button>
          </div>
          {pub?.facebook_health?.pages && pub.facebook_health.pages.length > 0 && (
            <div className="space-y-1.5 text-xs">
              <p className="text-studio-subtle">Authorized Pages</p>
              <div className="flex flex-wrap gap-2">
                {pub.facebook_health.pages.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => void saveEnvKey("META_PAGE_ID", p.id, `Facebook Page ${p.name}`)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-control border border-studio-verified bg-studio-surface text-studio-text hover:bg-studio-elevated"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5 text-studio-verified" />
                    <span>{p.name} ({p.id})</span>
                  </button>
                ))}
              </div>
            </div>
          )}
          <div className="flex gap-2">
            <input
              type="password"
              value={fbTokenInput}
              onChange={(e) => setFbTokenInput(e.target.value)}
              placeholder="Update META_PAGE_ACCESS_TOKEN (write-only)"
              aria-label="Update Facebook Access Token"
              className="flex-1 min-w-0 min-h-[36px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
            />
            <button
              type="button"
              disabled={savingKey === "META_PAGE_ACCESS_TOKEN"}
              onClick={() => void saveEnvKey("META_PAGE_ACCESS_TOKEN", fbTokenInput, "Facebook Token", () => setFbTokenInput(""))}
              className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
            >
              Update
            </button>
          </div>
        </StudioCard>

        <StudioCard className="space-y-4">
          <SectionTitle
            title="YouTube Shorts (Data API v3)"
            subtitle="Education category (27) resumable Shorts upload."
            action={
              <Pill tone={pub?.youtube_refresh_token_present ? "verified" : "warning"}>
                <Youtube className="w-3 h-3" />
                <span>{pub?.youtube_refresh_token_present ? "Ready" : "Needs OAuth"}</span>
              </Pill>
            }
          />
          <div className="p-3 rounded-control bg-studio-elevated border border-studio-border text-xs space-y-1">
            <p className="text-studio-text font-medium">
              client_secret.json:{" "}
              <span className={pub?.youtube_client_secrets_exists ? "text-studio-verified" : "text-studio-danger"}>
                {pub?.youtube_client_secrets_exists ? "Found ✓" : "Missing"}
              </span>
            </p>
            <p className="text-[11px] text-studio-subtle leading-relaxed">
              Generate your 1-time Google OAuth refresh token (`youtube.upload` scope) and paste it below. Stored strictly in `.env.local`.
            </p>
          </div>
          <div className="flex gap-2">
            <input
              type="password"
              value={ytRefreshInput}
              onChange={(e) => setYtRefreshInput(e.target.value)}
              placeholder="Paste YOUTUBE_REFRESH_TOKEN (write-only)"
              aria-label="YouTube Refresh Token"
              className="flex-1 min-w-0 min-h-[36px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
            />
            <button
              type="button"
              disabled={savingKey === "YOUTUBE_REFRESH_TOKEN"}
              onClick={() => void saveEnvKey("YOUTUBE_REFRESH_TOKEN", ytRefreshInput, "YouTube Refresh Token", () => setYtRefreshInput(""))}
              className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
            >
              Save
            </button>
          </div>
          <div className="pt-2 border-t border-studio-border flex items-center justify-between text-xs">
            <span className="text-studio-muted">Instagram / TikTok / X Export Kit</span>
            <button
              type="button"
              onClick={() => setActiveRoute("queue")}
              className="text-studio-accent font-semibold hover:underline"
            >
              Open Exports &amp; Publish →
            </button>
          </div>
        </StudioCard>
      </div>

      {/* Multi-Key Gemini Pool (Auto-Rotate on 429) */}
      <GeminiKeyPoolCard />

      {/* Free Cloud LLM Backup Chain (Groq -> OpenRouter :free) */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Free Backup AI Models (Groq + OpenRouter)"
          subtitle="Automatic free cloud fallback for full-Hadith scripts & captions whenever Gemini keys hit 429 limits. Keys are write-only in .env.local."
          action={
            <Pill tone={llmBackup?.groq.configured || llmBackup?.openrouter.configured ? "verified" : "neutral"}>
              {llmBackup?.groq.configured || llmBackup?.openrouter.configured ? "Backup Ready" : "Optional"}
            </Pill>
          }
        />
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="p-3.5 rounded-control bg-studio-elevated border border-studio-border space-y-2.5">
            <div className="flex items-center justify-between text-xs gap-2">
              <span className="font-semibold text-studio-text flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5 text-studio-accent" />
                Groq (Free Tier)
              </span>
              <Pill tone={llmBackup?.groq.configured ? "verified" : "warning"}>
                {llmBackup?.groq.configured ? `Set · ${llmBackup.groq.hint}` : "Not Set"}
              </Pill>
            </div>
            <div className="flex gap-2">
              <input
                type="password"
                value={groqKeyInput}
                onChange={(e) => setGroqKeyInput(e.target.value)}
                placeholder="Paste GROQ_API_KEY (gsk_...)"
                aria-label="Groq API Key"
                className="flex-1 min-w-0 min-h-[34px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
              <button
                type="button"
                disabled={savingKey === "GROQ_API_KEY"}
                onClick={() => void saveEnvKey("GROQ_API_KEY", groqKeyInput, "Groq API Key", () => setGroqKeyInput(""))}
                className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
              >
                Save
              </button>
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={groqModelInput}
                onChange={(e) => setGroqModelInput(e.target.value)}
                placeholder={`Model: ${llmBackup?.groq.model || "openai/gpt-oss-120b"}`}
                aria-label="Groq Model Override"
                className="flex-1 min-w-0 min-h-[32px] px-3 rounded-control text-[11px] font-mono bg-studio-bg border border-studio-border"
              />
              <button
                type="button"
                disabled={savingKey === "GROQ_MODEL" || !groqModelInput.trim()}
                onClick={() => void saveEnvKey("GROQ_MODEL", groqModelInput, "Groq Model", () => setGroqModelInput(""))}
                className="px-2.5 rounded-control text-[11px] font-semibold border border-studio-border bg-studio-surface hover:bg-studio-elevated shrink-0 disabled:opacity-50"
              >
                Set
              </button>
            </div>
          </div>

          <div className="p-3.5 rounded-control bg-studio-elevated border border-studio-border space-y-2.5">
            <div className="flex items-center justify-between text-xs gap-2">
              <span className="font-semibold text-studio-text flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5 text-studio-accent" />
                OpenRouter (:free)
              </span>
              <Pill tone={llmBackup?.openrouter.configured ? "verified" : "warning"}>
                {llmBackup?.openrouter.configured ? `Set · ${llmBackup.openrouter.hint}` : "Not Set"}
              </Pill>
            </div>
            <div className="flex gap-2">
              <input
                type="password"
                value={orKeyInput}
                onChange={(e) => setOrKeyInput(e.target.value)}
                placeholder="Paste OPENROUTER_API_KEY (sk-or-...)"
                aria-label="OpenRouter API Key"
                className="flex-1 min-w-0 min-h-[34px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
              <button
                type="button"
                disabled={savingKey === "OPENROUTER_API_KEY"}
                onClick={() => void saveEnvKey("OPENROUTER_API_KEY", orKeyInput, "OpenRouter API Key", () => setOrKeyInput(""))}
                className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
              >
                Save
              </button>
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={orModelInput}
                onChange={(e) => setOrModelInput(e.target.value)}
                placeholder={`Model: ${llmBackup?.openrouter.model || "openrouter/free"}`}
                aria-label="OpenRouter Model Override"
                className="flex-1 min-w-0 min-h-[32px] px-3 rounded-control text-[11px] font-mono bg-studio-bg border border-studio-border"
              />
              <button
                type="button"
                disabled={savingKey === "OPENROUTER_MODEL" || !orModelInput.trim()}
                onClick={() => void saveEnvKey("OPENROUTER_MODEL", orModelInput, "OpenRouter Model", () => setOrModelInput(""))}
                className="px-2.5 rounded-control text-[11px] font-semibold border border-studio-border bg-studio-surface hover:bg-studio-elevated shrink-0 disabled:opacity-50"
              >
                Set
              </button>
            </div>
          </div>
        </div>
      </StudioCard>

      {/* AI PROVIDERS */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="AI Voice & Vision Providers"
          subtitle="Keys are write-only and saved directly into .env.local (never sent to browser or stored in SQLite)."
        />
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-studio-text flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5 text-studio-accent" />
                GEMINI_API_KEY
              </span>
              <Pill tone={envStatus?.gemini_configured || pub?.gemini_ready ? "verified" : "danger"}>
                {envStatus?.gemini_configured || pub?.gemini_ready ? "Set" : "Empty"}
              </Pill>
            </div>
            <div className="flex gap-2">
              <input
                type="password"
                value={geminiInput}
                onChange={(e) => setGeminiInput(e.target.value)}
                placeholder="Update Gemini key (write-only)"
                aria-label="Update Gemini API Key"
                className="flex-1 min-w-0 min-h-[36px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
              <button
                type="button"
                disabled={savingKey === "GEMINI_API_KEY"}
                onClick={() => void saveEnvKey("GEMINI_API_KEY", geminiInput, "Gemini API Key", () => setGeminiInput(""))}
                className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
              >
                Update
              </button>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-studio-text flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5 text-studio-accent" />
                ELEVENLABS_API_KEY (Optional)
              </span>
              <Pill tone={envStatus?.elevenlabs_configured ? "verified" : "neutral"}>
                {envStatus?.elevenlabs_configured ? "Set" : "Optional"}
              </Pill>
            </div>
            <div className="flex gap-2">
              <input
                type="password"
                value={elevenInput}
                onChange={(e) => setElevenInput(e.target.value)}
                placeholder="Add ElevenLabs key (eleven_v3)"
                aria-label="Update ElevenLabs API Key"
                className="flex-1 min-w-0 min-h-[36px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
              />
              <button
                type="button"
                disabled={savingKey === "ELEVENLABS_API_KEY"}
                onClick={() => void saveEnvKey("ELEVENLABS_API_KEY", elevenInput, "ElevenLabs API Key", () => setElevenInput(""))}
                className="px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated shrink-0"
              >
                Save
              </button>
            </div>
          </div>
        </div>
      </StudioCard>
    </div>
  );
}
