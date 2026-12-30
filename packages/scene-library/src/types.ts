import type { FilmTimeline } from "@islamic-reel-pl/shared-types";

/** The 6 scene preset IDs currently locked in `film_timeline.schema.json` v1.0.0. */
export type CoreScenePresetId = FilmTimeline["scenes"][number]["scene_preset_id"];

/** Additional modular symbolic Islamic 3D scenes added in the 10-scene library. */
export type ExtendedScenePresetId =
  | "seed_to_tree"
  | "storm_lighthouse"
  | "calligraphy_portal"
  | "educational_diagram";

/** Full union of all 10 modular symbolic Islamic 3D scenes. */
export type ScenePresetId = CoreScenePresetId | ExtendedScenePresetId;

export type BeatRole = FilmTimeline["scenes"][number]["beat_role"];
export type CameraPreset = FilmTimeline["scenes"][number]["camera_preset"];
export type SceneVfxParams = FilmTimeline["scenes"][number]["vfx_params"];

export interface IslamicSceneDefinition {
  id: ScenePresetId;
  component_name: string;
  title_en: string;
  title_bn: string;
  symbolic_meaning: string;
  recommended_roles: BeatRole[];
  default_camera: CameraPreset;
  default_vfx: SceneVfxParams;
  schema_core: boolean;
  schema_fallback_id: CoreScenePresetId;
  ethics_checked: true;
  estimated_triangles: number;
}
