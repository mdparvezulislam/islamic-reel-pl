import React from "react";
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Plus,
  Repeat,
} from "lucide-react";
import { VISUAL_DNA_MOODS } from "@islamic-reel-pl/three-vfx-engine";
import { useStudioStore } from "../stores/studioStore";
import { DemoBanner, Pill, SectionTitle, StudioCard } from "../components/StudioUi";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { UI_COPY } from "../i18n/translations";

export function DailyPlannerPage() {
  const { plannerQueue, settings, addDailyPlanItem, promotePlannerItem } =
    useStudioStore();
  const copy = UI_COPY[settings.locale];

  return (
    <div className="space-y-5">
      <DemoBanner text={copy.demoBanner} />

      <StudioCard className="space-y-4">
        <SectionTitle
          title="Hijri, Jummah & Ramadan Topic Queue"
          subtitle="Automated deduplication via SHA-256 exact match, SimHash distance, and bge-m3 (1024-dim) sqlite-vec cosine similarity."
          action={
            <button
              type="button"
              onClick={addDailyPlanItem}
              className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
            >
              <Plus className="w-4 h-4" />
              <span>Add Slot</span>
            </button>
          }
        />

        <div className="space-y-3">
          {plannerQueue.map((item) => {
            const mood = VISUAL_DNA_MOODS[item.suggested_mood];
            const hasWarning = Boolean(item.similarity_check.warning);
            return (
              <article
                key={item.id}
                className="p-4 rounded-card border border-studio-border bg-studio-elevated space-y-3"
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Pill tone="accent">
                        <CalendarClock className="w-3 h-3" />
                        <span>{item.hijri_slot}</span>
                      </Pill>
                      <Pill tone={item.occasion_tag === "Ramadan" ? "rose" : "neutral"}>
                        {item.occasion_tag}
                      </Pill>
                      <span className="font-mono text-[11px] text-studio-subtle">
                        {item.scheduled_date}
                      </span>
                    </div>
                    <h3 className="text-sm font-bangla font-semibold text-studio-text">
                      {item.topic_bn}
                    </h3>
                    <ReferenceBadge
                      bookNameBn={item.book_name_bn}
                      hadithNumber={item.hadith_number}
                      grade={item.grade}
                      gradeSource={item.grade_source}
                    />
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-control border border-studio-border bg-studio-surface text-xs">
                      <Repeat className="w-3.5 h-3.5 text-studio-accent" />
                      <span className="font-mono text-[11px] text-studio-muted">
                        {mood.id}
                      </span>
                      <span className="flex items-center gap-1" aria-hidden="true">
                        <span
                          className="w-3.5 h-3.5 rounded-full border border-studio-border"
                          style={{ backgroundColor: mood.skyZenith }}
                        />
                        <span
                          className="w-3.5 h-3.5 rounded-full border border-studio-border"
                          style={{ backgroundColor: mood.keyLight }}
                        />
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={() => promotePlannerItem(item.id)}
                      className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 rounded-control text-xs font-semibold bg-studio-surface border border-studio-border-strong text-studio-text hover:border-studio-accent hover:text-studio-accent transition-colors"
                    >
                      <span>Script It</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                {/* Dedupe Telemetry Row */}
                <div
                  className={`flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-3 py-2 rounded-control border text-xs ${
                    hasWarning
                      ? "bg-studio-warning-soft border-studio-border-strong text-studio-warning"
                      : "bg-studio-verified-soft border-transparent text-studio-verified"
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {hasWarning ? (
                      <AlertTriangle className="w-4 h-4 shrink-0" />
                    ) : (
                      <CheckCircle2 className="w-4 h-4 shrink-0" />
                    )}
                    <span className="leading-snug">
                      {item.similarity_check.warning ??
                        "Clean semantic check — safe to produce."}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] shrink-0">
                    <span>
                      SHA-256: {item.similarity_check.sha256_match ? "HIT" : "MISS"}
                    </span>
                    <span>SimHash Δ: {item.similarity_check.simhash_distance}</span>
                    <span>bge-m3: {item.similarity_check.bge_m3_cosine.toFixed(2)}</span>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </StudioCard>
    </div>
  );
}
