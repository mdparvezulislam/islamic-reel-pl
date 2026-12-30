import React, { useEffect } from "react";
import {
  CheckCircle2,
  Lock,
  Redo2,
  RefreshCw,
  Undo2,
} from "lucide-react";
import { UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { DemoBanner, Pill, SectionTitle, StudioCard } from "../components/StudioUi";

export function ScriptStudioPage() {
  const {
    hadiths,
    selectedHadithId,
    scriptDraft,
    scriptApproved,
    scriptApprovedAt,
    autosaveStatus,
    undoStack,
    redoStack,
    settings,
    updateScriptDraft,
    setAutosaveStatus,
    approveScript,
    regenerateScriptDraft,
    undo,
    redo,
  } = useStudioStore();

  const copy = UI_COPY[settings.locale];
  const activeHadith =
    hadiths.find((h) => h.id === selectedHadithId) ?? hadiths[0];

  // Debounced autosave indicator
  useEffect(() => {
    if (autosaveStatus !== "saving") return;
    const timer = window.setTimeout(() => {
      setAutosaveStatus("saved");
    }, 550);
    return () => window.clearTimeout(timer);
  }, [autosaveStatus, scriptDraft, setAutosaveStatus]);

  return (
    <div className="space-y-4">
      <DemoBanner text={copy.demoBanner} />

      {/* Action Toolbar */}
      <StudioCard className="flex flex-wrap items-center justify-between gap-3 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={undo}
            disabled={undoStack.length === 0}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-elevated text-studio-text hover:border-studio-border-strong disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
          >
            <Undo2 className="w-3.5 h-3.5" />
            <span>{copy.undo}</span>
            <span className="font-mono text-[10px] text-studio-subtle">
              ({undoStack.length}/50)
            </span>
          </button>

          <button
            type="button"
            onClick={redo}
            disabled={redoStack.length === 0}
            className="inline-flex items-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-elevated text-studio-text hover:border-studio-border-strong disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
          >
            <Redo2 className="w-3.5 h-3.5" />
            <span>{copy.redo}</span>
          </button>

          <Pill tone={autosaveStatus === "saved" ? "verified" : "warning"}>
            {autosaveStatus === "saved" ? copy.savedLabel : copy.savingLabel}
          </Pill>

          {scriptApproved && (
            <Pill tone="verified">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Approved {scriptApprovedAt ? `at ${scriptApprovedAt}` : ""}</span>
            </Pill>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={regenerateScriptDraft}
            className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface text-studio-text hover:border-studio-accent transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>{copy.regenerate}</span>
          </button>

          <button
            type="button"
            onClick={approveScript}
            className="inline-flex items-center gap-1.5 min-h-[40px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>{copy.approve}</span>
          </button>
        </div>
      </StudioCard>

      {/* Split-Screen Editorial Review */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-stretch">
        {/* Left: Locked Original Hadith & grade_source */}
        <StudioCard className="space-y-4 flex flex-col">
          <SectionTitle
            title="Locked Source Hadith (Read-Only)"
            subtitle="Injected verbatim from SQLite Vault — cannot be altered by LLM."
            action={
              <Pill tone="accent">
                <Lock className="w-3 h-3" />
                <span>DB-LOCKED</span>
              </Pill>
            }
          />

          <ReferenceBadge
            bookNameBn={activeHadith.book_name_bn}
            hadithNumber={activeHadith.hadith_number}
            grade={activeHadith.grade}
            gradeSource={activeHadith.grade_source}
          />

          <div className="p-4 rounded-control border border-studio-border bg-studio-elevated space-y-3 flex-1">
            <p
              dir="rtl"
              lang="ar"
              className="font-arabic text-xl leading-loose text-studio-text text-right"
            >
              {activeHadith.arabic_text}
            </p>
            <hr className="border-studio-border" />
            <p lang="bn" className="font-bangla text-sm leading-relaxed text-studio-text">
              {activeHadith.bangla_translation}
            </p>
            <div className="pt-2 border-t border-studio-border text-[11px] font-mono text-studio-subtle space-y-1">
              <p>Narrator: {activeHadith.narrator_bn}</p>
              <p>
                PDF Source: {activeHadith.source_pdf_file} · Page {activeHadith.source_pdf_page}
              </p>
              <p className="truncate">Snapshot SHA-256: {activeHadith.sha256_hash}</p>
            </div>
          </div>
        </StudioCard>

        {/* Right: Editable Easy Alim Bangla Script */}
        <StudioCard className="space-y-3 flex flex-col">
          <SectionTitle
            title="Easy Alim Bangla Script (Editable)"
            subtitle="Shortcut: Cmd/Ctrl+Z undo, Cmd/Ctrl+Shift+Z redo, Cmd/Ctrl+Enter approve."
          />
          <label htmlFor="script-draft-editor" className="sr-only">
            Easy Alim Bangla Script Editor
          </label>
          <textarea
            id="script-draft-editor"
            value={scriptDraft}
            onChange={(e) => updateScriptDraft(e.target.value, "Edit narration script")}
            rows={14}
            lang="bn"
            className="w-full flex-1 min-h-[320px] p-4 rounded-control border border-studio-border bg-studio-bg text-studio-text font-bangla text-[15px] leading-relaxed resize-y"
          />
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-studio-subtle">
            <span>{scriptDraft.trim().split(/\s+/).filter(Boolean).length} words</span>
            <span>Estimated speech duration: ~22–26s</span>
          </div>
        </StudioCard>
      </div>
    </div>
  );
}
