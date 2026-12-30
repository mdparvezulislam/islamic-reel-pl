import type { FilmTimeline } from "@islamic-reel-pl/shared-types";

export type ScenePresetId = FilmTimeline["scenes"][number]["scene_preset_id"];
export type BeatRole = FilmTimeline["scenes"][number]["beat_role"];
export type CameraPreset = FilmTimeline["scenes"][number]["camera_preset"];
export type SceneVfxParams = FilmTimeline["scenes"][number]["vfx_params"];

export interface IslamicSceneDefinition {
  id: ScenePresetId;
  title_en: string;
  title_bn: string;
  symbolic_meaning: string;
  recommended_roles: BeatRole[];
  default_camera: CameraPreset;
  default_vfx: SceneVfxParams;
  ethics_checked: true;
  estimated_triangles: number;
}

export const ISLAMIC_SCENE_REGISTRY: Record<ScenePresetId, IslamicSceneDefinition> = {
  rehal_book: {
    id: "rehal_book",
    title_en: "RehalBook",
    title_bn: "রেহালে উন্মুক্ত হাদিস গ্রন্থ",
    symbolic_meaning: "Illuminated carved wooden Rehal with gently opening sacred text and golden dust motes.",
    recommended_roles: ["hook", "hadith_quote"],
    default_camera: "slow_push_in",
    default_vfx: { god_rays_intensity: 1.1, dust_density: 0.75, bloom_intensity: 0.45, dof_enabled: true },
    ethics_checked: true,
    estimated_triangles: 28_000,
  },
  hourglass: {
    id: "hourglass",
    title_en: "Hourglass",
    title_bn: "সোনালী বালুঘড়ি",
    symbolic_meaning: "Brushed brass hourglass conveying the value of fleeting time and urgency of good deeds.",
    recommended_roles: ["example", "dramatic_pause"],
    default_camera: "macro_drift_right",
    default_vfx: { god_rays_intensity: 0.7, dust_density: 0.5, bloom_intensity: 0.38, dof_enabled: true },
    ethics_checked: true,
    estimated_triangles: 32_000,
  },
  dawn_sky: {
    id: "dawn_sky",
    title_en: "DawnSky",
    title_bn: "ভোরের প্রশান্ত আকাশ",
    symbolic_meaning: "Symbolic dawn horizon breaking over quiet terrain — mercy, hope, and new beginnings.",
    recommended_roles: ["core_lesson", "closing"],
    default_camera: "zenith_crane_down",
    default_vfx: { god_rays_intensity: 1.35, dust_density: 0.4, bloom_intensity: 0.5, dof_enabled: false },
    ethics_checked: true,
    estimated_triangles: 14_000,
  },
  scale_of_deeds: {
    id: "scale_of_deeds",
    title_en: "ScaleOfDeeds",
    title_bn: "আমলের পাল্লা",
    symbolic_meaning: "Balanced antique brass scale representing sincerity, justice, and weight of deeds.",
    recommended_roles: ["example", "core_lesson"],
    default_camera: "orbital_hero_arc",
    default_vfx: { god_rays_intensity: 0.85, dust_density: 0.6, bloom_intensity: 0.42, dof_enabled: true },
    ethics_checked: true,
    estimated_triangles: 44_000,
  },
  oasis: {
    id: "oasis",
    title_en: "Oasis",
    title_bn: "শান্ত মরূদ্যান",
    symbolic_meaning: "Calm reflective water oasis symbolizing peace of heart, gratitude, and Sadaqah Jariyah.",
    recommended_roles: ["example", "closing"],
    default_camera: "static_breathing",
    default_vfx: { god_rays_intensity: 0.9, dust_density: 0.35, bloom_intensity: 0.35, dof_enabled: false },
    ethics_checked: true,
    estimated_triangles: 36_000,
  },
  mashrabiya_arch: {
    id: "mashrabiya_arch",
    title_en: "MashrabiyaArch",
    title_bn: "মাশরাবিয়া খিলান ও আলোর রশ্মি",
    symbolic_meaning: "Carved limestone Islamic archway casting geometric lattice shadows with volumetric light shafts.",
    recommended_roles: ["hook", "hadith_quote"],
    default_camera: "arch_reveal_glide",
    default_vfx: { god_rays_intensity: 1.4, dust_density: 0.8, bloom_intensity: 0.48, dof_enabled: false },
    ethics_checked: true,
    estimated_triangles: 52_000,
  },
};

export const SCENE_PRESET_LIST: IslamicSceneDefinition[] = Object.values(ISLAMIC_SCENE_REGISTRY);
