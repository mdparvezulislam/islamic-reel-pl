import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Loader2,
  Lock,
  Redo2,
  Sparkles,
  Undo2,
  Wand2,
} from "lucide-react";
import { UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { EmptyState, Pill, SectionTitle, StudioCard } from "../components/StudioUi";

export function ScriptStudioPage() {
  const {
    hadiths,
    selectedHadithId,
    scriptDraft,
    scriptApproved,
    scriptApprovedAt,
    autosaveStatus,
    approvals,
    undoStack,
    redoStack,
    settings,
    isBusyAction,
    setSelectedHadithId,
    updateScriptDraft,
    setAutosaveStatus,
    generateScriptDraft,
    approveScriptLive,
    runOneClickReel,
    undo,
    redo,
  } = useStudioStore();

  const copy = UI_COPY[settings.locale];
  const [engine, setEngine] = useState<"auto" | "ollama" | "gemini">("auto");
  const activeHadith = hadiths.find((h) => h.id === selectedHadithId) ?? hadiths[0];

  // Auto-load natural spoken_script_bn saved for this Hadith when switching selection
  useEffect(() => {
    if (activeHadith?.spoken_script_bn && activeHadith.spoken_script_bn.trim().length > 0) {
      updateScriptDraft(activeHadith.spoken_script_bn, "Load saved natural script");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeHadith?.id]);

  useEffect(() => {
    if (autosaveStatus !== "saving") return;
    const timer = window.setTimeout(() => setAutosaveStatus("saved"), 500);
    return () => window.clearTimeout(timer);
  }, [autosaveStatus, scriptDraft, setAutosaveStatus]);

  if (!activeHadith) {
    return (
      <StudioCard>
        <EmptyState
          icon={<Lock className="w-5 h-5" />}
          title="No Hadith selected"
          description="Extract or import a Hadith into your Vault before writing narration scripts."
        />
      </StudioCard>
    );
  }

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <StudioCard className="p-3.5 sm:p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 min-w-0">
          <select
            aria-label="Select Hadith for script"
            value={activeHadith.id}
            onChange={(e) => setSelectedHadithId(e.target.value)}
            className="min-h-[36px] max-w-[260px] px-2.5 rounded-control text-xs font-bangla bg-studio-bg border border-studio-border text-studio-text"
          >
            {hadiths.map((h) => (
              <option key={h.id} value={h.id}>
                #{h.hadith_number} · {h.book_name_bn} ({h.verification_status})
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={undo}
            disabled={undoStack.length === 0}
            className="inline-flex items-center gap-1 min-h-[36px] px-2.5 rounded-control text-xs border border-studio-border bg-studio-surface hover:bg-studio-elevated disabled:opacity-40"
          >
            <Undo2 className="w-3.5 h-3.5" />
            <span>{copy.undo}</span>
          </button>
          <button
            type="button"
            onClick={redo}
            disabled={redoStack.length === 0}
            className="inline-flex items-center gap-1 min-h-[36px] px-2.5 rounded-control text-xs border border-studio-border bg-studio-surface hover:bg-studio-elevated disabled:opacity-40"
          >
            <Redo2 className="w-3.5 h-3.5" />
            <span>{copy.redo}</span>
          </button>

          <Pill tone={autosaveStatus === "saved" ? "verified" : "warning"}>
            {autosaveStatus === "saved" ? copy.savedLabel : copy.savingLabel}
          </Pill>
          {scriptApproved && (
            <Pill tone="verified">
              <CheckCircle2 className="w-3 h-3" />
              <span>Approved {scriptApprovedAt ?? ""}</span>
            </Pill>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <select
            aria-label="Draft AI engine"
            value={engine}
            onChange={(e) => setEngine(e.target.value as "auto" | "ollama" | "gemini")}
            className="min-h-[36px] px-2 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
          >
            <option value="auto">Auto (Ollama → Gemini)</option>
            <option value="ollama">Local Ollama (0 MB idle)</option>
            <option value="gemini">Gemini Flash Lite</option>
          </select>

          <button
            type="button"
            disabled={isBusyAction}
            onClick={() => void generateScriptDraft(activeHadith.id, engine)}
            className="inline-flex items-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:border-studio-accent disabled:opacity-50"
          >
            {isBusyAction ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5 text-studio-accent" />}
            <span>{copy.regenerate}</span>
          </button>

          <button
            type="button"
            disabled={isBusyAction}
            onClick={() => void approveScriptLive(activeHadith.id, scriptDraft)}
            className="inline-flex items-center gap-1.5 min-h-[36px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>{copy.approve}</span>
          </button>
        </div>
      </StudioCard>

      {/* Split Editorial View */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-stretch">
        <StudioCard className="space-y-4 flex flex-col">
          <SectionTitle
            title="Source Hadith (Read-Only)"
            subtitle="Injected verbatim from SQLite Vault. AI cannot modify text, number, or grade source."
            action={
              <Pill tone={activeHadith.verification_status === "LOCKED" ? "verified" : "warning"}>
                <Lock className="w-3 h-3" />
                <span>{activeHadith.verification_status}</span>
              </Pill>
            }
          />
          <ReferenceBadge
            bookNameBn={activeHadith.book_name_bn}
            hadithNumber={activeHadith.hadith_number}
            grade={activeHadith.grade}
            gradeSource={activeHadith.grade_source}
          />
          <div className="p-4 rounded-control bg-studio-elevated space-y-3 flex-1">
            <p dir="rtl" lang="ar" className="font-arabic text-xl leading-loose text-studio-text text-right">
              {activeHadith.arabic_text}
            </p>
            <hr className="border-studio-border" />
            <p lang="bn" className="font-bangla text-sm leading-relaxed text-studio-text">
              {activeHadith.bangla_translation}
            </p>
            <p className="pt-2 border-t border-studio-border text-[11px] font-mono text-studio-subtle truncate">
              {activeHadith.source_pdf_file} · p.{activeHadith.source_pdf_page} · SHA {activeHadith.sha256_hash.slice(0, 16)}…
            </p>
          </div>
        </StudioCard>

        <StudioCard className="space-y-3 flex flex-col">
          <SectionTitle
            title="Easy Spoken Bangladeshi Script"
            subtitle="Natural everyday words (no stiff book prose). Verbatim Arabic & badge stay locked."
            action={
              <button
                type="button"
                disabled={isBusyAction}
                onClick={() => void runOneClickReel(activeHadith.id)}
                className="inline-flex items-center gap-1 min-h-[30px] px-2.5 rounded-control text-[11px] font-semibold bg-studio-accent-soft text-studio-accent hover:bg-studio-accent hover:text-studio-accent-ink transition-colors"
              >
                <Wand2 className="w-3 h-3" />
                <span>Render Reel</span>
              </button>
            }
          />
          <label htmlFor="script-editor" className="sr-only">
            Bangla narration script
          </label>
          <textarea
            id="script-editor"
            value={scriptDraft}
            onChange={(e) => updateScriptDraft(e.target.value, "Edit script")}
            rows={14}
            lang="bn"
            className="w-full flex-1 min-h-[320px] p-4 rounded-control border border-studio-border bg-studio-bg text-studio-text font-bangla text-[15px] leading-relaxed resize-y"
          />
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-studio-subtle tabular-nums">
            <span>{scriptDraft.trim().split(/\s+/).filter(Boolean).length} words</span>
            <span>Undo history: {undoStack.length}/50</span>
          </div>
        </StudioCard>
      </div>

      {/* Real SQLite Approval History */}
      {approvals.length > 0 && (
        <StudioCard className="space-y-3">
          <SectionTitle
            title={`Recorded Approvals (${approvals.length})`}
            subtitle="Cryptographic SHA-256 snapshot records persisted in SQLite approvals table."
          />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs min-w-[560px]">
              <thead className="border-b border-studio-border text-studio-subtle">
                <tr>
                  <th className="py-2 pr-3 font-medium">Approval ID</th>
                  <th className="py-2 px-3 font-medium">Hadith</th>
                  <th className="py-2 px-3 font-medium">Script Hash</th>
                  <th className="py-2 pl-3 font-medium text-right">Decided</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-studio-border">
                {approvals.slice(0, 6).map((a) => (
                  <tr key={a.approval_id}>
                    <td className="py-2 pr-3 font-mono text-studio-text">{a.approval_id}</td>
                    <td className="py-2 px-3 font-mono text-studio-muted">{a.hadith_id}</td>
                    <td className="py-2 px-3 font-mono text-studio-subtle">
                      {a.script_snapshot_sha256.slice(0, 16)}…
                    </td>
                    <td className="py-2 pl-3 font-mono text-right text-studio-muted tabular-nums">
                      {a.decided_at.replace("T", " ").slice(0, 16)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </StudioCard>
      )}
    </div>
  );
}
