import type {
  BeatRole,
  CameraPreset,
  CoreScenePresetId,
  ExtendedScenePresetId,
  IslamicSceneDefinition,
  ScenePresetId,
  SceneVfxParams,
} from "./types";

export type {
  BeatRole,
  CameraPreset,
  CoreScenePresetId,
  ExtendedScenePresetId,
  IslamicSceneDefinition,
  ScenePresetId,
  SceneVfxParams,
};

export const ISLAMIC_SCENE_REGISTRY: Record<ScenePresetId, IslamicSceneDefinition> = {
  rehal_book: {
    id: "rehal_book",
    component_name: "RehalBook",
    title_en: "RehalBook",
    title_bn: "রেহালে উন্মুক্ত হাদিস গ্রন্থ",
    symbolic_meaning: "Illuminated carved wooden Rehal with gently opening sacred text and golden dust motes.",
    recommended_roles: ["hook", "hadith_quote"],
    default_camera: "slow_push_in",
    default_vfx: { god_rays_intensity: 1.1, dust_density: 0.75, bloom_intensity: 0.45, dof_enabled: true },
    schema_core: true,
    schema_fallback_id: "rehal_book",
    ethics_checked: true,
    estimated_triangles: 28_000,
  },
  mashrabiya_arch: {
    id: "mashrabiya_arch",
    component_name: "MashrabiyaLight",
    title_en: "MashrabiyaLight",
    title_bn: "মাশরাবিয়া খিলান ও আলোর রশ্মি",
    symbolic_meaning: "Carved limestone Islamic archway casting geometric lattice shadows with volumetric light shafts.",
    recommended_roles: ["hook", "hadith_quote"],
    default_camera: "arch_reveal_glide",
    default_vfx: { god_rays_intensity: 1.4, dust_density: 0.8, bloom_intensity: 0.48, dof_enabled: false },
    schema_core: true,
    schema_fallback_id: "mashrabiya_arch",
    ethics_checked: true,
    estimated_triangles: 52_000,
  },
  hourglass: {
    id: "hourglass",
    component_name: "HourglassTime",
    title_en: "HourglassTime",
    title_bn: "সোনালী বালুঘড়ি",
    symbolic_meaning: "Brushed brass hourglass conveying the value of fleeting time and urgency of good deeds.",
    recommended_roles: ["example", "dramatic_pause"],
    default_camera: "macro_drift_right",
    default_vfx: { god_rays_intensity: 0.7, dust_density: 0.5, bloom_intensity: 0.38, dof_enabled: true },
    schema_core: true,
    schema_fallback_id: "hourglass",
    ethics_checked: true,
    estimated_triangles: 32_000,
  },
  scale_of_deeds: {
    id: "scale_of_deeds",
    component_name: "ScaleOfDeeds",
    title_en: "ScaleOfDeeds",
    title_bn: "আমলের পাল্লা",
    symbolic_meaning: "Balanced antique brass scale representing sincerity, justice, and weight of deeds.",
    recommended_roles: ["example", "core_lesson"],
    default_camera: "orbital_hero_arc",
    default_vfx: { god_rays_intensity: 0.85, dust_density: 0.6, bloom_intensity: 0.42, dof_enabled: true },
    schema_core: true,
    schema_fallback_id: "scale_of_deeds",
    ethics_checked: true,
    estimated_triangles: 44_000,
  },
  dawn_sky: {
    id: "dawn_sky",
    component_name: "DawnHorizon",
    title_en: "DawnHorizon",
    title_bn: "ভোরের প্রশান্ত আকাশ",
    symbolic_meaning: "Symbolic dawn horizon breaking over quiet terrain — mercy, hope, and new beginnings.",
    recommended_roles: ["core_lesson", "closing"],
    default_camera: "zenith_crane_down",
    default_vfx: { god_rays_intensity: 1.35, dust_density: 0.4, bloom_intensity: 0.5, dof_enabled: false },
    schema_core: true,
    schema_fallback_id: "dawn_sky",
    ethics_checked: true,
    estimated_triangles: 14_000,
  },
  seed_to_tree: {
    id: "seed_to_tree",
    component_name: "SeedToTree",
    title_en: "SeedToTree",
    title_bn: "বীজ থেকে বৃক্ষ",
    symbolic_meaning: "Symbolic olive seed growing steadily into a sheltering tree — Sadaqah Jariyah and lasting good deeds.",
    recommended_roles: ["example", "core_lesson"],
    default_camera: "orbital_hero_arc",
    default_vfx: { god_rays_intensity: 1.0, dust_density: 0.6, bloom_intensity: 0.44, dof_enabled: true },
    schema_core: false,
    schema_fallback_id: "oasis",
    ethics_checked: true,
    estimated_triangles: 38_000,
  },
  oasis: {
    id: "oasis",
    component_name: "DesertOasis",
    title_en: "DesertOasis",
    title_bn: "শান্ত মরূদ্যান",
    symbolic_meaning: "Calm reflective water oasis symbolizing peace of heart, gratitude, and Sadaqah Jariyah.",
    recommended_roles: ["example", "closing"],
    default_camera: "static_breathing",
    default_vfx: { god_rays_intensity: 0.9, dust_density: 0.35, bloom_intensity: 0.35, dof_enabled: false },
    schema_core: true,
    schema_fallback_id: "oasis",
    ethics_checked: true,
    estimated_triangles: 36_000,
  },
  storm_lighthouse: {
    id: "storm_lighthouse",
    component_name: "StormLighthouse",
    title_en: "StormLighthouse",
    title_bn: "ঝড়ে আলোর মিনার",
    symbolic_meaning: "Steadfast minaret beacon sweeping across calm storm swells — guidance, sabr, and Tawakkul.",
    recommended_roles: ["hook", "example", "dramatic_pause"],
    default_camera: "slow_push_in",
    default_vfx: { god_rays_intensity: 1.25, dust_density: 0.72, bloom_intensity: 0.52, dof_enabled: false },
    schema_core: false,
    schema_fallback_id: "dawn_sky",
    ethics_checked: true,
    estimated_triangles: 41_000,
  },
  calligraphy_portal: {
    id: "calligraphy_portal",
    component_name: "CalligraphyPortal",
    title_en: "CalligraphyPortal",
    title_bn: "জ্যামিতিক আলোর তোরণ",
    symbolic_meaning: "Concentric rotating eight-point geometric Rub-el-Hizb portal framing luminous stillness (no WebGL text).",
    recommended_roles: ["hadith_quote", "closing"],
    default_camera: "slow_push_in",
    default_vfx: { god_rays_intensity: 1.2, dust_density: 0.7, bloom_intensity: 0.48, dof_enabled: true },
    schema_core: false,
    schema_fallback_id: "mashrabiya_arch",
    ethics_checked: true,
    estimated_triangles: 48_000,
  },
  educational_diagram: {
    id: "educational_diagram",
    component_name: "EducationalDiagram",
    title_en: "EducationalDiagram",
    title_bn: "শিক্ষামূলক জ্যামিতিক রেখাচিত্র",
    symbolic_meaning: "Clean three-node sacred-geometry schematic paired with HTML HUD Bangla labels.",
    recommended_roles: ["example", "core_lesson"],
    default_camera: "static_breathing",
    default_vfx: { god_rays_intensity: 0.65, dust_density: 0.35, bloom_intensity: 0.36, dof_enabled: false },
    schema_core: false,
    schema_fallback_id: "rehal_book",
    ethics_checked: true,
    estimated_triangles: 22_000,
  },
};

export const SCENE_PRESET_LIST: IslamicSceneDefinition[] = Object.values(ISLAMIC_SCENE_REGISTRY);
export const CORE_SCENE_PRESET_LIST: IslamicSceneDefinition[] = SCENE_PRESET_LIST.filter((s) => s.schema_core);

export function getSceneDefinition(id: ScenePresetId): IslamicSceneDefinition {
  return ISLAMIC_SCENE_REGISTRY[id];
}

/**
 * Maps any of the 10 library scenes back to a `film_timeline.schema.json` v1.0.0
 * core enum value without mutating `packages/shared-types`.
 */
export function toSchemaScenePresetId(id: ScenePresetId): CoreScenePresetId {
  return ISLAMIC_SCENE_REGISTRY[id].schema_fallback_id;
}

export * from "./preview2d";
export * from "./r3fScenes";
