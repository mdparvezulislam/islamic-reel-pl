import { Clapperboard, Lock } from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { Pill, SectionTitle, StudioCard, formatMs } from "../components/StudioUi";

const BEAT_TONES: Record<string, string> = {
  hook: "bg-studio-accent text-studio-accent-ink",
  hadith_quote: "bg-studio-verified text-white",
  example: "bg-studio-rose text-white",
  core_lesson: "bg-studio-accent-hover text-studio-accent-ink",
  closing: "bg-studio-text text-studio-bg",
};

export function TimelineSubtitlesPage() {
  const {
    subtitles,
    durationSec,
    hadiths,
    selectedHadithId,
    updateSubtitleText,
  } = useStudioStore();

  const activeHadith =
    hadiths.find((h) => h.id === selectedHadithId) ?? hadiths[0];
  const totalMs = durationSec * 1000;

  return (
    <div className="space-y-5">
      {/* Visual Beat Duration Bar */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Visual Beat Timeline (4–5s Beat Markers)"
          subtitle="Structured pacing with automatic +400ms dramatic silence shift prior to core lesson."
          action={
            <Pill tone="accent">
              <Clapperboard className="w-3.5 h-3.5" />
              <span>{durationSec.toFixed(1)}s Total</span>
            </Pill>
          }
        />

        <div className="space-y-2">
          <div className="flex w-full h-12 rounded-control overflow-hidden border border-studio-border bg-studio-elevated">
            {subtitles.map((cue) => {
              const widthPct = Math.max(8, ((cue.end_ms - cue.start_ms) / totalMs) * 100);
              return (
                <div
                  key={cue.id}
                  style={{ width: `${widthPct}%` }}
                  className={`flex flex-col justify-center px-2 border-r border-studio-bg/30 text-[10px] font-mono overflow-hidden ${
                    BEAT_TONES[cue.beat_role] ?? "bg-studio-accent text-studio-accent-ink"
                  }`}
                >
                  <span className="font-semibold truncate">{cue.beat_role}</span>
                  <span className="opacity-85 tabular-nums truncate">
                    {((cue.end_ms - cue.start_ms) / 1000).toFixed(1)}s
                  </span>
                </div>
              );
            })}
          </div>

          <div className="flex justify-between text-[10px] font-mono text-studio-subtle tabular-nums px-0.5">
            <span>0.0s</span>
            <span>4.5s</span>
            <span>9.0s</span>
            <span>13.5s (+0.4s gap)</span>
            <span>18.0s</span>
            <span>{durationSec.toFixed(1)}s</span>
          </div>
        </div>
      </StudioCard>

      {/* Locked Reference Badge Preview */}
      <StudioCard className="space-y-3">
        <SectionTitle
          title="Locked On-Screen Reference Badge Preview"
          subtitle="Injected directly from SQLite in Chromium HUD — ALWAYS shows grade (grade_source)."
          action={
            <Pill tone="verified">
              <Lock className="w-3 h-3" />
              <span>Immutable</span>
            </Pill>
          }
        />
        <div className="p-5 rounded-card bg-studio-elevated border border-studio-border flex flex-col items-center justify-center gap-3 text-center">
          <p className="text-[11px] font-mono text-studio-subtle">
            Safe-zone overlay preview (never inside WebGL textures)
          </p>
          <ReferenceBadge
            overlay
            bookNameBn={activeHadith.book_name_bn}
            hadithNumber={activeHadith.hadith_number}
            grade={activeHadith.grade}
            gradeSource={activeHadith.grade_source}
          />
          <ReferenceBadge
            bookNameBn={activeHadith.book_name_bn}
            hadithNumber={activeHadith.hadith_number}
            grade={activeHadith.grade}
            gradeSource={activeHadith.grade_source}
          />
        </div>
      </StudioCard>

      {/* Word-Synced Bangla Subtitle Editor */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Word-Synced Bangla Subtitle Cues"
          subtitle="Aligned via mozilla-ai/whisper-large-v3-turbo-bn (Apache-2.0)."
        />
        <div className="space-y-2.5">
          {subtitles.map((cue) => (
            <div
              key={cue.id}
              className="p-3.5 rounded-card border border-studio-border bg-studio-elevated flex flex-col sm:flex-row sm:items-center gap-3"
            >
              <div className="sm:w-36 shrink-0 space-y-1">
                <p className="font-mono text-[11px] font-semibold text-studio-accent tabular-nums">
                  {formatMs(cue.start_ms)} → {formatMs(cue.end_ms)}
                </p>
                <div className="flex flex-wrap items-center gap-1">
                  <Pill tone="neutral">{cue.beat_role}</Pill>
                  {cue.shifted_pause_ms && (
                    <Pill tone="rose">+{cue.shifted_pause_ms}ms</Pill>
                  )}
                </div>
              </div>
              <div className="flex-1 min-w-0">
                <label htmlFor={`cue-${cue.id}`} className="sr-only">
                  Subtitle cue {cue.beat_role}
                </label>
                <input
                  id={`cue-${cue.id}`}
                  type="text"
                  lang="bn"
                  value={cue.text_bn}
                  onChange={(e) => updateSubtitleText(cue.id, e.target.value)}
                  className="w-full min-h-[42px] px-3 rounded-control text-sm font-bangla bg-studio-surface border border-studio-border text-studio-text"
                />
              </div>
            </div>
          ))}
        </div>
      </StudioCard>
    </div>
  );
}
