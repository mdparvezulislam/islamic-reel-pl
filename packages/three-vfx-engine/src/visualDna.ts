import type { FilmTimeline } from "@islamic-reel-pl/shared-types";
import { createSeededRng, VISUAL_DNA_MOODS } from "./index";

export type VisualDnaMoodId = FilmTimeline["visual_dna_mood"];
export type ShotDirectorCameraPreset = FilmTimeline["scenes"][number]["camera_preset"];

export const VISUAL_DNA_MOOD_ORDER: readonly VisualDnaMoodId[] = [
  "fajr_blue_gold",
  "maghrib_amber",
  "night_emerald",
] as const;

export const SHOT_DIRECTOR_CAMERA_ORDER: readonly ShotDirectorCameraPreset[] = [
  "slow_push_in",
  "arch_reveal_glide",
  "orbital_hero_arc",
  "zenith_crane_down",
  "macro_drift_right",
  "static_breathing",
] as const;

/**
 * Rotates Visual DNA color mood across consecutive videos so back-to-back
 * uploads never share the same sky/lighting palette.
 */
export function pickNextVisualDnaMood(
  lastMood: VisualDnaMoodId | null | undefined,
  dayIndex: number
): VisualDnaMoodId {
  const safeDay = Number.isFinite(dayIndex) ? Math.abs(Math.floor(dayIndex)) : 0;
  const count = VISUAL_DNA_MOOD_ORDER.length;

  if (!lastMood) {
    return VISUAL_DNA_MOOD_ORDER[safeDay % count];
  }

  const lastIdx = VISUAL_DNA_MOOD_ORDER.indexOf(lastMood);
  if (lastIdx === -1) {
    return VISUAL_DNA_MOOD_ORDER[safeDay % count];
  }

  // Deterministic step of 1 or 2 based on dayIndex guarantees mood !== lastMood
  // while avoiding a rigid 2-state bounce when dayIndex advances.
  const step = 1 + (safeDay % (count - 1));
  return VISUAL_DNA_MOOD_ORDER[(lastIdx + step) % count];
}

export interface BeatScheduleItem {
  index: number;
  startSec: number;
  endSec: number;
  durationSec: number;
  cameraPreset: ShotDirectorCameraPreset;
  transitionHint: "crossfade" | "light_bloom" | "cut";
  seed: number;
  moodIntensityPulse: number;
  godRaysPulse: number;
  dustDensityPulse: number;
  shotDirectorNote: string;
}

const SHOT_DIRECTOR_NOTES: Record<ShotDirectorCameraPreset, string> = {
  slow_push_in: "Gentle Z-axis dolly (12-18% travel) toward focal object for hook or quote reveal.",
  arch_reveal_glide: "Lateral glide clearing a dark foreground mashrabiya arch into the body.",
  orbital_hero_arc: "Slow 20-35 deg orbital arc around symbolic centerpiece for metaphor depth.",
  zenith_crane_down: "Descending crane from volumetric light shaft to serene closing frame.",
  macro_drift_right: "Tight shallow-DOF macro pan across brass, sand, or parchment edges.",
  static_breathing: "Near-static contemplative frame with +/-1% sine drift for pause or core lesson.",
};

/**
 * Splits a video timeline into deterministic 4.0-5.0s visual beats using
 * rotating shot-director camera moves so consecutive beats always feel fresh.
 * (Handles edge durations cleanly without creating jarring micro-cuts.)
 */
export function buildBeatSchedule(totalDurationSec: number, seed: number): BeatScheduleItem[] {
  const safeTotal = Number.isFinite(totalDurationSec) && totalDurationSec > 0 ? totalDurationSec : 15;
  const rng = createSeededRng(seed);

  // Target beat count keeps average beat duration strictly inside 4.0-5.0s
  // whenever safeTotal >= 4s.
  let beatCount: number;
  if (safeTotal <= 5) {
    beatCount = 1;
  } else {
    const minBeats = Math.ceil(safeTotal / 5.0);
    const maxBeats = Math.max(minBeats, Math.floor(safeTotal / 4.0));
    beatCount = minBeats === maxBeats
      ? minBeats
      : minBeats + Math.floor(rng() * (maxBeats - minBeats + 1));
  }

  // Generate raw durations clamped close to [4.0, 5.0] when possible, then normalize.
  const weights: number[] = [];
  for (let i = 0; i < beatCount; i++) {
    weights.push(4.0 + rng());
  }
  const weightSum = weights.reduce((acc, w) => acc + w, 0);

  const beats: BeatScheduleItem[] = [];
  let cursor = 0;
  let previousCamera: ShotDirectorCameraPreset | null = null;

  for (let i = 0; i < beatCount; i++) {
    const isLast = i === beatCount - 1;
    const rawDuration = (weights[i] / weightSum) * safeTotal;
    const endSec = isLast
      ? Number(safeTotal.toFixed(3))
      : Number((cursor + rawDuration).toFixed(3));
    const startSec = Number(cursor.toFixed(3));
    const durationSec = Number(Math.max(0.1, endSec - startSec).toFixed(3));

    // Pick camera preset deterministically, never repeating the immediately previous move.
    let cameraPreset: ShotDirectorCameraPreset;
    if (i === 0) {
      cameraPreset = rng() < 0.65 ? "slow_push_in" : "arch_reveal_glide";
    } else if (isLast && beatCount > 2) {
      cameraPreset = previousCamera === "zenith_crane_down" ? "static_breathing" : "zenith_crane_down";
    } else {
      const candidates = SHOT_DIRECTOR_CAMERA_ORDER.filter((preset) => preset !== previousCamera);
      cameraPreset = candidates[Math.floor(rng() * candidates.length)];
    }

    previousCamera = cameraPreset;

    const transitionHint: BeatScheduleItem["transitionHint"] =
      i === 0
        ? "light_bloom"
        : isLast
          ? "crossfade"
          : rng() < 0.28
            ? "light_bloom"
            : rng() < 0.72
              ? "crossfade"
              : "cut";

    const beatSeed = Math.floor(rng() * 0x7fffffff) >>> 0;
    const moodIntensityPulse = Number((0.92 + rng() * 0.2).toFixed(3));
    const godRaysPulse = Number((0.75 + rng() * 0.6).toFixed(3));
    const dustDensityPulse = Number((0.45 + rng() * 0.45).toFixed(3));

    beats.push({
      index: i,
      startSec,
      endSec,
      durationSec,
      cameraPreset,
      transitionHint,
      seed: beatSeed,
      moodIntensityPulse,
      godRaysPulse,
      dustDensityPulse,
      shotDirectorNote: SHOT_DIRECTOR_NOTES[cameraPreset],
    });

    cursor = endSec;
  }

  return beats;
}

export interface SolvedMoodAtmosphere {
  mood: VisualDnaMoodId;
  keyIntensity: number;
  hemisphereIntensity: number;
  godRaysIntensity: number;
  dustDensity: number;
  glowFactor: number;
}

/**
 * Deterministic per-frame atmospheric modulation keeping lighting reverent and steady.
 */
export function solveMoodAtmosphereAtTime(
  mood: VisualDnaMoodId,
  timeSec: number,
  beat?: Pick<BeatScheduleItem, "moodIntensityPulse" | "godRaysPulse" | "dustDensityPulse">
): SolvedMoodAtmosphere {
  const palette = VISUAL_DNA_MOODS[mood];
  const breathing = 1 + Math.sin(timeSec * 0.85) * 0.04;
  const moodPulse = beat?.moodIntensityPulse ?? 1;
  const rayPulse = beat?.godRaysPulse ?? 1;
  const dustPulse = beat?.dustDensityPulse ?? 0.6;

  return {
    mood,
    keyIntensity: Number((palette.keyIntensity * breathing * moodPulse).toFixed(3)),
    hemisphereIntensity: Number((palette.hemisphereIntensity * (0.97 + Math.cos(timeSec * 0.5) * 0.03)).toFixed(3)),
    godRaysIntensity: Number((rayPulse * (0.92 + Math.sin(timeSec * 0.65) * 0.08)).toFixed(3)),
    dustDensity: Number(Math.max(0.15, Math.min(1, dustPulse)).toFixed(3)),
    glowFactor: Number((0.88 + Math.sin(timeSec * 1.1) * 0.12).toFixed(3)),
  };
}
