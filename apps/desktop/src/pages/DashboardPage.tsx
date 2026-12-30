import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Film,
  Loader2,
  Play,
  Sparkles,
  Wand2,
} from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";

export function DashboardPage() {
  const {
    books,
    hadiths,
    vaultExports,
    envStatus,
    isBusyAction,
    setActiveRoute,
    runOneClickReel,
  } = useStudioStore();

  const lockedCount = hadiths.filter((h) => h.verification_status === "LOCKED").length;
  const primaryBook = books[0];
  const latestExport = vaultExports[0];
  const targetHadith = hadiths.find((h) => h.id === "rs-১১") ?? hadiths[0];

  return (
    <div className="space-y-5">
      {/* Minimal Real Hero */}
      <StudioCard className="studio-subtle-pattern">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-2 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Pill tone="verified">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>100% Live SQLite Data</span>
              </Pill>
              {primaryBook && (
                <Pill tone="accent">
                  <BookOpen className="w-3.5 h-3.5" />
                  <span className="font-bangla">
                    {primaryBook.title_bn} · {primaryBook.pages}p
                  </span>
                </Pill>
              )}
            </div>
            <h2 className="text-lg sm:text-xl font-semibold tracking-tight text-studio-text">
              Hadith Motion Studio — Zero-Clutter Automation
            </h2>
            <p className="text-xs sm:text-sm text-studio-muted max-w-2xl leading-relaxed">
              Real PDF extraction → human authenticity lock → loud 48 kHz stereo Gemini Alim voice → dynamic 24fps multi-scene film with 3D gold SVG icons.
            </p>
          </div>

          <div className="flex flex-wrap gap-2 shrink-0">
            {targetHadith && (
              <button
                type="button"
                disabled={isBusyAction}
                onClick={() => void runOneClickReel(targetHadith.id)}
                className="inline-flex items-center justify-center gap-1.5 min-h-[42px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-60"
              >
                {isBusyAction ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
                <span>1-Click Generate Reel</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => setActiveRoute("queue")}
              className="inline-flex items-center justify-center gap-1.5 min-h-[42px] px-4 rounded-control text-xs font-semibold border border-studio-border bg-studio-elevated hover:bg-studio-surface"
            >
              <Play className="w-3.5 h-3.5" />
              <span>Watch Exports</span>
            </button>
          </div>
        </div>
      </StudioCard>

      {/* Real SQLite Counts Only */}
      <section className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <StudioCard className="space-y-1">
          <p className="text-xs text-studio-muted">Books in Vault</p>
          <p className="text-2xl font-semibold font-mono tabular-nums text-studio-text">
            {books.length}
          </p>
          <p className="text-[11px] text-studio-subtle truncate">
            {primaryBook ? `${primaryBook.pages} pages scanned` : "No PDF yet"}
          </p>
        </StudioCard>
        <StudioCard className="space-y-1">
          <p className="text-xs text-studio-muted">Extracted Hadiths</p>
          <p className="text-2xl font-semibold font-mono tabular-nums text-studio-text">
            {hadiths.length}
          </p>
          <p className="text-[11px] text-studio-subtle">{lockedCount} verified &amp; locked</p>
        </StudioCard>
        <StudioCard className="space-y-1">
          <p className="text-xs text-studio-muted">Rendered MP4s</p>
          <p className="text-2xl font-semibold font-mono tabular-nums text-studio-text">
            {vaultExports.length}
          </p>
          <p className="text-[11px] text-studio-subtle">1080×1920 VideoToolbox</p>
        </StudioCard>
        <StudioCard className="space-y-1">
          <p className="text-xs text-studio-muted">Publish Safety</p>
          <p className="text-2xl font-semibold font-mono uppercase text-studio-accent">
            {envStatus?.publish_mode ?? "draft"}
          </p>
          <p className="text-[11px] text-studio-subtle">Idempotent outbox lock</p>
        </StudioCard>
      </section>

      {/* Live Connections + Latest Export */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <StudioCard className="lg:col-span-5 space-y-3">
          <SectionTitle
            title="Live API Connections"
            subtitle="Read safely from .env.local (zero secrets exposed)."
          />
          <div className="space-y-2 text-xs">
            <div className="flex items-center justify-between p-2.5 rounded-control bg-studio-elevated border border-studio-border">
              <span>Gemini TTS &amp; Vision</span>
              <Pill tone={envStatus?.gemini_configured ? "verified" : "warning"}>
                {envStatus?.gemini_configured ? "READY" : "MISSING KEY"}
              </Pill>
            </div>
            <div className="flex items-center justify-between p-2.5 rounded-control bg-studio-elevated border border-studio-border">
              <span>Facebook Graph Token</span>
              <Pill tone={envStatus?.facebook_token_set ? "verified" : "warning"}>
                {envStatus?.facebook_token_set ? "TOKEN OK" : "MISSING"}
              </Pill>
            </div>
            <div className="flex items-center justify-between p-2.5 rounded-control bg-studio-elevated border border-studio-border">
              <span>Facebook Page ID</span>
              <Pill tone={envStatus?.facebook_page_id_set ? "verified" : "warning"}>
                {envStatus?.facebook_page_id_set ? "SET" : "SET IN .ENV"}
              </Pill>
            </div>
            <div className="flex items-center justify-between p-2.5 rounded-control bg-studio-elevated border border-studio-border">
              <span>YouTube OAuth</span>
              <Pill tone={envStatus?.youtube_refresh_set ? "verified" : "warning"}>
                {envStatus?.youtube_refresh_set
                  ? "READY"
                  : envStatus?.youtube_secrets_ready
                    ? "NEEDS TOKEN"
                    : "MISSING"}
              </Pill>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setActiveRoute("vault")}
            className="w-full inline-flex items-center justify-center gap-1.5 min-h-[40px] px-3 rounded-control text-xs font-semibold border border-studio-border bg-studio-surface hover:bg-studio-elevated"
          >
            <Sparkles className="w-3.5 h-3.5 text-studio-accent" />
            <span>Open Hadith Vault &amp; PDF</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </StudioCard>

        <StudioCard className="lg:col-span-7 space-y-3">
          <SectionTitle
            title="Latest Rendered Cinema Film"
            subtitle={latestExport ? latestExport.job_id : "No rendered MP4 yet"}
            action={
              latestExport ? (
                <Pill tone="verified">
                  <Film className="w-3 h-3" />
                  <span>{(latestExport.mp4_bytes / (1024 * 1024)).toFixed(1)} MB</span>
                </Pill>
              ) : undefined
            }
          />
          {latestExport ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-start">
              <video
                controls
                preload="metadata"
                src={latestExport.mp4_url}
                className="w-full max-h-[360px] rounded-control bg-black border border-studio-border"
              />
              {latestExport.qa_thumb_url && (
                <img
                  src={latestExport.qa_thumb_url}
                  alt={`16-frame QA proof for ${latestExport.job_id}`}
                  className="w-full max-h-[360px] object-contain rounded-control bg-black border border-studio-border"
                />
              )}
            </div>
          ) : (
            <p className="text-sm text-studio-muted">
              Click <strong>1-Click Generate Reel</strong> to render your first film.
            </p>
          )}
        </StudioCard>
      </div>
    </div>
  );
}
