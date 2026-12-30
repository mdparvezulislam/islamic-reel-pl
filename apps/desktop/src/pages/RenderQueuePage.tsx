import { useState } from "react";
import {
  CheckCircle2,
  Download,
  Film,
  FolderOpen,
  Loader2,
  Maximize2,
  Send,
  ShieldCheck,
  Trash2,
  Wand2,
  X,
} from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { apiUrl } from "../lib/apiBase";
import { PosterVideo } from "../components/PosterVideo";
import { EmptyState, Pill, SectionTitle, StudioCard, formatBytes } from "../components/StudioUi";

interface PublishDiag {
  publish_mode: string;
  facebook_token_present: boolean;
  facebook_page_id_set: boolean;
  youtube_client_secrets_exists: boolean;
  youtube_refresh_token_present: boolean;
  missing_for_live: string[];
  facebook_health?: { status: string; name?: string; token_hint?: string };
}

export function RenderQueuePage() {
  const {
    vaultExports,
    cleanupPreview,
    hadiths,
    selectedHadithId,
    publishAttempts,
    pipelineJobs,
    isBusyAction,
    runOneClickReel,
    createPublishDraft,
    deleteExportLive,
    cleanupBrokenExports,
    openVaultPath,
    setNotice,
  } = useStudioStore();

  const [qaModal, setQaModal] = useState<{ jobId: string; url: string } | null>(null);
  const [diag, setDiag] = useState<PublishDiag | null>(null);
  const [checkingFb, setCheckingFb] = useState(false);

  const targetHadith =
    hadiths.find((h) => h.id === selectedHadithId) ??
    hadiths.find((h) => h.verification_status === "LOCKED") ??
    hadiths[0];

  const handleCheckPublish = async (verifyFb: boolean) => {
    setCheckingFb(true);
    try {
      const res = await fetch(apiUrl(`/api/publish/check${verifyFb ? "?verifyFb=1" : ""}`), {
        cache: "no-store",
      });
      if (res.ok) {
        const json = await res.json();
        setDiag(json);
        if (verifyFb && json.facebook_health) {
          setNotice(
            json.facebook_health.status === "ok"
              ? `Facebook token valid: ${json.facebook_health.name} (${json.facebook_health.token_hint})`
              : `Facebook token check: ${json.facebook_health.status}`,
            json.facebook_health.status === "ok" ? "success" : "error"
          );
        }
      }
    } finally {
      setCheckingFb(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Rendered Exports */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title={`Rendered Exports & QA Proofs (${vaultExports.length})`}
          subtitle="Stored in your protected local Vault. Streaming uses HTTP 206 byte ranges with poster previews."
          action={
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  const msg = cleanupPreview?.count
                    ? `Clean ${cleanupPreview.count} broken/orphan video folder(s) and Tier-2 cache? (All valid MP4s stay safe.)`
                    : "Clean Tier-2 cache & any empty/broken export folders? (All valid MP4s stay safe.)";
                  if (window.confirm(msg)) void cleanupBrokenExports();
                }}
                className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated text-studio-text"
              >
                <Trash2 className="w-3.5 h-3.5 text-studio-warning" />
                <span>
                  Cleanup{cleanupPreview && cleanupPreview.count > 0 ? ` (${cleanupPreview.count})` : ""}
                </span>
              </button>
              <button
                type="button"
                disabled={checkingFb}
                onClick={() => void handleCheckPublish(true)}
                className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated"
              >
                {checkingFb ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ShieldCheck className="w-3.5 h-3.5 text-studio-verified" />}
                <span>Check FB &amp; YT</span>
              </button>
              {targetHadith && (
                <button
                  type="button"
                  disabled={isBusyAction}
                  onClick={() => void runOneClickReel(targetHadith.id)}
                  className="inline-flex items-center gap-1.5 min-h-[36px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
                >
                  {isBusyAction ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wand2 className="w-3.5 h-3.5" />}
                  <span>Render #{targetHadith.hadith_number}</span>
                </button>
              )}
            </div>
          }
        />

        {diag && (
          <div className="p-3 rounded-control bg-studio-elevated text-xs flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Pill tone="accent">Mode: {diag.publish_mode.toUpperCase()}</Pill>
              <Pill tone={diag.facebook_token_present ? "verified" : "warning"}>
                FB Token {diag.facebook_token_present ? "OK" : "Missing"}
              </Pill>
              <Pill tone={diag.facebook_page_id_set ? "verified" : "warning"}>
                FB Page ID {diag.facebook_page_id_set ? "Set" : "Missing"}
              </Pill>
              <Pill tone={diag.youtube_refresh_token_present ? "verified" : "warning"}>
                YT Token {diag.youtube_refresh_token_present ? "Ready" : "Pending OAuth"}
              </Pill>
            </div>
            {diag.missing_for_live.length > 0 && (
              <span className="font-mono text-[11px] text-studio-muted">
                Missing for live: {diag.missing_for_live.join(", ")}
              </span>
            )}
          </div>
        )}

        {vaultExports.length === 0 ? (
          <EmptyState
            icon={<Film className="w-5 h-5" />}
            title="No rendered exports yet"
            description="Select a locked Hadith and click Render to produce a 1080×1920 VideoToolbox MP4 with its 16-frame QA proof."
          />
        ) : (
          <div className="space-y-4">
            {vaultExports.map((exp) => (
              <article
                key={exp.job_id}
                className="p-4 rounded-card bg-studio-elevated border border-studio-border grid grid-cols-1 lg:grid-cols-12 gap-4 items-start"
              >
                {/* Media Preview */}
                <div className="lg:col-span-5 grid grid-cols-2 gap-3">
                  <div className="aspect-[9/16] rounded-control overflow-hidden bg-black border border-studio-border">
                    <PosterVideo
                      src={exp.mp4_url}
                      poster={exp.poster_url}
                      label={`Play ${exp.job_id}`}
                    />
                  </div>
                  {exp.qa_thumb_url ? (
                    <button
                      type="button"
                      onClick={() => setQaModal({ jobId: exp.job_id, url: exp.qa_thumb_url! })}
                      className="group relative aspect-[9/16] rounded-control overflow-hidden bg-black border border-studio-border"
                    >
                      <img
                        src={exp.qa_thumb_url}
                        alt={`16-frame QA contact sheet for ${exp.job_id}`}
                        className="w-full h-full object-contain"
                      />
                      <span className="absolute bottom-2 right-2 p-1.5 rounded bg-black/70 text-white opacity-90 group-hover:opacity-100">
                        <Maximize2 className="w-3.5 h-3.5" />
                      </span>
                    </button>
                  ) : (
                    <div className="aspect-[9/16] rounded-control bg-studio-surface border border-studio-border flex items-center justify-center text-[11px] text-studio-subtle p-2 text-center">
                      No QA sheet
                    </div>
                  )}
                </div>

                {/* Details & Actions */}
                <div className="lg:col-span-7 flex flex-col justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-mono text-sm font-semibold text-studio-text">
                        {exp.job_id}
                      </h3>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Pill tone="verified">{formatBytes(exp.mp4_bytes)}</Pill>
                        {exp.duration_sec && <Pill tone="neutral">{exp.duration_sec}s</Pill>}
                        {exp.beat_count ? <Pill tone="neutral">{exp.beat_count} beats</Pill> : null}
                      </div>
                    </div>
                    <p className="text-xs text-studio-muted">
                      Updated {exp.updated_at.replace("T", " ").slice(0, 19)} UTC · 1080×1920 H.264 VideoToolbox · 48 kHz AAC stereo
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <a
                      href={`${exp.mp4_url}?download=1`}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                    >
                      <Download className="w-3.5 h-3.5" />
                      <span>Download MP4</span>
                    </a>
                    {exp.srt_url && (
                      <a
                        href={`${exp.srt_url}?download=1`}
                        className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>SRT</span>
                      </a>
                    )}
                    {exp.rel_path && (
                      <button
                        type="button"
                        onClick={() => void openVaultPath(exp.rel_path!)}
                        className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                      >
                        <FolderOpen className="w-3.5 h-3.5" />
                        <span>Show in Finder</span>
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void createPublishDraft(exp.job_id, "both")}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
                    >
                      <Send className="w-3.5 h-3.5" />
                      <span>Stage Draft Bundle</span>
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete export ${exp.job_id}`}
                      onClick={() => {
                        if (window.confirm(`Delete rendered export "${exp.job_id}" and its QA proof?`)) {
                          void deleteExportLive(exp.job_id);
                        }
                      }}
                      className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 rounded-control text-xs text-studio-muted hover:text-studio-danger hover:bg-studio-danger-soft ml-auto"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      <span className="hidden sm:inline">Delete</span>
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </StudioCard>

      {/* Idempotent Publish Outbox + Pipeline Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-start">
        <StudioCard className="space-y-3">
          <SectionTitle
            title={`Idempotent Publish Outbox (${publishAttempts.length})`}
            subtitle="SHA-256 idempotency_key prevents accidental double-posting across YouTube & Facebook."
          />
          {publishAttempts.length === 0 ? (
            <p className="text-xs text-studio-muted py-2">
              Click <strong>Stage Draft Bundle</strong> on any export to create a draft JSON bundle with Arabic first-comment metadata.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs min-w-[420px]">
                <thead className="border-b border-studio-border text-studio-subtle">
                  <tr>
                    <th className="py-2 pr-2 font-medium">Job</th>
                    <th className="py-2 px-2 font-medium">Platform</th>
                    <th className="py-2 px-2 font-medium">Key</th>
                    <th className="py-2 pl-2 font-medium text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-studio-border">
                  {publishAttempts.map((p) => (
                    <tr key={p.idempotency_key}>
                      <td className="py-2 pr-2 font-mono text-studio-text">{p.job_id}</td>
                      <td className="py-2 px-2 uppercase font-mono text-[11px] text-studio-muted">{p.platform}</td>
                      <td className="py-2 px-2 font-mono text-[11px] text-studio-subtle">
                        {p.idempotency_key.slice(0, 10)}…
                      </td>
                      <td className="py-2 pl-2 text-right">
                        <Pill tone={p.status === "CONFIRMED" ? "verified" : "accent"}>{p.status}</Pill>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </StudioCard>

        <StudioCard className="space-y-3">
          <SectionTitle
            title={`Pipeline Stage Log (${pipelineJobs.length})`}
            subtitle="Content-addressed resumable checkpoints recorded in SQLite."
          />
          {pipelineJobs.length === 0 ? (
            <p className="text-xs text-studio-muted py-2">No recorded pipeline stages yet.</p>
          ) : (
            <ul className="divide-y divide-studio-border text-xs">
              {pipelineJobs.slice(0, 8).map((j) => (
                <li key={`${j.job_id}-${j.stage}`} className="py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-mono text-[11px] font-medium text-studio-text truncate">
                      {j.job_id} · {j.stage}
                    </p>
                    <p className="font-mono text-[10px] text-studio-subtle truncate">
                      hash {j.stage_hash} · {j.updated_at.replace("T", " ").slice(0, 16)}
                    </p>
                  </div>
                  <Pill tone={j.status === "COMPLETED" ? "verified" : j.status === "FAILED" ? "danger" : "neutral"}>
                    {j.status === "COMPLETED" && <CheckCircle2 className="w-3 h-3" />}
                    <span>{j.status}</span>
                  </Pill>
                </li>
              ))}
            </ul>
          )}
        </StudioCard>
      </div>

      {/* Fullscreen QA Contact Sheet Modal */}
      {qaModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`QA Proof ${qaModal.jobId}`}
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: "var(--studio-backdrop)" }}
          onClick={() => setQaModal(null)}
        >
          <div
            className="max-w-3xl w-full max-h-[92vh] flex flex-col rounded-card border border-studio-border bg-studio-surface shadow-studio-pop overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-4 py-3 border-b border-studio-border">
              <span className="font-mono text-xs font-semibold text-studio-text">
                16-Frame QA Proof · {qaModal.jobId}
              </span>
              <button
                type="button"
                aria-label="Close QA proof"
                onClick={() => setQaModal(null)}
                className="p-1.5 rounded hover:bg-studio-elevated text-studio-muted"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 overflow-auto p-3 bg-black flex justify-center">
              <img src={qaModal.url} alt={`QA Proof ${qaModal.jobId}`} className="max-h-[78vh] w-auto object-contain" />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
