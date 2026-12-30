import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, RefreshCw, ShieldCheck } from "lucide-react";
import type { LiveModelRow } from "../stores/studioStore";
import { apiUrl } from "../lib/apiBase";
import { Pill, SectionTitle, StudioCard, formatBytes } from "../components/StudioUi";

export function ModelManagerPage() {
  const [models, setModels] = useState<LiveModelRow[]>([]);
  const [ollamaRunning, setOllamaRunning] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadModels = async () => {
    setLoading(true);
    try {
      const res = await fetch(apiUrl("/api/models/status"), { cache: "no-store" });
      if (res.ok) {
        const json = await res.json();
        setModels(json.models || []);
        setOllamaRunning(Boolean(json.ollama_running));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadModels();
  }, []);

  return (
    <div className="space-y-5">
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Isolated Local Model Manager"
          subtitle="Live disk & Ollama status check. On-demand workers keep idle RAM at 0 MB."
          action={
            <div className="flex items-center gap-2">
              <Pill tone={ollamaRunning ? "verified" : "neutral"}>
                Ollama {ollamaRunning ? "Running" : "Stopped"}
              </Pill>
              <button
                type="button"
                disabled={loading}
                onClick={() => void loadModels()}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated"
              >
                {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
                <span>Refresh</span>
              </button>
            </div>
          }
        />

        {loading && models.length === 0 ? (
          <div className="py-8 flex items-center justify-center gap-2 text-xs text-studio-muted">
            <Loader2 className="w-4 h-4 animate-spin text-studio-accent" />
            <span>Scanning local model store &amp; Ollama…</span>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {models.map((m) => (
              <article
                key={m.id}
                className="p-4 rounded-card border border-studio-border bg-studio-elevated flex flex-col justify-between gap-3"
              >
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-semibold text-studio-text">{m.display_name}</h3>
                    <Pill tone={m.installed ? "verified" : !ollamaRunning && m.runtime === "ollama" ? "warning" : "neutral"}>
                      {m.installed ? (
                        <>
                          <CheckCircle2 className="w-3 h-3" />
                          <span>Installed</span>
                        </>
                      ) : !ollamaRunning && m.runtime === "ollama" ? (
                        <span>Start Ollama</span>
                      ) : (
                        <span>Not Installed</span>
                      )}
                    </Pill>
                  </div>
                  <p className="text-xs text-studio-muted leading-relaxed">{m.purpose}</p>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Pill tone="accent">
                      <span className="font-mono">{formatBytes(m.size_bytes)}</span>
                    </Pill>
                    <Pill tone={m.commercial_ok ? "verified" : "danger"}>
                      <ShieldCheck className="w-3 h-3" />
                      <span>{m.license}</span>
                    </Pill>
                    <Pill tone="neutral">{m.runtime}</Pill>
                    {m.loaded_in_ram && <Pill tone="warning">Loaded in RAM</Pill>}
                  </div>
                </div>
                <p className="text-[11px] font-mono text-studio-subtle truncate pt-2 border-t border-studio-border">
                  Digest: {m.sha256} · {m.path_hint}
                </p>
              </article>
            ))}
          </div>
        )}
      </StudioCard>

      {/* Excluded Policy Notice */}
      <StudioCard className="bg-studio-warning-soft border-studio-border-strong">
        <div className="flex items-start gap-3">
          <AlertCircle className="w-4 h-4 text-studio-warning shrink-0 mt-0.5" />
          <div className="space-y-1.5 text-xs text-studio-text leading-relaxed">
            <p className="font-semibold">Excluded Voice Models (Authenticity &amp; License Policy)</p>
            <ul className="list-disc pl-4 space-y-1 text-studio-muted">
              <li>
                <code className="font-mono text-studio-text">EMTIAZZ/bangladeshi-bangla-tts-vits</code> — excluded (single-speaker female voice).
              </li>
              <li>
                <code className="font-mono text-studio-text">EMTIAZZ/bangladeshi-bangla-tts-xtts-v2</code> — hard-excluded (non-commercial Coqui license + ~5.65 GB RAM).
              </li>
              <li>
                ElevenLabs <code className="font-mono text-studio-text">eleven_multilingual_v2</code> &amp;{" "}
                <code className="font-mono text-studio-text">eleven_flash_v2_5</code> — excluded (no Bengali support; use{" "}
                <code className="font-mono text-studio-text">eleven_v3</code> only).
              </li>
            </ul>
          </div>
        </div>
      </StudioCard>
    </div>
  );
}
