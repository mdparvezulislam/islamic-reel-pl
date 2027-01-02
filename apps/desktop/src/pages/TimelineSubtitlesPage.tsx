import { useEffect, useRef, useState } from "react";
import { Clapperboard, Download, Film, Loader2, Save } from "lucide-react";
import { useStudioStore, type TimelineBeat } from "../stores/studioStore";
import { apiUrl, apiFetch } from "../lib/apiBase";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { EmptyState, Pill, SectionTitle, StudioCard } from "../components/StudioUi";

const BEAT_COLORS = ["#A6711F", "#1B6F50", "#9F505E", "#7B561B", "#145940", "#3B3129"];

interface TimelinePayload {
  ok: boolean;
  job_id: string;
  book_name_bn: string;
  hadith_number: string;
  grade: string;
  grade_source: string;
  duration_sec: number;
  audio_url: string | null;
  mp4_url: string | null;
  srt_text: string;
  beats: TimelineBeat[];
}

export function TimelineSubtitlesPage() {
  const { vaultExports, setNotice } = useStudioStore();
  const [selectedJobId, setSelectedJobId] = useState(vaultExports[0]?.job_id ?? "hadith11_cinema");
  const [data, setData] = useState<TimelinePayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [currentSec, setCurrentSec] = useState(0);
  const audioRef = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    if (vaultExports.length > 0 && !vaultExports.some((e) => e.job_id === selectedJobId)) {
      setSelectedJobId(vaultExports[0].job_id);
    }
  }, [vaultExports, selectedJobId]);

  const loadTimeline = async (jobId: string) => {
    setLoading(true);
    try {
      const res = await apiFetch(`/api/timeline?jobId=${encodeURIComponent(jobId)}`, { cache: "no-store" });
      if (res.ok) {
        const json = await res.json();
        setData(
          json.ok
            ? {
                ...json,
                audio_url: json.audio_url ? apiUrl(json.audio_url) : null,
                mp4_url: json.mp4_url ? apiUrl(json.mp4_url) : null,
              }
            : null
        );
      } else {
        setData(null);
      }
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedJobId) void loadTimeline(selectedJobId);
  }, [selectedJobId]);

  const updateCaption = (id: string, caption_bn: string) => {
    setData((prev) =>
      prev
        ? { ...prev, beats: prev.beats.map((b) => (b.id === id ? { ...b, caption_bn } : b)) }
        : prev
    );
  };

  const handleSave = async () => {
    if (!data) return;
    setSaving(true);
    try {
      const res = await apiFetch("/api/timeline/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          jobId: data.job_id,
          beats: data.beats.map((b) => ({ id: b.id, caption_bn: b.caption_bn })),
        }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Save failed");
      setNotice(`Saved ${json.beats_updated} subtitle beat(s) & regenerated subtitles_bn.srt.`, "success");
    } catch (err) {
      setNotice(`Subtitle save failed: ${err instanceof Error ? err.message : String(err)}`, "error");
    } finally {
      setSaving(false);
    }
  };

  const jumpTo = (sec: number) => {
    if (!audioRef.current) return;
    audioRef.current.currentTime = sec;
    void audioRef.current.play().catch(() => {});
  };

  if (loading && !data) {
    return (
      <StudioCard className="py-12 flex items-center justify-center gap-2 text-xs text-studio-muted">
        <Loader2 className="w-4 h-4 animate-spin text-studio-accent" />
        <span>Loading real beat_timings.json…</span>
      </StudioCard>
    );
  }

  if (!data) {
    return (
      <StudioCard>
        <EmptyState
          icon={<Clapperboard className="w-5 h-5" />}
          title="No timeline found"
          description="Render a Hadith film first so its beat_timings.json and subtitles_bn.srt appear here."
        />
      </StudioCard>
    );
  }

  const totalDur = Math.max(0.1, data.duration_sec || 1);

  return (
    <div className="space-y-5">
      {/* Header + Audio Sync Player */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title={`Synced Beat Timeline — ${data.job_id}`}
          subtitle="Loaded live from beat_timings.json. Click any colored beat block to jump narration playback."
          action={
            <div className="flex flex-wrap items-center gap-2">
              {vaultExports.length > 0 && (
                <select
                  aria-label="Select rendered timeline job"
                  value={selectedJobId}
                  onChange={(e) => setSelectedJobId(e.target.value)}
                  className="min-h-[34px] px-2 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
                >
                  {vaultExports.map((ex) => (
                    <option key={ex.job_id} value={ex.job_id}>
                      {ex.job_id}
                    </option>
                  ))}
                </select>
              )}
              <a
                href={apiUrl(`/api/media/exports/${encodeURIComponent(data.job_id)}/subtitles_bn.srt?download=1`)}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
              >
                <Download className="w-3.5 h-3.5" />
                <span>SRT</span>
              </a>
              <button
                type="button"
                disabled={saving}
                onClick={() => void handleSave()}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
              >
                {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                <span>Save Captions</span>
              </button>
            </div>
          }
        />

        {/* Real Audio Player synced with beats */}
        {data.audio_url && (
          <audio
            ref={audioRef}
            controls
            preload="metadata"
            src={data.audio_url}
            onTimeUpdate={(e) => setCurrentSec(e.currentTarget.currentTime)}
            className="w-full h-10"
          />
        )}

        {/* Interactive Proportional Beat Strip */}
        <div className="flex w-full h-14 rounded-control overflow-hidden bg-studio-elevated">
          {data.beats.map((b, idx) => {
            const wPct = ((b.end_sec - b.start_sec) / totalDur) * 100;
            const active = currentSec >= b.start_sec && currentSec < b.end_sec;
            return (
              <button
                key={b.id}
                type="button"
                onClick={() => jumpTo(b.start_sec)}
                style={{ width: `${wPct}%`, backgroundColor: BEAT_COLORS[idx % BEAT_COLORS.length] }}
                className={`px-2 py-1.5 flex flex-col justify-center text-left text-white border-r border-white/25 last:border-r-0 min-w-0 transition-opacity ${
                  active ? "opacity-100 ring-2 ring-inset ring-white" : "opacity-85 hover:opacity-100"
                }`}
              >
                <span className="text-[10px] font-mono uppercase truncate">{b.id}</span>
                <span className="text-[11px] font-mono tabular-nums font-semibold">
                  {(b.end_sec - b.start_sec).toFixed(1)}s
                </span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-studio-subtle tabular-nums">
          <span>Playhead: {currentSec.toFixed(1)}s / {totalDur.toFixed(1)}s</span>
          <span>{data.beats.length} synced beats</span>
        </div>
      </StudioCard>

      {/* Locked DB Badge */}
      <StudioCard className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-studio-text">On-screen locked reference badge</p>
          <p className="text-[11px] text-studio-muted">Always displays grade and grade_source verbatim from SQLite.</p>
        </div>
        <ReferenceBadge
          bookNameBn={data.book_name_bn}
          hadithNumber={data.hadith_number}
          grade={data.grade}
          gradeSource={data.grade_source}
        />
      </StudioCard>

      {/* Editable Caption Beats */}
      <StudioCard className="space-y-3">
        <SectionTitle
          title="Editable Subtitle Cues"
          subtitle="Click a timestamp to play that line. Saving updates beat_timings.json and subtitles_bn.srt."
        />
        <div className="divide-y divide-studio-border">
          {data.beats.map((b) => {
            const active = currentSec >= b.start_sec && currentSec < b.end_sec;
            return (
              <div
                key={b.id}
                className={`py-3.5 first:pt-1 last:pb-1 space-y-2 rounded-control transition-colors ${
                  active ? "bg-studio-accent-soft px-2.5 -mx-2.5" : ""
                }`}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => jumpTo(b.start_sec)}
                    className="font-mono text-[11px] font-semibold text-studio-accent hover:underline tabular-nums"
                  >
                    {b.start_sec.toFixed(2)}s → {b.end_sec.toFixed(2)}s
                  </button>
                  <Pill tone="neutral">{b.icon}</Pill>
                  <Pill tone="neutral">
                    <Film className="w-3 h-3" />
                    <span>{b.scene}</span>
                  </Pill>
                </div>
                <input
                  type="text"
                  lang="bn"
                  aria-label={`Caption for beat ${b.id}`}
                  value={b.caption_bn}
                  onChange={(e) => updateCaption(b.id, e.target.value)}
                  className="w-full min-h-[40px] px-3 rounded-control text-sm font-bangla bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>
            );
          })}
        </div>
      </StudioCard>
    </div>
  );
}
