import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Loader2,
  Play,
  RefreshCw,
} from "lucide-react";
import { VISUAL_DNA_MOODS, type VisualDnaMood } from "@islamic-reel-pl/three-vfx-engine";
import { useStudioStore } from "../stores/studioStore";
import { apiUrl } from "../lib/apiBase";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { EmptyState, Pill, SectionTitle, StudioCard } from "../components/StudioUi";

interface DedupePair {
  a_id: string;
  a_num: string;
  b_id: string;
  b_num: string;
  sha256_match: boolean;
  cosine: number | null;
  embedding_model: string | null;
  warning: boolean;
}

interface DedupeReport {
  ok: boolean;
  hadith_count: number;
  embedded_count: number;
  embedding_model: string;
  embedding_dim: number;
  total_pairs_checked?: number;
  warning_count?: number;
  pairs: DedupePair[];
}

interface DailySlotItem {
  slot_index: number;
  time_label: string;
  situation_bn: string;
  hadith_id: string;
  hadith_number: string;
  book_name_bn: string;
  grade: string;
  grade_source: string;
  preview_bn: string;
  mood: VisualDnaMood;
  job_id: string;
  status: "QUEUED" | "READY" | "PUBLISHED";
}

const MOOD_CYCLE: VisualDnaMood[] = ["fajr_blue_gold", "maghrib_amber", "night_emerald"];

export function DailyPlannerPage() {
  const { hadiths, setSelectedHadithId, setVisualMood, setActiveRoute, runOneClickReel, setNotice, isBusyAction } = useStudioStore();
  const [report, setReport] = useState<DedupeReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [showAllQueue, setShowAllQueue] = useState(false);
  const [dailySlots, setDailySlots] = useState<DailySlotItem[]>([]);
  const [dailyDate, setDailyDate] = useState("");
  const [loadingDaily, setLoadingDaily] = useState(false);
  const [startingBatch, setStartingBatch] = useState(false);
  const visibleHadiths = showAllQueue ? hadiths : hadiths.slice(0, 30);

  const loadDailyPlan = async (refresh = false) => {
    setLoadingDaily(true);
    try {
      const res = await fetch(
        apiUrl(refresh ? "/api/daily-plan/refresh" : "/api/daily-plan"),
        refresh ? { method: "POST" } : { cache: "no-store" }
      );
      if (res.ok) {
        const json = await res.json();
        setDailySlots(json.slots || []);
        setDailyDate(String(json.date_key || ""));
      }
    } catch {
      // ignore offline
    } finally {
      setLoadingDaily(false);
    }
  };

  const startDaily10Batch = async () => {
    setStartingBatch(true);
    try {
      const res = await fetch(apiUrl("/api/automation/start"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ count: 10, sendTelegram: true, backupDb: true }),
      });
      const json = await res.json();
      setNotice(
        json.ok !== false
          ? "Started Daily 10 auto-render + live FB/YT/TG publish batch in background!"
          : String(json.error || "Could not start batch"),
        json.ok !== false ? "success" : "error"
      );
    } finally {
      setStartingBatch(false);
    }
  };

  const runScan = async () => {
    setLoading(true);
    try {
      const res = await fetch(apiUrl("/api/dedupe/scan"), { cache: "no-store" });
      if (res.ok) setReport(await res.json());
    } catch {
      // ignore offline mode
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void runScan();
    void loadDailyPlan(false);
  }, [hadiths.length]);

  return (
    <div className="space-y-5">
      {/* Smart Daily 10 Best-Time & Situation Queue */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title={`Daily 10 Best-Time Auto Queue${dailyDate ? ` · ${dailyDate}` : ""}`}
          subtitle="Automatically picks 10 fresh, unpublished, high-grade Hadiths matched to Bangladesh daily prayer & life moments (Asia/Dhaka)."
          action={
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={loadingDaily}
                onClick={() => void loadDailyPlan(true)}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
              >
                {loadingDaily ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
                <span>Refresh Fresh 10</span>
              </button>
              <button
                type="button"
                disabled={startingBatch || dailySlots.length === 0}
                onClick={() => void startDaily10Batch()}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
              >
                {startingBatch ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                <span>Run &amp; Auto-Publish All 10</span>
              </button>
            </div>
          }
        />

        {dailySlots.length === 0 ? (
          <p className="text-xs text-studio-muted">Loading today&apos;s 10 best-time Hadith slots…</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {dailySlots.map((slot) => (
              <div
                key={slot.slot_index}
                className="p-3 rounded-control border border-studio-border bg-studio-elevated flex flex-col justify-between gap-2"
              >
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 font-mono text-[11px] font-semibold text-studio-accent">
                      <Clock className="w-3 h-3" />
                      #{slot.slot_index} · {slot.time_label}
                    </span>
                    <Pill tone={slot.status === "PUBLISHED" ? "verified" : slot.status === "READY" ? "accent" : "warning"}>
                      {slot.status}
                    </Pill>
                  </div>
                  <p className="text-xs font-bangla font-semibold text-studio-text">{slot.situation_bn}</p>
                  <p className="text-[11px] font-bangla text-studio-muted line-clamp-1">
                    {slot.book_name_bn} #{slot.hadith_number} · {slot.grade} ({slot.grade_source})
                  </p>
                </div>
                <div className="flex items-center justify-between gap-2 pt-1">
                  <span className="font-mono text-[10px] text-studio-subtle">{slot.mood}</span>
                  <button
                    type="button"
                    disabled={isBusyAction || slot.status === "PUBLISHED"}
                    onClick={() => void runOneClickReel(slot.hadith_id)}
                    className="inline-flex items-center gap-1 min-h-[28px] px-2.5 rounded-control text-[11px] font-semibold border border-studio-border-strong bg-studio-surface hover:border-studio-accent text-studio-text disabled:opacity-50"
                  >
                    <Play className="w-3 h-3" />
                    <span>{slot.status === "PUBLISHED" ? "Done" : "1-Click Publish"}</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </StudioCard>

      {/* Real SQLite Rotation Queue */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Vault Content Queue & Mood Rotation"
          subtitle="Real SQLite Hadiths rotated across Fajr, Maghrib, and Night Emerald palettes so consecutive Reels stay visually distinct."
        />

        {hadiths.length === 0 ? (
          <EmptyState
            icon={<CheckCircle2 className="w-5 h-5" />}
            title="No Hadiths queued yet"
            description="Extract Hadiths in Book Library or Hadith Vault to populate your rotation queue."
          />
        ) : (
          <>
          <div className="divide-y divide-studio-border">
            {visibleHadiths.map((h, i) => {
              const moodId = MOOD_CYCLE[i % MOOD_CYCLE.length];
              const mood = VISUAL_DNA_MOODS[moodId];
              return (
                <article
                  key={h.id}
                  className="py-4 first:pt-1 last:pb-1 flex flex-col lg:flex-row lg:items-center justify-between gap-3"
                >
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <ReferenceBadge
                        bookNameBn={h.book_name_bn}
                        hadithNumber={h.hadith_number}
                        grade={h.grade}
                        gradeSource={h.grade_source}
                      />
                      <Pill tone={h.verification_status === "LOCKED" ? "verified" : "warning"}>
                        {h.verification_status}
                      </Pill>
                    </div>
                    <p className="text-xs font-bangla text-studio-muted line-clamp-2">
                      {h.bangla_translation}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <span className="inline-flex items-center gap-2 px-2.5 py-1.5 rounded-control bg-studio-elevated text-[11px] font-mono text-studio-muted">
                      <span className="flex gap-1" aria-hidden="true">
                        <span className="w-3 h-3 rounded-full" style={{ backgroundColor: mood.skyZenith }} />
                        <span className="w-3 h-3 rounded-full" style={{ backgroundColor: mood.keyLight }} />
                      </span>
                      <span>{moodId}</span>
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedHadithId(h.id);
                        setVisualMood(moodId);
                        setActiveRoute("script_review");
                      }}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:border-studio-accent text-studio-text"
                    >
                      <span>Open Script</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
          {hadiths.length > 30 && (
            <div className="pt-2 flex items-center justify-between text-xs text-studio-muted">
              <span>
                Showing {visibleHadiths.length} of {hadiths.length} queued Hadiths.
              </span>
              <button
                type="button"
                onClick={() => setShowAllQueue((v) => !v)}
                className="min-h-[32px] px-3 rounded-control border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text font-medium"
              >
                {showAllQueue ? "Show first 30" : `Show all ${hadiths.length}`}
              </button>
            </div>
          )}
          </>
        )}
      </StudioCard>

      {/* Real Semantic Dedupe Matrix from SQLite hadith_embeddings */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Semantic Deduplication Scan (bge-m3 + SHA-256)"
          subtitle={
            report
              ? `${report.embedded_count}/${report.hadith_count} Hadiths embedded (${report.embedding_model}, ${report.embedding_dim}-dim) · ${(report.total_pairs_checked ?? report.pairs.length).toLocaleString()} pairs checked · ${report.warning_count ?? report.pairs.filter((p) => p.warning).length} overlaps flagged.`
              : "Compares exact SHA-256 hashes and embedding cosine similarity."
          }
          action={
            <button
              type="button"
              disabled={loading}
              onClick={() => void runScan()}
              className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
            >
              {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
              <span>Re-scan</span>
            </button>
          }
        />

        {!report || report.pairs.length === 0 ? (
          <p className="text-xs text-studio-muted">
            Add at least 2 Hadiths to compute pairwise cosine similarity.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs min-w-[520px]">
              <thead className="border-b border-studio-border text-studio-subtle">
                <tr>
                  <th className="py-2 pr-3 font-medium">Pair</th>
                  <th className="py-2 px-3 font-medium">Exact SHA-256</th>
                  <th className="py-2 px-3 font-medium">bge-m3 Cosine</th>
                  <th className="py-2 pl-3 font-medium text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-studio-border">
                {report.pairs.map((p) => (
                  <tr key={`${p.a_id}-${p.b_id}`}>
                    <td className="py-2.5 pr-3 font-mono text-studio-text">
                      #{p.a_num} ↔ #{p.b_num}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-studio-muted">
                      {p.sha256_match ? "MATCH" : "Unique"}
                    </td>
                    <td className="py-2.5 px-3 font-mono tabular-nums text-studio-text">
                      {p.cosine !== null ? p.cosine.toFixed(4) : "—"}
                    </td>
                    <td className="py-2.5 pl-3 text-right">
                      {p.warning ? (
                        <Pill tone="warning">
                          <AlertTriangle className="w-3 h-3" />
                          <span>Review overlap</span>
                        </Pill>
                      ) : (
                        <Pill tone="verified">
                          <CheckCircle2 className="w-3 h-3" />
                          <span>Distinct</span>
                        </Pill>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </StudioCard>
    </div>
  );
}
