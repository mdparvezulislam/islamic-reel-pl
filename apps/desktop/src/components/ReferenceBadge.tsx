import React from "react";
import { Lock } from "lucide-react";

interface ReferenceBadgeProps {
  bookNameBn: string;
  hadithNumber: string;
  grade: string;
  gradeSource: string;
  overlay?: boolean;
}

/**
 * Authenticity-locked reference badge. ALWAYS displays `grade (grade_source)` — never bare grade.
 */
export function ReferenceBadge({
  bookNameBn,
  hadithNumber,
  grade,
  gradeSource,
  overlay = false,
}: ReferenceBadgeProps) {
  if (overlay) {
    return (
      <div className="inline-flex flex-wrap items-center gap-1.5 px-3 py-1.5 rounded-full bg-black/55 backdrop-blur-sm border border-[#e3bc72]/50 text-[#f8e7c2] text-[11px] font-bangla shadow-sm max-w-full">
        <Lock className="w-3 h-3 text-[#e3bc72] shrink-0" aria-hidden="true" />
        <span className="font-semibold">{bookNameBn}</span>
        <span className="opacity-70">·</span>
        <span className="font-mono text-[10px]">{hadithNumber}</span>
        <span className="opacity-70">·</span>
        <span className="font-semibold text-[#f3d18d]">
          {grade} ({gradeSource})
        </span>
      </div>
    );
  }

  return (
    <div className="inline-flex flex-wrap items-center gap-1.5 px-2.5 py-1 rounded-full bg-studio-accent-soft border border-studio-border-strong text-studio-accent text-[11px] font-bangla max-w-full">
      <Lock className="w-3 h-3 shrink-0" aria-hidden="true" />
      <span className="font-semibold text-studio-text">{bookNameBn}</span>
      <span className="text-studio-subtle">·</span>
      <span className="font-mono text-[10px] text-studio-muted">{hadithNumber}</span>
      <span className="text-studio-subtle">·</span>
      <span className="font-semibold">
        {grade} ({gradeSource})
      </span>
    </div>
  );
}
