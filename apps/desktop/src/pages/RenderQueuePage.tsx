import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  Film,
  FolderOpen,
  Loader2,
  Maximize2,
  Send,
  ShieldCheck,
  Trash2,
  Wand2,
  X,
} from "lucide-react";
import { apiUrl } from "../lib/apiBase";
import { PosterVideo } from "../components/PosterVideo";
import { useStudioStore, type VaultExportItem } from "../stores/studioStore";
import { EmptyState, Pill, SectionTitle, StudioCard, formatBytes } from "../components/StudioUi";

interface FbPage {
  id: string;
  name: string;
}

interface PublishDiag {
  publish_mode: string;
  facebook_token_present: boolean;
  facebook_page_id_set: boolean;
  youtube_client_secrets_exists: boolean;
  youtube_refresh_token_present: boolean;
  missing_for_live: string[];
  facebook_health?: { status: string; name?: string; token_hint?: string; pages?: FbPage[] };
}

interface PublishResultRow {
  status: string;
  platform: string;
  url?: string;
  error?: string;
  idempotency_key?: string;
}

export function RenderQueuePage() {
  const {
    vaultExports,
    cleanupPreview,
    hadiths,
    selectedHadithId,
    publishAttempts,
    pipelineJobs,
    latestRenderedJobId,
    clearLatestRenderedJob,
    isBusyAction,
    hydrateFromVault,
    runOneClickReel,
    startBackgroundPublish,
    deleteExportLive,
    cleanupBrokenExports,
    openVaultPath,
    setNotice,
    setActiveRoute,
  } = useStudioStore();

  const [qaModal, setQaModal] = useState<{ jobId: string; url: string } | null>(null);
  const [diag, setDiag] = useState<PublishDiag | null>(null);
  const [checkingFb, setCheckingFb] = useState(false);
  const [sendingTgJob, setSendingTgJob] = useState<string | null>(null);

  // Inline two-step confirm (works 100% in Web & macOS Tauri WKWebView where window.confirm is blocked!)
  const [confirmDeleteJob, setConfirmDeleteJob] = useState<string | null>(null);
  const [confirmCleanup, setConfirmCleanup] = useState(false);

  // Direct Publish modal state — defaults to FULL automated Live FB + YouTube!
  const [pubTarget, setPubTarget] = useState<VaultExportItem | null>(null);
  const [pubPlatform, setPubPlatform] = useState<"facebook" | "youtube" | "both" | "kit">("both");
  const [pubMode, setPubMode] = useState<"draft" | "live">("live");
  const [pubTitle, setPubTitle] = useState("");
  const [pubDesc, setPubDesc] = useState("");
  const [pubComment, setPubComment] = useState("");
  const [pubResults, setPubResults] = useState<PublishResultRow[] | null>(null);
  const [pubLive, setPubLive] = useState<{ pct: number; stage: string; detail: string; elapsed: number } | null>(null);

  const targetHadith =
    hadiths.find((h) => h.id === selectedHadithId) ??
    hadiths.find((h) => h.verification_status === "LOCKED") ??
    hadiths[0];

  const handleCheckPublish = async (verifyFb: boolean) => {
    setCheckingFb(true);
    try {
      const res = await fetch(apiUrl(`/api/publish/check${verifyFb ? "?verifyFb=1" : ""}`), {
        cache: "no-store",
      });
      if (res.ok) {
        const json = await res.json();
        setDiag(json);
        if (verifyFb && json.facebook_health) {
          const pagesCount = json.facebook_health.pages?.length ?? 0;
          setNotice(
            json.facebook_health.status === "ok"
              ? `Facebook connected: ${json.facebook_health.name} (${pagesCount} page${pagesCount === 1 ? "" : "s"} ready).`
              : `Facebook check: ${json.facebook_health.status}`,
            json.facebook_health.status === "ok" ? "success" : "error"
          );
        }
      }
    } finally {
      setCheckingFb(false);
    }
  };

  useEffect(() => {
    void handleCheckPublish(false);
  }, []);

  const connectFacebookPage = async (pageId: string, pageName: string) => {
    const res = await fetch(apiUrl("/api/publish/connect-save"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: "META_PAGE_ID", value: pageId }),
    });
    if (res.ok) {
      setNotice(`Connected Facebook Page: ${pageName} (${pageId}).`, "success");
      await handleCheckPublish(true);
      await hydrateFromVault(true);
    }
  };

  const openPublishModal = (exp: VaultExportItem) => {
    const h = hadiths.find((x) => x.id === exp.hadith_id) ?? targetHadith;
    const pc = exp.publish_copy;
    const distinctChapter =
      h?.chapter_bn && h.chapter_bn.trim() !== h.book_name_bn.trim() ? h.chapter_bn.trim() : "";
    const fallbackHook = distinctChapter
      ? `${distinctChapter} — একটি হাদিস যা মনকে স্থির করে দেবে।`
      : h
        ? (h.bangla_translation.split(/[।\n]+/)[0] || "").trim().slice(0, 90)
        : "আমাদের প্রতিদিনের জীবনের জন্য একটি জরুরি হাদিস।";
    const titleCore = fallbackHook.replace(/[।]+$/, "").trim().slice(0, 64);
    const title =
      pc?.title ||
      (h ? `${titleCore} | হাদিস ${h.hadith_number} #Shorts` : `${exp.job_id} #Shorts`);
    const desc =
      pc?.description ||
      (h
        ? `${fallbackHook}\n\nসম্পূর্ণ আরবি হাদিস, বাংলা অনুবাদ ও বিশুদ্ধ সূত্র প্রথম কমেন্টে দেওয়া হয়েছে।\n\n#হাদিস #বাংলাহাদিস #সহীহহাদিস #Hadith #BanglaHadith #IslamicReminder #Shorts`
        : `#হাদিস #বাংলাহাদিস #Hadith #BanglaHadith #Shorts`);
    const chapterLine = distinctChapter ? `অধ্যায়: ${distinctChapter}\n` : "";
    const narratorLine = h?.narrator_bn ? `রাবী: ${h.narrator_bn}\n` : "";
    const comment =
      pc?.first_comment ||
      (h
        ? `সম্পূর্ণ হাদিস ও সূত্র\nগ্রন্থ: ${h.book_name_bn} | হাদিস নং: ${h.hadith_number}\n${chapterLine}${narratorLine}মান: ${h.grade} (${h.grade_source})\n\nমূল আরবি:\n${h.arabic_text}\n\nবাংলা অনুবাদ:\n${h.bangla_translation}`
        : "");
    setPubTarget(exp);
    setPubTitle(title);
    setPubDesc(desc);
    setPubComment(comment);
    setPubResults(null);
    setPubPlatform("both");
    setPubMode("live");
  };

  const executePublish = async () => {
    if (!pubTarget) return;
    const payload = {
      jobId: pubTarget.job_id,
      platform: pubPlatform,
      mode: pubMode,
      title: pubTitle,
      description: pubDesc,
      comment: pubComment,
    };
    setPubTarget(null);
    setPubLive(null);
    setPubResults(null);
    void startBackgroundPublish(payload);
  };

  const handleSendTelegram = async (jobId: string) => {
    setSendingTgJob(jobId);
    try {
      const res = await fetch(apiUrl("/api/telegram/send-export"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jobId }),
      });
      const json = await res.json();
      if (json.ok) {
        if (json.skipped_duplicate) {
          setNotice(`${jobId} was already delivered to Telegram earlier — skipped duplicate!`, "info");
        } else {
          setNotice(`Sent ${jobId} full video + Arabic comment to Telegram!`, "success");
        }
      } else {
        setNotice(json.error || "Telegram send failed — check Connections & Auto.", "error");
      }
    } finally {
      setSendingTgJob(null);
    }
  };

  const latestExport = latestRenderedJobId
    ? vaultExports.find((e) => e.job_id === latestRenderedJobId) ?? null
    : null;

  return (
    <div className="space-y-5">
      {/* Instant Hero Preview right after a reel finishes generating! */}
      {latestExport && (
        <StudioCard className="border-studio-accent bg-studio-accent-soft space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <CheckCircle2 className="w-4 h-4 text-studio-verified shrink-0" />
              <span className="text-sm font-semibold text-studio-text truncate">
                Just Generated · {latestExport.job_id} ({formatBytes(latestExport.mp4_bytes)})
              </span>
              <Pill tone="verified">Ready to Watch</Pill>
            </div>
            <button
              type="button"
              aria-label="Dismiss preview banner"
              onClick={clearLatestRenderedJob}
              className="p-1.5 rounded-control text-studio-muted hover:text-studio-text hover:bg-studio-surface"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="flex flex-col sm:flex-row gap-4 items-start">
            <div className="w-full sm:w-[200px] aspect-[9/16] rounded-control overflow-hidden border border-studio-border bg-black shrink-0">
              <PosterVideo
                src={apiUrl(`${latestExport.mp4_url}?t=${encodeURIComponent(latestExport.updated_at || "new")}`)}
                poster={latestExport.poster_url ? apiUrl(latestExport.poster_url) : undefined}
                className="w-full h-full object-cover"
              />
            </div>
            <div className="space-y-3 min-w-0 flex-1">
              <p className="text-xs text-studio-muted leading-relaxed">
                Your new Hadith video finished rendering with full-Hadith narration, 30 live natural SVG layers, and acoustic DP caption sync. Preview it right here before publishing — zero duplicates are allowed on Facebook, YouTube, or Telegram.
              </p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => openPublishModal(latestExport)}
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Publish Live Now</span>
                </button>
                <button
                  type="button"
                  disabled={sendingTgJob === latestExport.job_id}
                  onClick={() => void handleSendTelegram(latestExport.job_id)}
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
                >
                  {sendingTgJob === latestExport.job_id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5 text-studio-accent" />}
                  <span>Send to Telegram</span>
                </button>
              </div>
            </div>
          </div>
        </StudioCard>
      )}

      {/* Live Social Platform Connections Card */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Social Publishing Connections"
          subtitle="Verify and connect Facebook Reels, YouTube Shorts, Telegram Bot, and Instagram/TikTok export kits."
          action={
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveRoute("connections")}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold border border-studio-accent text-studio-accent bg-studio-accent-soft hover:bg-studio-elevated"
              >
                <span>Connections &amp; Auto</span>
              </button>
              <button
                type="button"
                disabled={checkingFb}
                onClick={() => void handleCheckPublish(true)}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
              >
                {checkingFb ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ShieldCheck className="w-3.5 h-3.5 text-studio-verified" />}
                <span>Test &amp; Discover Pages</span>
              </button>
            </div>
          }
        />

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {/* Facebook Reels */}
          <div className="p-3.5 rounded-control bg-studio-elevated border border-studio-border space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-studio-text">Facebook Reels (v27.0)</span>
              <Pill tone={diag?.facebook_token_present && diag?.facebook_page_id_set ? "verified" : "warning"}>
                {diag?.facebook_token_present && diag?.facebook_page_id_set ? "Ready" : "Setup"}
              </Pill>
            </div>
            <p className="text-[11px] text-studio-muted">
              {diag?.facebook_page_id_set
                ? "Page ID & Token configured. Auto-posts verbatim Arabic first comment."
                : "Click Test & Discover Pages to select your authorized Facebook Page."}
            </p>
            {diag?.facebook_health?.pages && diag.facebook_health.pages.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {diag.facebook_health.pages.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => void connectFacebookPage(p.id, p.name)}
                    className="min-h-[28px] px-2.5 rounded-control text-[11px] font-medium bg-studio-surface border border-studio-border hover:border-studio-accent text-studio-text"
                  >
                    Use: {p.name}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* YouTube Shorts */}
          <div className="p-3.5 rounded-control bg-studio-elevated border border-studio-border space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-studio-text">YouTube Shorts (v3)</span>
              <Pill tone={diag?.youtube_refresh_token_present ? "verified" : "warning"}>
                {diag?.youtube_refresh_token_present ? "Ready" : "Needs OAuth"}
              </Pill>
            </div>
            <p className="text-[11px] text-studio-muted">
              {diag?.youtube_refresh_token_present
                ? "Resumable Education-category (27) upload ready."
                : diag?.youtube_client_secrets_exists
                  ? "client_secret.json found. Add YOUTUBE_REFRESH_TOKEN in .env.local after 1-time OAuth."
                  : "Add YOUTUBE_CLIENT_SECRETS_PATH & YOUTUBE_REFRESH_TOKEN in .env.local."}
            </p>
          </div>

          {/* Instagram / TikTok / X */}
          <div className="p-3.5 rounded-control bg-studio-elevated border border-studio-border space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-studio-text">Instagram / TikTok / X</span>
              <Pill tone="accent">Export Kit</Pill>
            </div>
            <p className="text-[11px] text-studio-muted">
              1-click copyable Bangla caption + Arabic reference comment + direct MP4/SRT download.
            </p>
          </div>
        </div>
      </StudioCard>

      {/* Rendered Exports */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title={`Rendered Exports & QA Proofs (${vaultExports.length})`}
          subtitle="Deleting a video removes its MP4, WAV, SRT, poster, QA proof, outbox draft, and SQLite log rows cleanly."
          action={
            <div className="flex flex-wrap items-center gap-2">
              {confirmCleanup ? (
                <div className="inline-flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setConfirmCleanup(false);
                      void cleanupBrokenExports();
                    }}
                    className="min-h-[36px] px-3 rounded-control text-xs font-semibold bg-studio-danger text-white"
                  >
                    Confirm Cleanup
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmCleanup(false)}
                    className="min-h-[36px] px-2.5 rounded-control text-xs border border-studio-border text-studio-muted"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmCleanup(true)}
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated text-studio-text"
                >
                  <Trash2 className="w-3.5 h-3.5 text-studio-warning" />
                  <span>
                    Cleanup{cleanupPreview && cleanupPreview.count > 0 ? ` (${cleanupPreview.count})` : ""}
                  </span>
                </button>
              )}

              {targetHadith && (
                <button
                  type="button"
                  disabled={isBusyAction}
                  onClick={() => void runOneClickReel(targetHadith.id)}
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
                >
                  {isBusyAction ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wand2 className="w-3.5 h-3.5" />}
                  <span>Render #{targetHadith.hadith_number}</span>
                </button>
              )}
            </div>
          }
        />

        {vaultExports.length === 0 ? (
          <EmptyState
            icon={<Film className="w-5 h-5" />}
            title="No rendered exports yet"
            description="Select a Hadith and click Render to produce a 35–55s natural Bangladeshi Bangla 9:16 cinema Reel."
          />
        ) : (
          <div className="space-y-4">
            {vaultExports.map((exp) => (
              <article
                key={exp.job_id}
                className="p-4 rounded-card bg-studio-elevated border border-studio-border grid grid-cols-1 lg:grid-cols-12 gap-4 items-start"
              >
                <div className="lg:col-span-5 grid grid-cols-2 gap-3">
                  <div className="aspect-[9/16] rounded-control overflow-hidden bg-black border border-studio-border">
                    <PosterVideo
                      src={exp.mp4_url}
                      poster={exp.poster_url}
                      label={`Play ${exp.job_id}`}
                    />
                  </div>
                  {exp.qa_thumb_url ? (
                    <button
                      type="button"
                      onClick={() => setQaModal({ jobId: exp.job_id, url: exp.qa_thumb_url! })}
                      className="group relative aspect-[9/16] rounded-control overflow-hidden bg-black border border-studio-border"
                    >
                      <img
                        src={exp.qa_thumb_url}
                        alt={`16-frame QA contact sheet for ${exp.job_id}`}
                        className="w-full h-full object-contain"
                      />
                      <span className="absolute bottom-2 right-2 p-1.5 rounded bg-black/70 text-white opacity-90 group-hover:opacity-100">
                        <Maximize2 className="w-3.5 h-3.5" />
                      </span>
                    </button>
                  ) : (
                    <div className="aspect-[9/16] rounded-control bg-studio-surface border border-studio-border flex items-center justify-center text-[11px] text-studio-subtle p-2 text-center">
                      No QA sheet
                    </div>
                  )}
                </div>

                <div className="lg:col-span-7 flex flex-col justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-mono text-sm font-semibold text-studio-text">
                        {exp.job_id}
                      </h3>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Pill tone="verified">{formatBytes(exp.mp4_bytes)}</Pill>
                        {exp.duration_sec && (
                          <Pill tone={exp.duration_sec < 28 ? "warning" : "neutral"}>
                            {exp.duration_sec}s
                          </Pill>
                        )}
                        {exp.beat_count ? <Pill tone="neutral">{exp.beat_count} beats</Pill> : null}
                      </div>
                    </div>
                    <p className="text-xs text-studio-muted">
                      Updated {exp.updated_at.replace("T", " ").slice(0, 19)} UTC · 1080×1920 H.264 VideoToolbox · 48 kHz AAC stereo
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => openPublishModal(exp)}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
                    >
                      <Send className="w-3.5 h-3.5" />
                      <span>Publish Reel</span>
                    </button>
                    <button
                      type="button"
                      disabled={sendingTgJob === exp.job_id}
                      onClick={() => void handleSendTelegram(exp.job_id)}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated text-studio-text disabled:opacity-50"
                    >
                      {sendingTgJob === exp.job_id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5 text-studio-verified" />}
                      <span>Telegram</span>
                    </button>
                    <a
                      href={`${exp.mp4_url}?download=1`}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>MP4</span>
                    </a>
                    {exp.srt_url && (
                      <a
                        href={`${exp.srt_url}?download=1`}
                        className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>SRT</span>
                      </a>
                    )}
                    {exp.rel_path && (
                      <button
                        type="button"
                        onClick={() => void openVaultPath(exp.rel_path!)}
                        className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                      >
                        <FolderOpen className="w-3.5 h-3.5" />
                        <span>Finder</span>
                      </button>
                    )}

                    {/* Inline two-step Delete (NO window.confirm!) */}
                    {confirmDeleteJob === exp.job_id ? (
                      <div className="inline-flex items-center gap-1.5 ml-auto">
                        <button
                          type="button"
                          onClick={() => {
                            setConfirmDeleteJob(null);
                            void deleteExportLive(exp.job_id);
                          }}
                          className="min-h-[36px] px-3 rounded-control text-xs font-semibold bg-studio-danger text-white"
                        >
                          Confirm Delete
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteJob(null)}
                          className="min-h-[36px] px-2.5 rounded-control text-xs border border-studio-border bg-studio-surface text-studio-muted"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        aria-label={`Delete export ${exp.job_id}`}
                        onClick={() => setConfirmDeleteJob(exp.job_id)}
                        className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 rounded-control text-xs text-studio-danger hover:bg-studio-danger-soft ml-auto"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Delete</span>
                      </button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </StudioCard>

      {/* Outbox + Stage Log */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-start">
        <StudioCard className="space-y-3">
          <SectionTitle
            title={`Publish History & Outbox (${publishAttempts.length})`}
            subtitle="SHA-256 idempotency_key prevents duplicate uploads."
          />
          {publishAttempts.length === 0 ? (
            <p className="text-xs text-studio-muted py-2">No publish attempts yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs min-w-[420px]">
                <thead className="border-b border-studio-border text-studio-subtle">
                  <tr>
                    <th className="py-2 pr-2 font-medium">Job</th>
                    <th className="py-2 px-2 font-medium">Platform</th>
                    <th className="py-2 px-2 font-medium">Key</th>
                    <th className="py-2 pl-2 font-medium text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-studio-border">
                  {publishAttempts.map((p) => (
                    <tr key={p.idempotency_key}>
                      <td className="py-2 pr-2 font-mono text-studio-text">{p.job_id}</td>
                      <td className="py-2 px-2 uppercase font-mono text-[11px] text-studio-muted">{p.platform}</td>
                      <td className="py-2 px-2 font-mono text-[11px] text-studio-subtle">{p.idempotency_key.slice(0, 10)}…</td>
                      <td className="py-2 pl-2 text-right">
                        <Pill tone={p.status === "CONFIRMED" ? "verified" : p.status === "FAILED" ? "danger" : "accent"}>
                          {p.status}
                        </Pill>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </StudioCard>

        <StudioCard className="space-y-3">
          <SectionTitle
            title={`Pipeline Stage Log (${pipelineJobs.length})`}
            subtitle="Content-addressed resumable checkpoints recorded in SQLite."
          />
          {pipelineJobs.length === 0 ? (
            <p className="text-xs text-studio-muted py-2">No recorded pipeline stages yet.</p>
          ) : (
            <ul className="divide-y divide-studio-border text-xs">
              {pipelineJobs.slice(0, 8).map((j) => (
                <li key={`${j.job_id}-${j.stage}`} className="py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-mono text-[11px] font-medium text-studio-text truncate">
                      {j.job_id} · {j.stage}
                    </p>
                    <p className="font-mono text-[10px] text-studio-subtle truncate">
                      hash {j.stage_hash} · {j.updated_at.replace("T", " ").slice(0, 16)}
                    </p>
                  </div>
                  <Pill tone={j.status === "COMPLETED" ? "verified" : j.status === "FAILED" ? "danger" : "neutral"}>
                    {j.status === "COMPLETED" && <CheckCircle2 className="w-3 h-3" />}
                    <span>{j.status}</span>
                  </Pill>
                </li>
              ))}
            </ul>
          )}
        </StudioCard>
      </div>

      {/* Direct Publish Modal */}
      {pubTarget && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Publish ${pubTarget.job_id}`}
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: "var(--studio-backdrop)" }}
          onClick={() => setPubTarget(null)}
        >
          <div
            className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-card border border-studio-border bg-studio-surface shadow-studio-pop p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-2 pb-2 border-b border-studio-border">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-sm font-semibold text-studio-text">Direct Publish · {pubTarget.job_id}</h3>
                  <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-studio-verified-soft text-studio-verified">
                    Auto-Publish Default: FB + YouTube Live
                  </span>
                </div>
                <p className="text-[11px] text-studio-muted">
                  Emoji-free viral Bangla hook &amp; verbatim Arabic source comment ready.
                </p>
              </div>
              <button
                type="button"
                aria-label="Close publish dialog"
                onClick={() => setPubTarget(null)}
                className="p-1.5 rounded hover:bg-studio-elevated text-studio-muted"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {([
                ["facebook", "Facebook Reel"],
                ["youtube", "YouTube Short"],
                ["both", "FB + YouTube"],
                ["kit", "IG / TikTok Kit"],
              ] as const).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setPubPlatform(id)}
                  className={`min-h-[38px] px-2.5 rounded-control text-xs font-semibold border ${
                    pubPlatform === id
                      ? "bg-studio-accent-soft border-studio-accent text-studio-accent"
                      : "bg-studio-elevated border-transparent text-studio-muted hover:text-studio-text"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 text-xs">
              <button
                type="button"
                onClick={() => setPubMode("draft")}
                className={`min-h-[32px] px-3 rounded-control font-medium border ${
                  pubMode === "draft"
                    ? "bg-studio-verified-soft border-studio-verified text-studio-verified"
                    : "bg-studio-surface border-studio-border text-studio-muted"
                }`}
              >
                Safe Draft Check
              </button>
              <button
                type="button"
                onClick={() => setPubMode("live")}
                className={`min-h-[32px] px-3 rounded-control font-medium border ${
                  pubMode === "live"
                    ? "bg-studio-danger-soft border-studio-danger text-studio-danger"
                    : "bg-studio-surface border-studio-border text-studio-muted"
                }`}
              >
                Live Publish Now
              </button>
            </div>

            <div className="space-y-3">
              <div className="space-y-1">
                <label className="block text-xs font-medium text-studio-muted">Title (YouTube Shorts)</label>
                <input
                  type="text"
                  value={pubTitle}
                  onChange={(e) => setPubTitle(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-control text-xs font-bangla bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>
              <div className="space-y-1">
                <div className="flex justify-between">
                  <label className="block text-xs font-medium text-studio-muted">Caption / Description</label>
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(pubDesc);
                      setNotice("Caption copied for Instagram / TikTok / X.", "success");
                    }}
                    className="inline-flex items-center gap-1 text-[11px] text-studio-accent hover:underline"
                  >
                    <Copy className="w-3 h-3" /> Copy
                  </button>
                </div>
                <textarea
                  rows={4}
                  value={pubDesc}
                  onChange={(e) => setPubDesc(e.target.value)}
                  className="w-full p-2.5 rounded-control text-xs font-bangla bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>
              <div className="space-y-1">
                <div className="flex justify-between">
                  <label className="block text-xs font-medium text-studio-muted">First Comment (Verbatim Arabic + Source)</label>
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(pubComment);
                      setNotice("Arabic reference comment copied.", "success");
                    }}
                    className="inline-flex items-center gap-1 text-[11px] text-studio-accent hover:underline"
                  >
                    <Copy className="w-3 h-3" /> Copy
                  </button>
                </div>
                <textarea
                  rows={3}
                  value={pubComment}
                  onChange={(e) => setPubComment(e.target.value)}
                  className="w-full p-2.5 rounded-control text-xs font-bangla bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>
            </div>

            {pubLive && (
              <div className="space-y-1.5 p-3 rounded-control bg-studio-accent-soft border border-studio-border-strong text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-studio-text truncate">
                    {pubLive.stage}{" "}
                    <span className="font-normal text-studio-muted">{pubLive.detail}</span>
                  </span>
                  <span className="font-mono font-semibold text-studio-accent shrink-0">
                    {pubLive.pct}% · {pubLive.elapsed.toFixed(1)}s
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-studio-surface overflow-hidden">
                  <div
                    className="h-full rounded-full bg-studio-accent transition-all duration-300"
                    style={{ width: `${Math.max(4, pubLive.pct)}%` }}
                  />
                </div>
              </div>
            )}

            {pubResults && (
              <div className="space-y-1.5 p-3 rounded-control bg-studio-elevated border border-studio-border text-xs">
                {pubResults.map((r, i) => (
                  <div key={i} className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono uppercase font-semibold">{r.platform}: {r.status}</span>
                    {r.url && (
                      <a href={r.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-studio-accent hover:underline">
                        Open <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                    {r.error && <span className="text-studio-danger break-all">{r.error}</span>}
                  </div>
                ))}
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-studio-border">
              <button
                type="button"
                onClick={() => setPubTarget(null)}
                className="min-h-[38px] px-4 rounded-control text-xs border border-studio-border bg-studio-surface text-studio-text"
              >
                Close
              </button>
              <button
                type="button"
                onClick={() => void executePublish()}
                className="inline-flex items-center gap-1.5 min-h-[38px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{pubMode === "live" ? "Publish in Background" : "Verify & Stage Draft"}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Fullscreen QA Contact Sheet Modal */}
      {qaModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`QA Proof ${qaModal.jobId}`}
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: "var(--studio-backdrop)" }}
          onClick={() => setQaModal(null)}
        >
          <div
            className="max-w-3xl w-full max-h-[92vh] flex flex-col rounded-card border border-studio-border bg-studio-surface shadow-studio-pop overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-4 py-3 border-b border-studio-border">
              <span className="font-mono text-xs font-semibold text-studio-text">16-Frame QA Proof · {qaModal.jobId}</span>
              <button
                type="button"
                aria-label="Close QA proof"
                onClick={() => setQaModal(null)}
                className="p-1.5 rounded hover:bg-studio-elevated text-studio-muted"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 overflow-auto p-3 bg-black flex justify-center">
              <img src={qaModal.url} alt={`QA Proof ${qaModal.jobId}`} className="max-h-[78vh] w-auto object-contain" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
