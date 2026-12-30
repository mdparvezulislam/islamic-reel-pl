import {
  Activity,
  ArrowRight,
  CalendarDays,
  HardDrive,
  PlusCircle,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { VISUAL_DNA_MOODS } from "@islamic-reel-pl/three-vfx-engine";
import { PHASE0_SCORECARD } from "../data/demoData";
import { UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { DemoBanner, Pill, SectionTitle, StudioCard, formatBytes } from "../components/StudioUi";

export function DashboardPage() {
  const {
    metrics,
    dailyQuotaDone,
    dailyQuotaTarget,
    settings,
    books,
    hadiths,
    models,
    addDailyPlanItem,
    setActiveRoute,
  } = useStudioStore();

  const copy = UI_COPY[settings.locale];
  const quotaPct = Math.round((dailyQuotaDone / Math.max(1, dailyQuotaTarget)) * 100);
  const ramPct = Math.min(100, Math.round(metrics.ram_pressure_pct));
  const cachePct = Math.min(
    100,
    Math.round((metrics.cache_size_bytes / Math.max(1, metrics.cache_cap_bytes)) * 100)
  );
  const ringCircumference = 2 * Math.PI * 26;
  const ringOffset = ringCircumference * (1 - quotaPct / 100);

  return (
    <div className="space-y-5">
      <DemoBanner text={copy.demoBanner} />

      {/* Warm editorial hero strip */}
      <StudioCard className="studio-subtle-pattern">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-2 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Pill tone="accent">
                <CalendarDays className="w-3.5 h-3.5 shrink-0" />
                <span>Jumada al-Thani 1448 · Hijri</span>
              </Pill>
              <Pill tone="rose">
                <Sparkles className="w-3.5 h-3.5 shrink-0" />
                <span>M1 8GB Local Craft</span>
              </Pill>
            </div>
            <h2 className="text-lg sm:text-xl font-semibold tracking-tight text-studio-text">
              Peaceful, Verified Hadith Filmmaking
            </h2>
            <p className="text-xs sm:text-sm text-studio-muted max-w-2xl leading-relaxed">
              Every reel stays grounded in your imported PDF vault with mandatory{" "}
              <span className="font-mono text-studio-text">grade_source</span> attribution,
              zero-disk VideoToolbox piping, and deterministic seeded 3D scenes.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={addDailyPlanItem}
              className="inline-flex items-center justify-center gap-2 min-h-[44px] sm:min-h-[40px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
            >
              <PlusCircle className="w-4 h-4 shrink-0" />
              <span>{copy.planToday}</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveRoute("scene_studio")}
              className="inline-flex items-center justify-center gap-1.5 min-h-[44px] sm:min-h-[40px] px-3.5 rounded-control text-xs font-medium border border-studio-border bg-studio-elevated text-studio-text hover:border-studio-border-strong transition-colors"
            >
              <span>Open 3D Studio</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </StudioCard>

      {/* Top KPI Grid */}
      <section aria-label="Studio Metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {/* Daily Quota Ring */}
        <StudioCard className="flex items-center gap-4">
          <div className="relative w-16 h-16 shrink-0 flex items-center justify-center">
            <svg viewBox="0 0 64 64" className="w-16 h-16 -rotate-90" aria-hidden="true">
              <circle
                cx="32"
                cy="32"
                r="26"
                fill="none"
                stroke="var(--studio-border)"
                strokeWidth="6"
              />
              <circle
                cx="32"
                cy="32"
                r="26"
                fill="none"
                stroke="var(--studio-accent)"
                strokeWidth="6"
                strokeLinecap="round"
                strokeDasharray={ringCircumference}
                strokeDashoffset={ringOffset}
              />
            </svg>
            <span className="absolute text-xs font-mono font-semibold tabular-nums text-studio-text">
              {dailyQuotaDone}/{dailyQuotaTarget}
            </span>
          </div>
          <div className="min-w-0">
            <p className="text-xs font-medium text-studio-muted">Daily Quota</p>
            <p className="text-lg font-semibold tabular-nums text-studio-text mt-0.5">
              {quotaPct}% Ready
            </p>
            <p className="text-[11px] text-studio-subtle truncate">
              1 approved · 2 planned today
            </p>
          </div>
        </StudioCard>

        {/* RAM Health */}
        <StudioCard className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-studio-muted flex items-center gap-1.5">
              <Activity className="w-3.5 h-3.5 text-studio-verified" />
              M1 Unified RAM
            </span>
            <Pill tone={ramPct > 80 ? "danger" : ramPct > 65 ? "warning" : "verified"}>
              {ramPct}%
            </Pill>
          </div>
          <p className="text-lg font-semibold font-mono tabular-nums text-studio-text">
            {(metrics.ram_used_mb / 1024).toFixed(1)} GB{" "}
            <span className="text-xs font-normal text-studio-subtle">/ 8.0 GB</span>
          </p>
          <div className="h-1.5 rounded-full bg-studio-elevated overflow-hidden">
            <div
              className="h-full rounded-full bg-studio-verified"
              style={{ width: `${ramPct}%` }}
            />
          </div>
        </StudioCard>

        {/* Rolling Cache & Vault */}
        <StudioCard className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-studio-muted flex items-center gap-1.5">
              <HardDrive className="w-3.5 h-3.5 text-studio-accent" />
              Tier-2 Rolling Cache
            </span>
            <span className="text-[11px] font-mono text-studio-subtle tabular-nums">
              {cachePct}%
            </span>
          </div>
          <p className="text-lg font-semibold font-mono tabular-nums text-studio-text">
            {formatBytes(metrics.cache_size_bytes)}{" "}
            <span className="text-xs font-normal text-studio-subtle">/ 2.00 GB</span>
          </p>
          <p className="text-[11px] text-studio-subtle">
            Vault: {formatBytes(metrics.vault_size_bytes)} · Excluded from Time Machine
          </p>
        </StudioCard>

        {/* Vault & Models Readiness */}
        <StudioCard className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-studio-muted flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-studio-verified" />
              Local Stack Status
            </span>
          </div>
          <p className="text-lg font-semibold tabular-nums text-studio-text">
            {books.length} Books · {hadiths.length} Slots
          </p>
          <p className="text-[11px] text-studio-subtle">
            {models.filter((m) => m.installed).length}/{models.length} local models installed · 0
            telemetry
          </p>
        </StudioCard>
      </section>

      {/* Bottom 2-column grid */}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-4">
        {/* Phase 0 Scorecard Summary */}
        <StudioCard className="xl:col-span-3 space-y-4">
          <SectionTitle
            title="Phase 0 Risk Spike Scorecard"
            subtitle="Honest pre-scale verification gates synced from docs/PHASE0_SPIKE_SCORECARD.md"
            action={
              <div className="flex items-center gap-1.5">
                <Pill tone="verified">
                  {PHASE0_SCORECARD.filter((s) => s.status === "PASS").length} PASS
                </Pill>
                <Pill tone="warning">
                  {PHASE0_SCORECARD.filter((s) => s.status !== "PASS").length} PENDING
                </Pill>
              </div>
            }
          />
          <div className="divide-y divide-studio-border border border-studio-border rounded-control overflow-hidden">
            {PHASE0_SCORECARD.map((spike) => (
              <div
                key={spike.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-3.5 py-3 bg-studio-bg/50"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] font-semibold text-studio-accent">
                      Spike {spike.id}
                    </span>
                    <span className="text-xs font-semibold text-studio-text truncate">
                      {spike.title}
                    </span>
                  </div>
                  <p className="text-[11px] text-studio-muted mt-0.5">{spike.target}</p>
                  <p className="text-[11px] font-mono text-studio-subtle">{spike.threshold}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="text-[11px] text-studio-subtle hidden sm:inline">
                    {spike.measured}
                  </span>
                  <Pill tone={spike.status === "PASS" ? "verified" : spike.status === "FAIL" ? "danger" : "warning"}>
                    {spike.status}
                  </Pill>
                </div>
              </div>
            ))}
          </div>
        </StudioCard>

        {/* Visual DNA Moods */}
        <StudioCard className="xl:col-span-2 space-y-4">
          <SectionTitle
            title="Visual DNA Moods"
            subtitle="Auto-rotated across consecutive uploads for cohesive variety"
          />
          <div className="space-y-2.5">
            {Object.values(VISUAL_DNA_MOODS).map((mood) => (
              <button
                key={mood.id}
                type="button"
                onClick={() => setActiveRoute("scene_studio")}
                className="w-full flex items-center justify-between gap-3 p-3 rounded-control border border-studio-border bg-studio-elevated hover:border-studio-border-strong transition-colors text-left"
              >
                <div className="min-w-0">
                  <p className="text-[11px] font-mono text-studio-accent">{mood.id}</p>
                  <p className="text-sm font-bangla text-studio-text mt-0.5 truncate">
                    {mood.label_bn}
                  </p>
                </div>
                <div className="flex items-center gap-1 shrink-0" aria-hidden="true">
                  <span
                    className="w-5 h-5 rounded-full border border-studio-border"
                    style={{ backgroundColor: mood.skyZenith }}
                  />
                  <span
                    className="w-5 h-5 rounded-full border border-studio-border"
                    style={{ backgroundColor: mood.horizonWash }}
                  />
                  <span
                    className="w-5 h-5 rounded-full border border-studio-border"
                    style={{ backgroundColor: mood.keyLight }}
                  />
                </div>
              </button>
            ))}
          </div>
        </StudioCard>
      </div>
    </div>
  );
}
