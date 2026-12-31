import { useState } from "react";
import { CheckCircle2, Loader2, Pause, Play, Sparkles } from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { Pill } from "./StudioUi";

interface BookIndexBarProps {
  compact?: boolean;
}

/**
 * Live Serial PDF Book Indexer progress bar & Start / Resume / Pause control.
 * Shown across Hadith Vault, Overview, and Book Library so you always know
 * whether the 858-page serial scan is RUNNING, PAUSED, or COMPLETED.
 */
export function BookIndexBar({ compact = false }: BookIndexBarProps) {
  const {
    books,
    indexProgress,
    hadiths,
    isLiveVault,
    startBookIndexer,
    pauseBookIndexer,
  } = useStudioStore();
  const [batchSize, setBatchSize] = useState(0); // 0 = All remaining pages

  const primaryBook = books[0];
  if (!primaryBook) return null;

  const prog = indexProgress.find((p) => p.pdf_file === primaryBook.file_name);
  const isRunning = prog?.status === "RUNNING";
  const isCompleted = prog?.status === "COMPLETED";
  const totalPages = prog?.total_pages || primaryBook.pages || 858;
  const donePages = prog?.last_completed_page || 0;
  const pct = prog?.pct ?? 0;

  return (
    <section
      aria-label="Serial PDF Indexing Progress"
      className={`studio-card ${compact ? "p-3.5" : "p-4"} space-y-2.5`}
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
        <div className="min-w-0 space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-studio-text truncate font-bangla">
              {primaryBook.title_bn} · PDF Serial Scan
            </span>
            <Pill
              tone={
                isCompleted
                  ? "verified"
                  : isRunning
                    ? "accent"
                    : "warning"
              }
            >
              {isRunning && <Loader2 className="w-3 h-3 animate-spin" />}
              {isCompleted && <CheckCircle2 className="w-3 h-3" />}
              <span>{prog?.status ?? "READY"}</span>
            </Pill>
            <span className="font-mono text-[11px] font-semibold tabular-nums text-studio-text">
              {donePages}/{totalPages}p ({pct.toFixed(1)}%)
            </span>
          </div>
          <p className="text-[11px] text-studio-muted truncate">
            {prog?.last_message ??
              `${hadiths.length} Hadith(s) currently in Vault. Press Start to read remaining pages serially.`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {!isRunning && !isCompleted && (
            <select
              aria-label="Pages per serial run"
              value={batchSize}
              onChange={(e) => setBatchSize(Number(e.target.value))}
              className="min-h-[34px] px-2 rounded-control text-xs font-mono bg-studio-bg border border-studio-border text-studio-text"
            >
              <option value={0}>All remaining</option>
              <option value={25}>25p batch</option>
              <option value={50}>50p batch</option>
              <option value={100}>100p batch</option>
            </select>
          )}

          {isRunning ? (
            <button
              type="button"
              onClick={() => void pauseBookIndexer(primaryBook.file_name)}
              className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold bg-studio-warning-soft text-studio-warning border border-studio-border-strong"
            >
              <Pause className="w-3.5 h-3.5" />
              <span>Pause</span>
            </button>
          ) : (
            <button
              type="button"
              disabled={!isLiveVault || isCompleted}
              onClick={() => void startBookIndexer(primaryBook.file_name, undefined, batchSize)}
              className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
            >
              {donePages > 0 ? <Play className="w-3.5 h-3.5" /> : <Sparkles className="w-3.5 h-3.5" />}
              <span>
                {isCompleted ? "Complete" : donePages > 0 ? "Resume Scan" : "Start Full Scan"}
              </span>
            </button>
          )}
        </div>
      </div>

      <div className="h-2 w-full rounded-full bg-studio-elevated overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${
            isCompleted ? "bg-studio-verified" : "bg-studio-accent"
          }`}
          style={{ width: `${Math.max(1.5, pct)}%` }}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-studio-subtle tabular-nums">
        <span>{hadiths.length} Hadiths in SQLite</span>
        <span>
          {prog ? `${prog.pages_skipped} skipped · ${prog.errors_count} retries/err` : primaryBook.file_name}
        </span>
      </div>
    </section>
  );
}
