/**
 * Spike 0C — Deterministic Metal WebGL -> stdin -> VideoToolbox Pipe + Bangla/Arabic Shaping Probe.
 *
 * Go/No-Go:
 *   - 0 broken Bangla conjuncts (ক্ষ জ্ঞ ঞ্চ হ্ম ণ্ড ত্র্য)
 *   - 0 broken Arabic harakat (صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ)
 *   - 0 blank frames, 0 console errors
 *   - 100% matching frame SHA-256 across 2 runs with seed=42
 *   - 0 PNG files written to disk
 *   - Render speed >= 8 fps on Mac Mini M1
 */
export const SPIKE_0C_TEST_STRINGS = {
  banglaConjuncts: "ক্ষ জ্ঞ ঞ্চ হ্ম ণ্ড ত্র্য — নিয়তের ওপরই সকল আমল নির্ভরশীল",
  arabicHarakat: "صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ",
  referenceBadge: "সহীহ বুখারী | হাদিস নং: ৬৪১২ | সহীহ (ইমাম বুখারী)",
  seed: 42,
  width: 1080,
  height: 1920,
  durationSec: 5,
  targetMinFps: 8,
} as const;

console.log(JSON.stringify({ spike: "0C_render_pipe_spec", ...SPIKE_0C_TEST_STRINGS }, null, 2));
