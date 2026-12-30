import * as THREE from "three";
import type { FilmTimeline } from "@islamic-reel-pl/shared-types";

export { THREE };
export type VisualDnaMood = FilmTimeline["visual_dna_mood"];
export type CameraPreset = FilmTimeline["scenes"][number]["camera_preset"];

export interface MoodPalette {
  id: VisualDnaMood;
  label_bn: string;
  skyZenith: string;
  horizonWash: string;
  keyLight: string;
  warmAccent: string;
  shadowGround: string;
  hemisphereIntensity: number;
  keyIntensity: number;
}

export const VISUAL_DNA_MOODS: Record<VisualDnaMood, MoodPalette> = {
  fajr_blue_gold: {
    id: "fajr_blue_gold",
    label_bn: "ফজর — নীল ও সোনালী",
    skyZenith: "#0E1A2B",
    horizonWash: "#2D4C6E",
    keyLight: "#E8B86D",
    warmAccent: "#F6DFB0",
    shadowGround: "#0A0F18",
    hemisphereIntensity: 0.45,
    keyIntensity: 2.1,
  },
  maghrib_amber: {
    id: "maghrib_amber",
    label_bn: "মাগরিব — অ্যাম্বার গোধূলি",
    skyZenith: "#1B111C",
    horizonWash: "#7D3B28",
    keyLight: "#E98B3B",
    warmAccent: "#F8C97A",
    shadowGround: "#0D090E",
    hemisphereIntensity: 0.38,
    keyIntensity: 2.4,
  },
  night_emerald: {
    id: "night_emerald",
    label_bn: "রাত — প্রশান্ত পান্না",
    skyZenith: "#051310",
    horizonWash: "#0D342B",
    keyLight: "#D4A857",
    warmAccent: "#2E8B6E",
    shadowGround: "#030A08",
    hemisphereIntensity: 0.4,
    keyIntensity: 1.85,
  },
};

/**
 * Deterministic Mulberry32 PRNG keyed by per-scene `seed` so renders produce
 * byte-identical particle positions and camera drift across runs.
 */
export function createSeededRng(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface CameraKeyframe {
  position: [number, number, number];
  lookAt: [number, number, number];
  fov: number;
}

export function solveCameraPreset(preset: CameraPreset, progress: number): CameraKeyframe {
  const t = Math.max(0, Math.min(1, progress));
  const ease = t * t * (3 - 2 * t);

  switch (preset) {
    case "slow_push_in":
      return { position: [0, 1.35 - ease * 0.15, 5.2 - ease * 1.1], lookAt: [0, 0.85, 0], fov: 38 };
    case "arch_reveal_glide":
      return { position: [-2.2 + ease * 2.2, 1.25, 4.8 - ease * 0.4], lookAt: [0, 0.9, 0], fov: 40 };
    case "orbital_hero_arc": {
      const angle = (ease - 0.5) * (Math.PI / 5.5);
      return { position: [Math.sin(angle) * 4.4, 1.4, Math.cos(angle) * 4.4], lookAt: [0, 0.85, 0], fov: 38 };
    }
    case "zenith_crane_down":
      return { position: [0, 3.6 - ease * 2.1, 4.2 + ease * 0.4], lookAt: [0, 0.75, 0], fov: 42 };
    case "macro_drift_right":
      return { position: [-0.85 + ease * 1.7, 0.95, 2.85], lookAt: [0, 0.78, 0], fov: 32 };
    case "static_breathing":
    default:
      return {
        position: [Math.sin(t * Math.PI * 2) * 0.06, 1.2 + Math.cos(t * Math.PI * 2) * 0.04, 4.5],
        lookAt: [0, 0.85, 0],
        fov: 38,
      };
  }
}

declare global {
  interface Window {
    __setTime?: (timeSec: number) => void;
    __currentTimeSec?: number;
  }
}

export function registerDeterministicClock(onSeek: (timeSec: number) => void): () => void {
  window.__currentTimeSec = 0;
  window.__setTime = (timeSec: number) => {
    const safe = Number.isFinite(timeSec) && timeSec >= 0 ? timeSec : 0;
    window.__currentTimeSec = safe;
    onSeek(safe);
  };
  return () => {
    delete window.__setTime;
    delete window.__currentTimeSec;
  };
}

export const M1_8GB_RENDER_BUDGET = {
  maxTrianglesPerScene: 120_000,
  shadowMapSize: 1024,
  previewDpr: [1, 1.5] as [number, number],
  exportDpr: 1,
  maxDustParticles: 600,
  bloomLuminanceThreshold: 0.85,
} as const;

/**
 * Generates deterministic golden dust mote coordinates bounded by the M1 8GB
 * particle budget (max 600 particles).
 */
export function createDustParticlePositions(
  count: number,
  seed: number,
  spread: { radius: number; height: number; centerY?: number } = { radius: 3.4, height: 3.8, centerY: 1.4 }
): Float32Array {
  const safeCount = Math.max(0, Math.min(M1_8GB_RENDER_BUDGET.maxDustParticles, Math.floor(count)));
  const positions = new Float32Array(safeCount * 3);
  const rng = createSeededRng(seed ^ 0x9e3779b9);
  const centerY = spread.centerY ?? 1.4;

  for (let i = 0; i < safeCount; i++) {
    const angle = rng() * Math.PI * 2;
    const radial = Math.sqrt(rng()) * spread.radius;
    positions[i * 3] = Math.cos(angle) * radial;
    positions[i * 3 + 1] = centerY + (rng() - 0.5) * spread.height;
    positions[i * 3 + 2] = Math.sin(angle) * radial;
  }

  return positions;
}

export * from "./visualDna";
export * from "./blenderLoader";
