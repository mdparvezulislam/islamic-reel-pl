import { AlertCircle, CheckCircle2, Download, ShieldCheck, Trash2 } from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";

export function ModelManagerPage() {
  const { models, toggleModelPlaceholder } = useStudioStore();

  return (
    <div className="space-y-5">
      <StudioCard className="space-y-2">
        <SectionTitle
          title="Isolated Local Model Manager"
          subtitle="Resumable on-demand downloads with pre-download license display and mandatory post-download SHA-256 verification."
        />
      </StudioCard>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {models.map((model) => (
          <StudioCard key={model.id} className="flex flex-col justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-sm font-semibold text-studio-text">{model.display_name}</h3>
                <Pill tone={model.installed ? "verified" : "neutral"}>
                  {model.installed ? (
                    <>
                      <CheckCircle2 className="w-3 h-3" />
                      <span>INSTALLED</span>
                    </>
                  ) : (
                    <span>AVAILABLE</span>
                  )}
                </Pill>
              </div>
              <p className="text-xs text-studio-muted leading-relaxed">{model.purpose}</p>
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <Pill tone="accent">
                  <span className="font-mono">{model.disk_estimate_gb.toFixed(1)} GB</span>
                </Pill>
                <Pill tone={model.commercial_ok ? "verified" : "danger"}>
                  <ShieldCheck className="w-3 h-3" />
                  <span>{model.commercial_ok ? "Commercial OK" : "Non-Commercial"}</span>
                </Pill>
                <Pill tone="neutral">{model.runtime}</Pill>
              </div>
              <div className="text-[11px] font-mono text-studio-subtle space-y-0.5 pt-1">
                <p>License: {model.license}</p>
                <p className="truncate">SHA-256: {model.sha256}</p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => toggleModelPlaceholder(model.id)}
              className={`w-full inline-flex items-center justify-center gap-2 min-h-[42px] px-4 rounded-control text-xs font-semibold border transition-colors ${
                model.installed
                  ? "border-studio-border bg-studio-elevated text-studio-danger hover:bg-studio-danger-soft"
                  : "border-transparent bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
              }`}
            >
              {model.installed ? (
                <>
                  <Trash2 className="w-3.5 h-3.5" />
                  <span>Delete Model</span>
                </>
              ) : (
                <>
                  <Download className="w-3.5 h-3.5" />
                  <span>Download (Resumable)</span>
                </>
              )}
            </button>
          </StudioCard>
        ))}
      </div>

      {/* Informative Policy Notice for Excluded Models */}
      <StudioCard className="bg-studio-warning-soft border-studio-border-strong">
        <div className="flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-studio-warning shrink-0 mt-0.5" />
          <div className="space-y-1.5 text-xs text-studio-text leading-relaxed">
            <p className="font-semibold">Explicitly Excluded Voice Models (Authenticity & License Policy)</p>
            <ul className="list-disc pl-4 space-y-1 text-studio-muted">
              <li>
                <span className="font-mono text-studio-text">EMTIAZZ/bangladeshi-bangla-tts-vits</span>{" "}
                is excluded because it is a single-speaker <strong>FEMALE</strong> voice (studio
                requires a male Alim narrator).
              </li>
              <li>
                <span className="font-mono text-studio-text">EMTIAZZ/bangladeshi-bangla-tts-xtts-v2</span>{" "}
                is hard-excluded due to its non-commercial Coqui CPML license and ~5.65 GB M1 memory footprint.
              </li>
              <li>
                ElevenLabs <span className="font-mono text-studio-text">eleven_multilingual_v2</span>{" "}
                and <span className="font-mono text-studio-text">eleven_flash_v2_5</span> are excluded — use{" "}
                <span className="font-mono text-studio-text">eleven_v3</span> ONLY for Bengali.
              </li>
            </ul>
          </div>
        </div>
      </StudioCard>
    </div>
  );
}
