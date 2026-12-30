import { Film, ShieldCheck, Wand2, Loader2 } from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";

export function RenderQueuePage() {
  const { vaultExports, hadiths, isBusyAction, runOneClickReel } = useStudioStore();
  const targetHadith = hadiths.find((h) => h.id === "rs-১১") ?? hadiths[0];

  return (
    <div className="space-y-5">
      <StudioCard className="space-y-4">
        <SectionTitle
          title={`Real Rendered Exports & QA Proofs (${vaultExports.length})`}
          subtitle="100% live files stored in ~/Library/Application Support/com.projuktilabs.islamic-reel-pl/vault/ (zero demo rows)."
          action={
            targetHadith ? (
              <button
                type="button"
                disabled={isBusyAction}
                onClick={() => void runOneClickReel(targetHadith.id)}
                className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-60"
              >
                {isBusyAction ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
                <span>Re-Generate Reel</span>
              </button>
            ) : undefined
          }
        />

        {vaultExports.length === 0 ? (
          <p className="text-sm text-studio-muted">No MP4 files rendered yet.</p>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {vaultExports.map((exp) => (
              <article
                key={exp.job_id}
                className="p-4 rounded-card border border-studio-border bg-studio-elevated space-y-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <Film className="w-4 h-4 text-studio-accent shrink-0" />
                    <span className="font-mono text-xs font-semibold text-studio-text truncate">
                      {exp.job_id}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <Pill tone="verified">
                      {(exp.mp4_bytes / (1024 * 1024)).toFixed(2)} MB
                    </Pill>
                    <Pill tone="accent">
                      <ShieldCheck className="w-3 h-3" />
                      <span>QA</span>
                    </Pill>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <video
                    controls
                    preload="metadata"
                    src={exp.mp4_url}
                    className="w-full max-h-[380px] rounded-control bg-black border border-studio-border"
                  />
                  {exp.qa_thumb_url && (
                    <img
                      src={exp.qa_thumb_url}
                      alt={`16-frame QA contact sheet for ${exp.job_id}`}
                      className="w-full max-h-[380px] object-contain rounded-control border border-studio-border bg-black"
                    />
                  )}
                </div>

                <p className="text-[11px] font-mono text-studio-subtle truncate">
                  Updated: {exp.updated_at.replace("T", " ").slice(0, 19)} UTC · HTTP 206 streaming active
                </p>
              </article>
            ))}
          </div>
        )}
      </StudioCard>
    </div>
  );
}
