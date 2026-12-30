import React from "react";
import type { FilmTimeline, WordTimings } from "@islamic-reel-pl/shared-types";

export type LockedReferenceBadge = FilmTimeline["locked_reference_badge"];
export type LayoutProfile = FilmTimeline["layout_profile"];
export type WordTimingItem = WordTimings["words"][number];

export interface LockedHadithBadgeProps {
  badge: LockedReferenceBadge;
}

/**
 * Deterministic HTML/CSS Hadith Reference Badge overlay.
 * Hard Rule: ALWAYS fed directly from SQLite-locked record (never LLM output).
 * Hard Rule: ALWAYS renders `grade_source` alongside `grade` (never bare "সহীহ").
 * Never rendered inside WebGL textures so Bangla conjuncts stay crisp.
 */
export const LockedHadithBadge: React.FC<LockedHadithBadgeProps> = ({ badge }) => {
  return (
    <aside
      data-locked-badge="true"
      data-db-locked={badge.db_locked ? "true" : "false"}
      style={{
        display: "inline-flex",
        alignItems: "center",
        flexWrap: "wrap",
        gap: "10px",
        padding: "10px 18px",
        borderRadius: "9999px",
        background: "rgba(10, 12, 16, 0.8)",
        border: "1px solid rgba(212, 168, 87, 0.65)",
        color: "#F6DFB0",
        fontFamily: "'Hind Siliguri', sans-serif",
        fontSize: "24px",
        fontWeight: 600,
        lineHeight: 1.25,
      }}
    >
      <span>{badge.book_name_bn}</span>
      <span style={{ opacity: 0.45 }}>|</span>
      <span>হাদিস নং: {badge.hadith_number}</span>
      <span style={{ opacity: 0.45 }}>|</span>
      <span style={{ color: "#34A87F" }}>
        {badge.grade} ({badge.grade_source})
      </span>
    </aside>
  );
};

export interface BanglaHudOverlayProps {
  badge: LockedReferenceBadge;
  captionBn: string;
  arabicOverlay?: string | null;
  activeTimeMs: number;
  wordTimings: WordTimingItem[];
  layout: LayoutProfile;
}

export const BanglaHudOverlay: React.FC<BanglaHudOverlayProps> = ({
  badge,
  captionBn,
  arabicOverlay,
  activeTimeMs,
  wordTimings,
  layout,
}) => {
  const activeWord = wordTimings.find(
    (w) => activeTimeMs >= w.start_ms && activeTimeMs <= w.end_ms
  )?.word;

  return (
    <div
      data-bangla-hud="true"
      style={{
        position: "absolute",
        inset: 0,
        pointerEvents: "none",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: `${layout.safe_top_px}px ${layout.safe_side_px}px ${layout.safe_bottom_px}px`,
      }}
    >
      <div>
        <LockedHadithBadge badge={badge} />
      </div>

      <div style={{ textAlign: "center" }}>
        {arabicOverlay && (
          <p
            dir="rtl"
            lang="ar"
            style={{
              fontFamily: "'Amiri', serif",
              fontSize: "44px",
              lineHeight: 1.85,
              color: "#F6DFB0",
              margin: "0 0 16px 0",
            }}
          >
            {arabicOverlay}
          </p>
        )}
        <p
          lang="bn"
          data-active-word={activeWord || ""}
          style={{
            fontFamily: "'Hind Siliguri', sans-serif",
            fontSize: layout.width < layout.height ? "44px" : "40px",
            fontWeight: 600,
            lineHeight: 1.35,
            color: "#FFFFFF",
            margin: 0,
          }}
        >
          {captionBn}
        </p>
      </div>
    </div>
  );
};

export * from "./multiAsset";
