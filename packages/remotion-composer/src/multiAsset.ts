import type { FilmTimeline } from "@islamic-reel-pl/shared-types";

type Badge = FilmTimeline["locked_reference_badge"];
type MoodId = FilmTimeline["visual_dna_mood"];

export type PlatformFormatProfile =
  | "shorts_9x16"
  | "long_16x9"
  | "long_4k_uhd"
  | "thumbnail_jpg"
  | "quote_card_png";

export interface PlatformAssetSpec {
  id: PlatformFormatProfile;
  filename: string;
  mimeType: "video/mp4" | "image/jpeg" | "image/png";
  width: number;
  height: number;
  aspectRatio: "9:16" | "16:9" | "4:5";
  fps?: 24 | 30 | 60;
  codec?: "h264_videotoolbox";
  bitrateMbps?: number;
  safeMarginsPx: {
    top: number;
    bottom: number;
    side: number;
  };
  estimatedRenderFactorM1: number;
  m1SpeedWarning?: string;
}

export interface MultiAssetInput {
  hadithId: string;
  angleHash: string;
  platformSet: readonly string[];
  badge: Badge;
  hookHeadlineBn: string;
  arabicText: string;
  banglaExcerpt: string;
  mood: MoodId;
  seed: number;
  fps?: 24 | 30 | 60;
  include4k?: boolean;
}

export interface MultiAssetBundleSpec {
  hadithId: string;
  formatProfileKey: string;
  idempotencySeedString: string;
  mood: MoodId;
  seed: number;
  lockedBadge: Badge;
  assets: PlatformAssetSpec[];
  warnings: string[];
}

const LOCAL_MOOD_COLORS: Record<
  MoodId,
  { zenith: string; horizon: string; key: string; accent: string; ground: string }
> = {
  fajr_blue_gold: {
    zenith: "#0E1A2B",
    horizon: "#2D4C6E",
    key: "#E8B86D",
    accent: "#F6DFB0",
    ground: "#0A0F18",
  },
  maghrib_amber: {
    zenith: "#1B111C",
    horizon: "#7D3B28",
    key: "#E98B3B",
    accent: "#F8C97A",
    ground: "#0D090E",
  },
  night_emerald: {
    zenith: "#051310",
    horizon: "#0D342B",
    key: "#D4A857",
    accent: "#2E8B6E",
    ground: "#030A08",
  },
};

function assertValidLockedBadge(badge: Badge): void {
  if (!badge.grade || !badge.grade.trim()) {
    throw new Error("Authenticity violation: Hadith badge is missing required grade.");
  }
  if (!badge.grade_source || !badge.grade_source.trim()) {
    throw new Error("Authenticity violation: Hadith badge MUST include grade_source (never bare grade).");
  }
  if (!badge.book_name_bn || !badge.book_name_bn.trim() || !badge.hadith_number || !badge.hadith_number.trim()) {
    throw new Error("Authenticity violation: Hadith badge missing book_name_bn or hadith_number.");
  }
}

function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

/** Word-boundary line wrapper safe for Unicode Bangla conjuncts and Arabic harakat. */
function wrapTextByWords(text: string, maxCharsPerLine: number, maxLines: number): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];

  const lines: string[] = [];
  let current = "";

  for (const word of words) {
    const candidate = current ? `${current} ${word}` : word;
    if (candidate.length <= maxCharsPerLine || !current) {
      current = candidate;
    } else {
      lines.push(current);
      current = word;
      if (lines.length >= maxLines) {
        current = "";
        break;
      }
    }
  }

  if (current && lines.length < maxLines) {
    lines.push(current);
  }
  return lines;
}

/**
 * Builds the deterministic "1 Hadith -> 4 Platform Assets" render specification:
 *  1. `video_9x16.mp4`  (1080x1920 Shorts / Reels / TikTok)
 *  2. `video_16x9.mp4`  (1920x1080 YouTube Long / Facebook) + optional 4K UHD with M1 warning
 *  3. `thumbnail.jpg`   (1280x720 high-contrast thumbnail)
 *  4. `quote_card.png`  (1080x1350 social quote card)
 */
export function buildMultiAssetSpec(input: MultiAssetInput): MultiAssetBundleSpec {
  assertValidLockedBadge(input.badge);
  const fps = input.fps ?? 30;
  const warnings: string[] = [];

  const assets: PlatformAssetSpec[] = [
    {
      id: "shorts_9x16",
      filename: "video_9x16.mp4",
      mimeType: "video/mp4",
      width: 1080,
      height: 1920,
      aspectRatio: "9:16",
      fps,
      codec: "h264_videotoolbox",
      bitrateMbps: 12,
      safeMarginsPx: { top: 160, bottom: 340, side: 64 },
      estimatedRenderFactorM1: 1.0,
    },
    {
      id: "long_16x9",
      filename: "video_16x9.mp4",
      mimeType: "video/mp4",
      width: 1920,
      height: 1080,
      aspectRatio: "16:9",
      fps,
      codec: "h264_videotoolbox",
      bitrateMbps: 16,
      safeMarginsPx: { top: 72, bottom: 96, side: 120 },
      estimatedRenderFactorM1: 1.15,
    },
    {
      id: "thumbnail_jpg",
      filename: "thumbnail.jpg",
      mimeType: "image/jpeg",
      width: 1280,
      height: 720,
      aspectRatio: "16:9",
      safeMarginsPx: { top: 48, bottom: 48, side: 64 },
      estimatedRenderFactorM1: 0.08,
    },
    {
      id: "quote_card_png",
      filename: "quote_card.png",
      mimeType: "image/png",
      width: 1080,
      height: 1350,
      aspectRatio: "4:5",
      safeMarginsPx: { top: 88, bottom: 88, side: 80 },
      estimatedRenderFactorM1: 0.1,
    },
  ];

  if (input.include4k) {
    const warning =
      "M1 8GB RAM Warning: 4K UHD (3840x2160) export increases render time ~3.8x and requires tighter WebGL DPR/memory discipline. Prefer 1080p for daily automated batches.";
    warnings.push(warning);
    assets.push({
      id: "long_4k_uhd",
      filename: "video_16x9_4k.mp4",
      mimeType: "video/mp4",
      width: 3840,
      height: 2160,
      aspectRatio: "16:9",
      fps,
      codec: "h264_videotoolbox",
      bitrateMbps: 42,
      safeMarginsPx: { top: 144, bottom: 192, side: 240 },
      estimatedRenderFactorM1: 3.8,
      m1SpeedWarning: warning,
    });
  }

  const normalizedPlatforms = [...input.platformSet].map((p) => p.trim().toLowerCase()).sort().join(",");
  const formatProfileKey = input.include4k ? "4_assets_plus_4k" : "4_assets_standard_1080p";
  const idempotencySeedString = `${input.hadithId}|${input.angleHash}|${normalizedPlatforms}|${formatProfileKey}`;

  return {
    hadithId: input.hadithId,
    formatProfileKey,
    idempotencySeedString,
    mood: input.mood,
    seed: input.seed,
    lockedBadge: input.badge,
    assets,
    warnings,
  };
}

export interface QuoteCardSvgOptions {
  badge: Badge;
  arabicText: string;
  banglaExcerpt: string;
  mood: MoodId;
  width?: number;
  height?: number;
  hookHeadlineBn?: string;
}

/**
 * Generates a self-contained SVG quote card with crisp RTL Arabic (`Amiri`),
 * Bangla (`Hind Siliguri`), sacred geometric border, and the DB-locked Hadith
 * reference pill ALWAYS displaying `grade (grade_source)`.
 */
export function buildQuoteCardSvg(options: QuoteCardSvgOptions): string {
  assertValidLockedBadge(options.badge);

  const width = options.width ?? 1080;
  const height = options.height ?? 1350;
  const colors = LOCAL_MOOD_COLORS[options.mood] ?? LOCAL_MOOD_COLORS.fajr_blue_gold;

  const headlineLines = options.hookHeadlineBn
    ? wrapTextByWords(options.hookHeadlineBn, 32, 2)
    : [];
  const arabicLines = wrapTextByWords(options.arabicText, 34, 4);
  const banglaLines = wrapTextByWords(options.banglaExcerpt, 40, 6);

  const badgeText = `${options.badge.book_name_bn} | হাদিস নং: ${options.badge.hadith_number} | ${options.badge.grade} (${options.badge.grade_source})`;

  const headlineSvg = headlineLines
    .map(
      (line, idx) =>
        `<text x="${width / 2}" y="${220 + idx * 54}" text-anchor="middle" fill="${colors.accent}" font-family="Hind Siliguri, sans-serif" font-size="40" font-weight="700" lang="bn">${escapeXml(line)}</text>`
    )
    .join("\n  ");

  const arabicStartY = headlineLines.length > 0 ? 390 : 320;
  const arabicSvg = arabicLines
    .map(
      (line, idx) =>
        `<text x="${width / 2}" y="${arabicStartY + idx * 78}" text-anchor="middle" direction="rtl" unicode-bidi="isolate" fill="#F6DFB0" font-family="Amiri, serif" font-size="48" font-weight="400" lang="ar">${escapeXml(line)}</text>`
    )
    .join("\n  ");

  const dividerY = arabicStartY + arabicLines.length * 78 + 34;
  const banglaStartY = dividerY + 86;
  const banglaSvg = banglaLines
    .map(
      (line, idx) =>
        `<text x="${width / 2}" y="${banglaStartY + idx * 62}" text-anchor="middle" fill="#FBF6EA" font-family="Hind Siliguri, sans-serif" font-size="38" font-weight="600" lang="bn">${escapeXml(line)}</text>`
    )
    .join("\n  ");

  const badgeY = height - 122;
  const badgeW = Math.min(width - 120, Math.max(540, badgeText.length * 14.2));
  const badgeX = (width - badgeW) / 2;

  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeXml(badgeText)}">
  <defs>
    <linearGradient id="moodBg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="${colors.zenith}" />
      <stop offset="55%" stop-color="${colors.horizon}" />
      <stop offset="100%" stop-color="${colors.ground}" />
    </linearGradient>
    <radialGradient id="topGlow" cx="50%" cy="28%" r="55%">
      <stop offset="0%" stop-color="${colors.key}" stop-opacity="0.28" />
      <stop offset="100%" stop-color="${colors.ground}" stop-opacity="0" />
    </radialGradient>
  </defs>

  <rect width="${width}" height="${height}" fill="url(#moodBg)" />
  <rect width="${width}" height="${height}" fill="url(#topGlow)" />

  <!-- Subtle Islamic geometric frame -->
  <rect x="48" y="48" width="${width - 96}" height="${height - 96}" rx="28" fill="none" stroke="${colors.key}" stroke-opacity="0.5" stroke-width="2" />
  <rect x="64" y="64" width="${width - 128}" height="${height - 128}" rx="20" fill="none" stroke="${colors.accent}" stroke-opacity="0.22" stroke-width="1" />

  <!-- Top eight-point ornamental emblem -->
  <g transform="translate(${width / 2}, 118)" fill="none" stroke="${colors.key}" stroke-width="2">
    <rect x="-18" y="-18" width="36" height="36" />
    <rect x="-18" y="-18" width="36" height="36" transform="rotate(45)" />
  </g>

  ${headlineSvg}
  ${arabicSvg}

  <line x1="${width * 0.34}" y1="${dividerY}" x2="${width * 0.66}" y2="${dividerY}" stroke="${colors.key}" stroke-opacity="0.55" stroke-width="1.5" />

  ${banglaSvg}

  <!-- DB-Locked Hadith Reference Badge (ALWAYS includes grade_source) -->
  <g data-locked-badge="true" data-db-locked="${options.badge.db_locked ? "true" : "false"}">
    <rect x="${badgeX}" y="${badgeY - 38}" width="${badgeW}" height="64" rx="32" fill="rgba(10,12,16,0.82)" stroke="${colors.key}" stroke-opacity="0.72" stroke-width="1.5" />
    <text x="${width / 2}" y="${badgeY + 2}" text-anchor="middle" fill="#F6DFB0" font-family="Hind Siliguri, sans-serif" font-size="24" font-weight="600" lang="bn">${escapeXml(badgeText)}</text>
  </g>
</svg>`;
}

export interface ThumbnailSvgOptions {
  badge: Badge;
  hookHeadlineBn: string;
  mood: MoodId;
  width?: number;
  height?: number;
}

/**
 * Generates a high-contrast 1280x720 SVG thumbnail with locked `grade_source` badge.
 */
export function buildThumbnailSvg(options: ThumbnailSvgOptions): string {
  assertValidLockedBadge(options.badge);
  const width = options.width ?? 1280;
  const height = options.height ?? 720;
  const colors = LOCAL_MOOD_COLORS[options.mood] ?? LOCAL_MOOD_COLORS.fajr_blue_gold;
  const headlineLines = wrapTextByWords(options.hookHeadlineBn, 26, 3);
  const badgeText = `${options.badge.book_name_bn} • ${options.badge.hadith_number} • ${options.badge.grade} (${options.badge.grade_source})`;

  const linesSvg = headlineLines
    .map(
      (line, idx) =>
        `<text x="96" y="${250 + idx * 88}" fill="#FBF6EA" font-family="Hind Siliguri, sans-serif" font-size="68" font-weight="700" lang="bn">${escapeXml(line)}</text>`
    )
    .join("\n  ");

  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeXml(options.hookHeadlineBn)}">
  <defs>
    <linearGradient id="thumbBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="${colors.ground}" />
      <stop offset="58%" stop-color="${colors.zenith}" />
      <stop offset="100%" stop-color="${colors.horizon}" />
    </linearGradient>
    <radialGradient id="beacon" cx="82%" cy="46%" r="48%">
      <stop offset="0%" stop-color="${colors.accent}" stop-opacity="0.45" />
      <stop offset="55%" stop-color="${colors.key}" stop-opacity="0.16" />
      <stop offset="100%" stop-color="${colors.ground}" stop-opacity="0" />
    </radialGradient>
  </defs>
  <rect width="${width}" height="${height}" fill="url(#thumbBg)" />
  <rect width="${width}" height="${height}" fill="url(#beacon)" />
  <rect x="28" y="28" width="${width - 56}" height="${height - 56}" rx="24" fill="none" stroke="${colors.key}" stroke-opacity="0.55" stroke-width="2" />
  <g transform="translate(1030, 360)" fill="none" stroke="${colors.key}" stroke-opacity="0.5" stroke-width="3">
    <rect x="-110" y="-110" width="220" height="220" />
    <rect x="-110" y="-110" width="220" height="220" transform="rotate(45)" />
    <circle cx="0" cy="0" r="64" stroke="${colors.accent}" stroke-opacity="0.72" />
  </g>
  ${linesSvg}
  <g data-locked-badge="true" data-db-locked="${options.badge.db_locked ? "true" : "false"}">
    <rect x="96" y="${height - 132}" width="${Math.min(width - 192, Math.max(460, badgeText.length * 14.5))}" height="58" rx="29" fill="rgba(10,12,16,0.84)" stroke="${colors.key}" stroke-opacity="0.78" stroke-width="1.5" />
    <text x="128" y="${height - 95}" fill="#F6DFB0" font-family="Hind Siliguri, sans-serif" font-size="24" font-weight="600" lang="bn">${escapeXml(badgeText)}</text>
  </g>
</svg>`;
}
