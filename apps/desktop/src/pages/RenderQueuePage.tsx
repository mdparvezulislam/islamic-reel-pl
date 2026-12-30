import {
  CheckCircle2,
  Cpu,
  Image as ImageIcon,
  Plus,
  Send,
  ShieldCheck,
} from "lucide-react";
import { VISUAL_DNA_MOODS } from "@islamic-reel-pl/three-vfx-engine";
import { useStudioStore, type QaAssetTab } from "../stores/studioStore";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";
import { UI_COPY } from "../i18n/translations";

const ASSET_TABS: Array<{ id: QaAssetTab; label: string }> = [
  { id: "9x16", label: "9:16 Reel" },
  { id: "16x9", label: "16:9 YouTube" },
  { id: "thumbnail", label: "thumbnail.jpg" },
  { id: "quote_card", label: "quote_card.png" },
];

export function RenderQueuePage() {
  const {
    jobs,
    selectedQaAssetTab,
    hadiths,
    selectedHadithId,
    visualMood,
    settings,
    setSelectedQaAssetTab,
    dispatchPublisherBridge,
    enqueueRenderJob,
  } = useStudioStore();

  const copy = UI_COPY[settings.locale];
  const activeHadith =
    hadiths.find((h) => h.id === selectedHadithId) ?? hadiths[0];
  const mood = VISUAL_DNA_MOODS[visualMood];
  const idempotencyKey = `sha256:9d4a7c2e1b8f0a36...${activeHadith.hadith_number.toLowerCase()}`;

  return (
    <div className="space-y-5">
      {/* Live Render Queue */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Resumable Content-Addressed Render Queue"
          subtitle="Single Heavy-Job Mutex active — zero-disk FFmpeg stdin → h264_videotoolbox pipe."
          action={
            <button
              type="button"
              onClick={enqueueRenderJob}
              className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
            >
              <Plus className="w-4 h-4" />
              <span>Enqueue Test Job</span>
            </button>
          }
        />

        <div className="space-y-3">
          {jobs.map((job) => {
            const pct =
              job.status === "COMPLETED" || job.status === "SKIPPED_CACHE_HIT"
                ? 100
                : job.status === "RUNNING"
                  ? 58
                  : 8;
            return (
              <article
                key={job.job_id}
                className="p-4 rounded-card border border-studio-border bg-studio-elevated space-y-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 min-w-0">
                    <span className="font-mono text-xs font-semibold text-studio-text">
                      {job.job_id}
                    </span>
                    <Pill tone="accent">{job.stage.toUpperCase()}</Pill>
                    <Pill
                      tone={
                        job.status === "COMPLETED" || job.status === "SKIPPED_CACHE_HIT"
                          ? "verified"
                          : job.status === "RUNNING"
                            ? "warning"
                            : "neutral"
                      }
                    >
                      {job.status}
                    </Pill>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-studio-subtle tabular-nums">
                    <span>ETA: {job.eta_seconds}s</span>
                    <span className="inline-flex items-center gap-1">
                      <Cpu className="w-3 h-3" />
                      Peak RAM: {job.peak_ram_mb} MB
                    </span>
                  </div>
                </div>

                <div className="h-2 rounded-full bg-studio-surface border border-studio-border overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      job.status === "COMPLETED" || job.status === "SKIPPED_CACHE_HIT"
                        ? "bg-studio-verified"
                        : "bg-studio-accent"
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-studio-subtle">
                  <span className="truncate">stage_hash: {job.stage_hash}</span>
                  <span className="truncate">checkpoint: {job.resumable_checkpoint}</span>
                </div>
              </article>
            );
          })}
        </div>
      </StudioCard>

      {/* 16-Frame QA Contact Sheet + 4-Asset Bundle Outbox */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* 16-Frame QA Sheet */}
        <StudioCard className="xl:col-span-6 space-y-4">
          <SectionTitle
            title="16-Frame QA Contact Sheet"
            subtitle="Checks blank frames, Bangla conjunct clips, Arabic harakat, console errors, LUFS & SHA-256 determinism."
            action={
              <Pill tone="verified">
                <ShieldCheck className="w-3 h-3" />
                <span>qa_thumb.webp · Vault</span>
              </Pill>
            }
          />
          <div className="grid grid-cols-4 gap-2">
            {Array.from({ length: 16 }, (_, i) => (
              <div
                key={i}
                className="aspect-[9/12] rounded-control border border-studio-border overflow-hidden flex flex-col justify-between p-1.5"
                style={{
                  background: `linear-gradient(180deg, ${mood.skyZenith} 0%, ${mood.horizonWash} 65%, ${mood.shadowGround} 100%)`,
                }}
              >
                <span className="font-mono text-[9px] text-white/80">F{String(i + 1).padStart(2, "0")}</span>
                <div className="space-y-0.5">
                  <div className="h-1 w-3/4 mx-auto rounded bg-[#f9e9c4]/70" />
                  <div className="h-1 w-1/2 mx-auto rounded bg-white/50" />
                </div>
              </div>
            ))}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px] font-mono">
            <div className="p-2 rounded-control bg-studio-elevated border border-studio-border">
              <p className="text-studio-subtle">Blank</p>
              <p className="text-studio-verified font-semibold">0.0%</p>
            </div>
            <div className="p-2 rounded-control bg-studio-elevated border border-studio-border">
              <p className="text-studio-subtle">Clips</p>
              <p className="text-studio-verified font-semibold">0</p>
            </div>
            <div className="p-2 rounded-control bg-studio-elevated border border-studio-border">
              <p className="text-studio-subtle">Loudness</p>
              <p className="text-studio-text font-semibold">-14.0 LUFS</p>
            </div>
            <div className="p-2 rounded-control bg-studio-elevated border border-studio-border">
              <p className="text-studio-subtle">Determinism</p>
              <p className="text-studio-verified font-semibold">MATCH</p>
            </div>
          </div>
        </StudioCard>

        {/* 4-Asset Bundle Preview + Publisher Bridge */}
        <StudioCard className="xl:col-span-6 space-y-4 flex flex-col justify-between">
          <div className="space-y-4">
            <SectionTitle
              title="4-Asset Publish Bundle Outbox"
              subtitle="Verified preview tabs with locked grade (grade_source) badge."
            />

            <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Publish bundle assets">
              {ASSET_TABS.map((tab) => {
                const active = selectedQaAssetTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setSelectedQaAssetTab(tab.id)}
                    className={`min-h-[36px] px-3 rounded-control text-xs font-mono border transition-colors ${
                      active
                        ? "bg-studio-accent-soft border-studio-accent text-studio-accent font-semibold"
                        : "bg-studio-elevated border-studio-border text-studio-muted hover:text-studio-text"
                    }`}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>

            <div
              className="rounded-card border border-studio-border p-5 flex flex-col items-center justify-center text-center gap-3 min-h-[220px]"
              style={{
                background: `linear-gradient(160deg, ${mood.skyZenith} 0%, ${mood.horizonWash} 65%, ${mood.shadowGround} 100%)`,
              }}
            >
              <ImageIcon className="w-6 h-6 text-[#f3d18d]" aria-hidden="true" />
              <p className="font-mono text-[11px] text-white/85 uppercase tracking-wide">
                Preview: {selectedQaAssetTab}
              </p>
              <p className="font-bangla text-base font-semibold text-white max-w-sm">
                অন্তরের নিয়্যতই প্রতিটি কাজের প্রকৃত মূল্য নির্ধারণ করে
              </p>
              <ReferenceBadge
                overlay
                bookNameBn={activeHadith.book_name_bn}
                hadithNumber={activeHadith.hadith_number}
                grade={activeHadith.grade}
                gradeSource={activeHadith.grade_source}
              />
            </div>
          </div>

          <div className="space-y-3 pt-2 border-t border-studio-border">
            <div className="flex items-center justify-between gap-2 text-[11px] font-mono text-studio-subtle">
              <span className="inline-flex items-center gap-1 truncate">
                <CheckCircle2 className="w-3.5 h-3.5 text-studio-verified shrink-0" />
                idempotency_key: {idempotencyKey}
              </span>
            </div>
            <button
              type="button"
              onClick={dispatchPublisherBridge}
              className="w-full inline-flex items-center justify-center gap-2 min-h-[44px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
            >
              <Send className="w-4 h-4" />
              <span>{copy.sendToBridge}</span>
            </button>
          </div>
        </StudioCard>
      </div>
    </div>
  );
}
