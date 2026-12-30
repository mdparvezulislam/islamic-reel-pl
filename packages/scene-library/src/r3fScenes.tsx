import {
  THREE,
  createDustParticlePositions,
  createSeededRng,
  M1_8GB_RENDER_BUDGET,
  VISUAL_DNA_MOODS,
  type VisualDnaMood,
} from "@islamic-reel-pl/three-vfx-engine";
import type { ScenePresetId } from "./types";

export interface SceneBuildContext {
  mood: VisualDnaMood;
  timeSec: number;
  seed: number;
}

export interface R3FMaterialSpec {
  color: string;
  roughness?: number;
  metalness?: number;
  emissive?: string;
  emissiveIntensity?: number;
  transparent?: boolean;
  opacity?: number;
  wireframe?: boolean;
}

export interface R3FMeshDescriptor {
  kind: "mesh";
  name: string;
  geometry:
    | { type: "box"; args: [number, number, number] }
    | { type: "cylinder"; args: [number, number, number, number?] }
    | { type: "cone"; args: [number, number, number?] }
    | { type: "sphere"; args: [number, number?, number?] }
    | { type: "torus"; args: [number, number, number?, number?] }
    | { type: "plane"; args: [number, number] }
    | { type: "ring"; args: [number, number, number?] };
  position: [number, number, number];
  rotation?: [number, number, number];
  scale?: [number, number, number];
  material: R3FMaterialSpec;
  castShadow?: boolean;
  receiveShadow?: boolean;
}

export interface R3FLightDescriptor {
  kind: "directionalLight" | "hemisphereLight" | "pointLight";
  name: string;
  color: string;
  groundColor?: string;
  intensity: number;
  position?: [number, number, number];
  castShadow?: boolean;
  shadowMapSize?: number;
}

export interface R3FPointsDescriptor {
  kind: "points";
  name: string;
  color: string;
  size: number;
  opacity: number;
  positions: Float32Array;
}

export type R3FNodeDescriptor = R3FMeshDescriptor | R3FLightDescriptor | R3FPointsDescriptor;

export interface R3FSceneDescriptor {
  sceneId: ScenePresetId;
  componentName: string;
  mood: VisualDnaMood;
  seed: number;
  ethicsChecked: true;
  containsWebGLText: false;
  estimatedTriangles: number;
  withinM1Budget: boolean;
  nodes: R3FNodeDescriptor[];
}

export interface SymbolicR3FSceneComponent {
  id: ScenePresetId;
  componentName: string;
  estimatedTriangles: number;
  ethicsChecked: true;
  buildDescriptor: (ctx: SceneBuildContext) => R3FSceneDescriptor;
  buildThreeGroup: (ctx: SceneBuildContext) => THREE.Group;
}

const WOOD_DARK = "#3E2618";
const PARCHMENT = "#F2E3C4";
const STONE_WARM = "#8F7B63";

function baseLightingNodes(mood: VisualDnaMood, timeSec: number, seed: number, dustCount: number): R3FNodeDescriptor[] {
  const palette = VISUAL_DNA_MOODS[mood];
  const breathe = 1 + Math.sin(timeSec * 0.85) * 0.04;
  return [
    {
      kind: "hemisphereLight",
      name: "hemisphere_bounce",
      color: palette.horizonWash,
      groundColor: palette.shadowGround,
      intensity: palette.hemisphereIntensity,
    },
    {
      kind: "directionalLight",
      name: "key_directional",
      color: palette.keyLight,
      intensity: Number((palette.keyIntensity * breathe).toFixed(3)),
      position: [4.2, 5.4, 3.8],
      castShadow: true,
      shadowMapSize: M1_8GB_RENDER_BUDGET.shadowMapSize,
    },
    {
      kind: "points",
      name: "golden_dust_motes",
      color: palette.warmAccent,
      size: 0.032,
      opacity: 0.65,
      positions: createDustParticlePositions(dustCount, seed, { radius: 3.2, height: 3.6, centerY: 1.5 }),
    },
  ];
}

function createGeometryFromSpec(spec: R3FMeshDescriptor["geometry"]): THREE.BufferGeometry {
  switch (spec.type) {
    case "box":
      return new THREE.BoxGeometry(spec.args[0], spec.args[1], spec.args[2]);
    case "cylinder":
      return new THREE.CylinderGeometry(spec.args[0], spec.args[1], spec.args[2], spec.args[3] ?? 24);
    case "cone":
      return new THREE.ConeGeometry(spec.args[0], spec.args[1], spec.args[2] ?? 24);
    case "sphere":
      return new THREE.SphereGeometry(spec.args[0], spec.args[1] ?? 24, spec.args[2] ?? 16);
    case "torus":
      return new THREE.TorusGeometry(spec.args[0], spec.args[1], spec.args[2] ?? 14, spec.args[3] ?? 32);
    case "plane":
      return new THREE.PlaneGeometry(spec.args[0], spec.args[1]);
    case "ring":
      return new THREE.RingGeometry(spec.args[0], spec.args[1], spec.args[2] ?? 32);
  }
}

function materializeDescriptorToGroup(descriptor: R3FSceneDescriptor): THREE.Group {
  const group = new THREE.Group();
  group.name = `scene_${descriptor.sceneId}`;
  group.userData = {
    sceneId: descriptor.sceneId,
    componentName: descriptor.componentName,
    mood: descriptor.mood,
    seed: descriptor.seed,
    ethicsChecked: descriptor.ethicsChecked,
    containsWebGLText: false,
    estimatedTriangles: descriptor.estimatedTriangles,
  };

  for (const node of descriptor.nodes) {
    if (node.kind === "mesh") {
      const geometry = createGeometryFromSpec(node.geometry);
      const material = new THREE.MeshStandardMaterial({
        color: node.material.color,
        roughness: node.material.roughness ?? 0.55,
        metalness: node.material.metalness ?? 0.15,
        emissive: node.material.emissive ?? "#000000",
        emissiveIntensity: node.material.emissiveIntensity ?? 0,
        transparent: node.material.transparent ?? false,
        opacity: node.material.opacity ?? 1,
        wireframe: node.material.wireframe ?? false,
      });
      const mesh = new THREE.Mesh(geometry, material);
      mesh.name = node.name;
      mesh.position.set(node.position[0], node.position[1], node.position[2]);
      if (node.rotation) mesh.rotation.set(node.rotation[0], node.rotation[1], node.rotation[2]);
      if (node.scale) mesh.scale.set(node.scale[0], node.scale[1], node.scale[2]);
      mesh.castShadow = Boolean(node.castShadow);
      mesh.receiveShadow = Boolean(node.receiveShadow);
      group.add(mesh);
    } else if (node.kind === "points") {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute("position", new THREE.BufferAttribute(node.positions, 3));
      const material = new THREE.PointsMaterial({
        color: node.color,
        size: node.size,
        transparent: true,
        opacity: node.opacity,
        depthWrite: false,
      });
      const points = new THREE.Points(geometry, material);
      points.name = node.name;
      group.add(points);
    } else if (node.kind === "hemisphereLight") {
      const light = new THREE.HemisphereLight(node.color, node.groundColor ?? "#111111", node.intensity);
      light.name = node.name;
      group.add(light);
    } else if (node.kind === "directionalLight") {
      const light = new THREE.DirectionalLight(node.color, node.intensity);
      light.name = node.name;
      if (node.position) light.position.set(node.position[0], node.position[1], node.position[2]);
      if (node.castShadow) {
        light.castShadow = true;
        const size = Math.min(M1_8GB_RENDER_BUDGET.shadowMapSize, node.shadowMapSize ?? M1_8GB_RENDER_BUDGET.shadowMapSize);
        light.shadow.mapSize.set(size, size);
      }
      group.add(light);
    } else if (node.kind === "pointLight") {
      const light = new THREE.PointLight(node.color, node.intensity, 12, 2);
      light.name = node.name;
      if (node.position) light.position.set(node.position[0], node.position[1], node.position[2]);
      group.add(light);
    }
  }

  return group;
}

function makeSceneComponent(
  id: ScenePresetId,
  componentName: string,
  estimatedTriangles: number,
  buildNodes: (ctx: SceneBuildContext) => R3FNodeDescriptor[]
): SymbolicR3FSceneComponent {
  const buildDescriptor = (ctx: SceneBuildContext): R3FSceneDescriptor => ({
    sceneId: id,
    componentName,
    mood: ctx.mood,
    seed: ctx.seed,
    ethicsChecked: true,
    containsWebGLText: false,
    estimatedTriangles,
    withinM1Budget: estimatedTriangles <= M1_8GB_RENDER_BUDGET.maxTrianglesPerScene,
    nodes: buildNodes(ctx),
  });

  return {
    id,
    componentName,
    estimatedTriangles,
    ethicsChecked: true,
    buildDescriptor,
    buildThreeGroup: (ctx) => materializeDescriptorToGroup(buildDescriptor(ctx)),
  };
}

// 1. RehalBook (rehal_book)
export const RehalBook = makeSceneComponent("rehal_book", "RehalBook", 28_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const floatY = Math.sin(timeSec * 0.9) * 0.03;
  return [
    ...baseLightingNodes(mood, timeSec, seed, 360),
    {
      kind: "mesh",
      name: "sanctuary_floor",
      geometry: { type: "cylinder", args: [5.5, 5.5, 0.12, 48] },
      position: [0, -0.06, 0],
      material: { color: palette.shadowGround, roughness: 0.9, metalness: 0.05 },
      receiveShadow: true,
    },
    {
      kind: "mesh",
      name: "rehal_leg_left",
      geometry: { type: "box", args: [1.5, 0.08, 0.72] },
      position: [0, 0.42, 0],
      rotation: [0, 0, Math.PI / 5.2],
      material: { color: WOOD_DARK, roughness: 0.65, metalness: 0.1 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "rehal_leg_right",
      geometry: { type: "box", args: [1.5, 0.08, 0.72] },
      position: [0, 0.42, 0],
      rotation: [0, 0, -Math.PI / 5.2],
      material: { color: WOOD_DARK, roughness: 0.65, metalness: 0.1 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "book_page_left",
      geometry: { type: "box", args: [0.85, 0.05, 0.68] },
      position: [-0.36, 0.74 + floatY, 0],
      rotation: [0, 0, -0.48],
      material: { color: PARCHMENT, roughness: 0.8, emissive: palette.warmAccent, emissiveIntensity: 0.18 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "book_page_right",
      geometry: { type: "box", args: [0.85, 0.05, 0.68] },
      position: [0.36, 0.74 + floatY, 0],
      rotation: [0, 0, 0.48],
      material: { color: PARCHMENT, roughness: 0.8, emissive: palette.warmAccent, emissiveIntensity: 0.18 },
      castShadow: true,
    },
    {
      kind: "pointLight",
      name: "parchment_glow",
      color: palette.warmAccent,
      intensity: 1.6,
      position: [0, 1.35 + floatY, 0.2],
    },
  ];
});

// 2. MashrabiyaLight (mashrabiya_arch)
export const MashrabiyaLight = makeSceneComponent("mashrabiya_arch", "MashrabiyaLight", 52_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const nodes: R3FNodeDescriptor[] = [
    ...baseLightingNodes(mood, timeSec, seed, 420),
    {
      kind: "mesh",
      name: "courtyard_floor",
      geometry: { type: "plane", args: [12, 12] },
      position: [0, 0, 0],
      rotation: [-Math.PI / 2, 0, 0],
      material: { color: palette.shadowGround, roughness: 0.92 },
      receiveShadow: true,
    },
    {
      kind: "mesh",
      name: "arch_pillar_left",
      geometry: { type: "box", args: [0.45, 3.4, 0.5] },
      position: [-1.45, 1.7, -1.2],
      material: { color: STONE_WARM, roughness: 0.82 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "arch_pillar_right",
      geometry: { type: "box", args: [0.45, 3.4, 0.5] },
      position: [1.45, 1.7, -1.2],
      material: { color: STONE_WARM, roughness: 0.82 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "arch_crown",
      geometry: { type: "torus", args: [1.45, 0.22, 14, 32] },
      position: [0, 2.55, -1.2],
      material: { color: palette.keyLight, roughness: 0.45, metalness: 0.65 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "volumetric_shaft",
      geometry: { type: "cone", args: [2.4, 5.2, 24] },
      position: [0.25 + Math.sin(timeSec * 0.35) * 0.12, 2.2, 0.35],
      rotation: [0.18, 0, -0.22],
      material: {
        color: palette.warmAccent,
        emissive: palette.keyLight,
        emissiveIntensity: 0.65,
        transparent: true,
        opacity: 0.11,
      },
    },
  ];
  return nodes;
});

// 3. HourglassTime (hourglass)
export const HourglassTime = makeSceneComponent("hourglass", "HourglassTime", 32_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const progress = 0.2 + ((timeSec * 0.08) % 0.65);
  return [
    ...baseLightingNodes(mood, timeSec, seed, 280),
    {
      kind: "mesh",
      name: "hourglass_base_plate",
      geometry: { type: "cylinder", args: [0.85, 0.92, 0.14, 32] },
      position: [0, 0.07, 0],
      material: { color: palette.keyLight, roughness: 0.32, metalness: 0.82 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "hourglass_top_plate",
      geometry: { type: "cylinder", args: [0.92, 0.85, 0.14, 32] },
      position: [0, 2.28, 0],
      material: { color: palette.keyLight, roughness: 0.32, metalness: 0.82 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "hourglass_lower_bulb",
      geometry: { type: "cone", args: [0.68, 1.05, 28] },
      position: [0, 0.64, 0],
      material: { color: palette.warmAccent, transparent: true, opacity: 0.22, roughness: 0.12 },
    },
    {
      kind: "mesh",
      name: "hourglass_upper_bulb",
      geometry: { type: "cone", args: [0.68, 1.05, 28] },
      position: [0, 1.72, 0],
      rotation: [Math.PI, 0, 0],
      material: { color: palette.warmAccent, transparent: true, opacity: 0.22, roughness: 0.12 },
    },
    {
      kind: "mesh",
      name: "hourglass_sand_lower",
      geometry: { type: "cone", args: [0.58 * progress, 0.72 * progress, 24] },
      position: [0, 0.14 + 0.36 * progress, 0],
      material: { color: palette.warmAccent, roughness: 0.85, emissive: palette.keyLight, emissiveIntensity: 0.2 },
    },
    {
      kind: "mesh",
      name: "hourglass_sand_stream",
      geometry: { type: "cylinder", args: [0.018, 0.018, 0.85, 10] },
      position: [0, 0.78, 0],
      material: { color: palette.warmAccent, emissive: palette.warmAccent, emissiveIntensity: 0.75 },
    },
  ];
});

// 4. ScaleOfDeeds (scale_of_deeds)
export const ScaleOfDeeds = makeSceneComponent("scale_of_deeds", "ScaleOfDeeds", 44_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const tilt = Math.sin(timeSec * 0.85) * 0.1;
  const beamSpan = 1.45;
  return [
    ...baseLightingNodes(mood, timeSec, seed, 320),
    {
      kind: "mesh",
      name: "scale_pedestal",
      geometry: { type: "cylinder", args: [0.65, 0.78, 0.2, 32] },
      position: [0, 0.1, 0],
      material: { color: WOOD_DARK, roughness: 0.65, metalness: 0.1 },
    },
    {
      kind: "mesh",
      name: "scale_column",
      geometry: { type: "cylinder", args: [0.08, 0.11, 2.1, 24] },
      position: [0, 1.15, 0],
      material: { color: palette.keyLight, roughness: 0.3, metalness: 0.85 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "scale_beam",
      geometry: { type: "box", args: [beamSpan * 2, 0.08, 0.1] },
      position: [0, 2.18, 0],
      rotation: [0, 0, tilt],
      material: { color: palette.keyLight, roughness: 0.3, metalness: 0.85 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "scale_pan_left",
      geometry: { type: "cylinder", args: [0.46, 0.3, 0.12, 24] },
      position: [-Math.cos(tilt) * beamSpan, 1.18 - Math.sin(tilt) * beamSpan, 0],
      material: { color: palette.warmAccent, roughness: 0.35, metalness: 0.8 },
    },
    {
      kind: "mesh",
      name: "scale_pan_right",
      geometry: { type: "cylinder", args: [0.46, 0.3, 0.12, 24] },
      position: [Math.cos(tilt) * beamSpan, 1.18 + Math.sin(tilt) * beamSpan, 0],
      material: { color: palette.warmAccent, roughness: 0.35, metalness: 0.8 },
    },
  ];
});

// 5. DawnHorizon (dawn_sky)
export const DawnHorizon = makeSceneComponent("dawn_sky", "DawnHorizon", 14_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const sunY = 0.85 + Math.sin(timeSec * 0.25) * 0.18;
  return [
    ...baseLightingNodes(mood, timeSec, seed, 260),
    {
      kind: "mesh",
      name: "dawn_sun_disk",
      geometry: { type: "sphere", args: [1.15, 28, 20] },
      position: [0, sunY, -6.5],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 1.1, roughness: 0.2 },
    },
    {
      kind: "mesh",
      name: "dune_ridge_far",
      geometry: { type: "plane", args: [18, 6] },
      position: [0, -0.2, -3.5],
      rotation: [-Math.PI / 2.2, 0, 0],
      material: { color: palette.horizonWash, roughness: 0.95 },
    },
    {
      kind: "mesh",
      name: "dune_ridge_near",
      geometry: { type: "plane", args: [14, 5] },
      position: [0, -0.35, -0.6],
      rotation: [-Math.PI / 2.1, 0, 0],
      material: { color: palette.shadowGround, roughness: 0.98 },
      receiveShadow: true,
    },
  ];
});

// 6. SeedToTree (seed_to_tree)
export const SeedToTree = makeSceneComponent("seed_to_tree", "SeedToTree", 38_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const rng = createSeededRng(seed ^ 0x4b77);
  const growth = Math.max(0.45, Math.min(1, 0.55 + Math.sin(timeSec * 0.35) * 0.25 + 0.2));
  const nodes: R3FNodeDescriptor[] = [
    ...baseLightingNodes(mood, timeSec, seed, 340),
    {
      kind: "mesh",
      name: "earth_mound",
      geometry: { type: "sphere", args: [1.5, 24, 16] },
      position: [0, -1.15, 0],
      scale: [1.2, 0.85, 1.2],
      material: { color: palette.shadowGround, roughness: 0.95 },
      receiveShadow: true,
    },
    {
      kind: "mesh",
      name: "glowing_seed_core",
      geometry: { type: "sphere", args: [0.16, 18, 14] },
      position: [0, 0.08, 0.12],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 0.9 },
    },
    {
      kind: "mesh",
      name: "olive_trunk",
      geometry: { type: "cylinder", args: [0.09 * growth, 0.18 * growth, 1.85 * growth, 14] },
      position: [0, 0.92 * growth, 0],
      material: { color: WOOD_DARK, roughness: 0.85 },
      castShadow: true,
    },
  ];

  for (let i = 0; i < 6; i++) {
    const angle = (i / 6) * Math.PI * 2 + rng() * 0.35;
    const rad = 0.55 + rng() * 0.45;
    nodes.push({
      kind: "mesh",
      name: `canopy_cluster_${i}`,
      geometry: { type: "sphere", args: [(0.42 + rng() * 0.2) * growth, 16, 12] },
      position: [Math.cos(angle) * rad * growth, (1.65 + rng() * 0.45) * growth, Math.sin(angle) * rad * growth],
      material: { color: i % 2 === 0 ? "#2E8B6E" : palette.keyLight, roughness: 0.72 },
    });
  }
  return nodes;
});

// 7. DesertOasis (oasis)
export const DesertOasis = makeSceneComponent("oasis", "DesertOasis", 36_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const rippleScale = 1 + Math.sin(timeSec * 0.7) * 0.08;
  return [
    ...baseLightingNodes(mood, timeSec, seed, 240),
    {
      kind: "mesh",
      name: "oasis_water_plane",
      geometry: { type: "cylinder", args: [3.2, 3.2, 0.08, 40] },
      position: [0, 0.0, 0],
      material: { color: palette.horizonWash, roughness: 0.12, metalness: 0.45, transparent: true, opacity: 0.9 },
      receiveShadow: true,
    },
    {
      kind: "mesh",
      name: "oasis_ripple_ring",
      geometry: { type: "ring", args: [0.8 * rippleScale, 0.88 * rippleScale, 40] },
      position: [0, 0.05, 0],
      rotation: [-Math.PI / 2, 0, 0],
      material: { color: palette.warmAccent, emissive: palette.warmAccent, emissiveIntensity: 0.45, transparent: true, opacity: 0.48 },
    },
    {
      kind: "mesh",
      name: "oasis_lantern_left",
      geometry: { type: "cylinder", args: [0.16, 0.2, 0.42, 8] },
      position: [-2.1, 0.24, -0.6],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 0.85 },
    },
    {
      kind: "mesh",
      name: "oasis_lantern_right",
      geometry: { type: "cylinder", args: [0.16, 0.2, 0.42, 8] },
      position: [2.1, 0.24, -0.6],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 0.85 },
    },
  ];
});

// 8. StormLighthouse (storm_lighthouse)
export const StormLighthouse = makeSceneComponent("storm_lighthouse", "StormLighthouse", 41_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const sweepYaw = Math.sin(timeSec * 0.9) * 0.65;
  return [
    ...baseLightingNodes(mood, timeSec, seed, 480),
    {
      kind: "mesh",
      name: "storm_sea_surface",
      geometry: { type: "plane", args: [16, 16] },
      position: [0, 0, 0],
      rotation: [-Math.PI / 2, 0, 0],
      material: { color: palette.horizonWash, roughness: 0.25, metalness: 0.35 },
    },
    {
      kind: "mesh",
      name: "minaret_tower",
      geometry: { type: "cylinder", args: [0.28, 0.56, 3.0, 20] },
      position: [0, 1.5, -1.2],
      material: { color: STONE_WARM, roughness: 0.85 },
      castShadow: true,
    },
    {
      kind: "mesh",
      name: "beacon_lantern_core",
      geometry: { type: "sphere", args: [0.26, 20, 16] },
      position: [0, 3.15, -1.2],
      material: { color: palette.warmAccent, emissive: palette.warmAccent, emissiveIntensity: 1.4 },
    },
    {
      kind: "mesh",
      name: "beacon_beam_left",
      geometry: { type: "cone", args: [0.85, 5.4, 20] },
      position: [-2.4, 3.15, -1.2],
      rotation: [0, sweepYaw, -Math.PI / 2],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 0.8, transparent: true, opacity: 0.16 },
    },
    {
      kind: "mesh",
      name: "beacon_beam_right",
      geometry: { type: "cone", args: [0.85, 5.4, 20] },
      position: [2.4, 3.15, -1.2],
      rotation: [0, sweepYaw, Math.PI / 2],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 0.8, transparent: true, opacity: 0.16 },
    },
  ];
});

// 9. CalligraphyPortal (calligraphy_portal) — pure sacred geometry, zero glyphs
export const CalligraphyPortal = makeSceneComponent("calligraphy_portal", "CalligraphyPortal", 48_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const nodes: R3FNodeDescriptor[] = [
    ...baseLightingNodes(mood, timeSec, seed, 400),
    {
      kind: "mesh",
      name: "portal_inner_light",
      geometry: { type: "sphere", args: [0.55, 24, 18] },
      position: [0, 1.35, -1.6],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 1.2 },
    },
  ];
  for (let i = 0; i < 4; i++) {
    const dir = i % 2 === 0 ? 1 : -1;
    nodes.push({
      kind: "mesh",
      name: `portal_geometric_ring_${i}`,
      geometry: { type: "torus", args: [0.9 + i * 0.42, 0.045, 12, 8] },
      position: [0, 1.35, -1.2 + i * 0.25],
      rotation: [0, 0, timeSec * 0.18 * dir + i * (Math.PI / 8)],
      material: { color: i === 0 ? palette.warmAccent : palette.keyLight, roughness: 0.28, metalness: 0.82 },
    });
  }
  return nodes;
});

// 10. EducationalDiagram (educational_diagram) — zero WebGL text; HTML HUD holds Bangla labels
export const EducationalDiagram = makeSceneComponent("educational_diagram", "EducationalDiagram", 22_000, ({ mood, timeSec, seed }) => {
  const palette = VISUAL_DNA_MOODS[mood];
  const pulse = 1 + Math.sin(timeSec * 1.4) * 0.06;
  return [
    ...baseLightingNodes(mood, timeSec, seed, 240),
    {
      kind: "mesh",
      name: "diagram_node_cause",
      geometry: { type: "torus", args: [0.46, 0.055, 12, 28] },
      position: [-1.45, 1.0, 0],
      rotation: [0, 0, timeSec * 0.22],
      material: { color: palette.keyLight, roughness: 0.3, metalness: 0.82 },
    },
    {
      kind: "mesh",
      name: "diagram_node_reflection",
      geometry: { type: "torus", args: [0.58 * pulse, 0.065, 12, 28] },
      position: [0, 1.75, 0],
      rotation: [0, 0, -timeSec * 0.22],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 0.45, roughness: 0.25, metalness: 0.85 },
    },
    {
      kind: "mesh",
      name: "diagram_node_action",
      geometry: { type: "torus", args: [0.46, 0.055, 12, 28] },
      position: [1.45, 1.0, 0],
      rotation: [0, 0, timeSec * 0.22],
      material: { color: palette.keyLight, roughness: 0.3, metalness: 0.82 },
    },
    {
      kind: "mesh",
      name: "diagram_connector_arc",
      geometry: { type: "torus", args: [1.48, 0.025, 10, 40] },
      position: [0, 0.65, -0.08],
      material: { color: palette.warmAccent, emissive: palette.keyLight, emissiveIntensity: 0.35, transparent: true, opacity: 0.6 },
    },
  ];
});

export const R3F_SCENE_DESCRIPTORS: Record<ScenePresetId, SymbolicR3FSceneComponent> = {
  rehal_book: RehalBook,
  mashrabiya_arch: MashrabiyaLight,
  hourglass: HourglassTime,
  scale_of_deeds: ScaleOfDeeds,
  dawn_sky: DawnHorizon,
  seed_to_tree: SeedToTree,
  oasis: DesertOasis,
  storm_lighthouse: StormLighthouse,
  calligraphy_portal: CalligraphyPortal,
  educational_diagram: EducationalDiagram,
};

export function buildR3FSceneDescriptor(
  sceneId: ScenePresetId,
  mood: VisualDnaMood,
  timeSec: number,
  seed: number
): R3FSceneDescriptor {
  return R3F_SCENE_DESCRIPTORS[sceneId].buildDescriptor({ mood, timeSec, seed });
}

export function buildSymbolicThreeGroup(
  sceneId: ScenePresetId,
  mood: VisualDnaMood,
  timeSec: number,
  seed: number
): THREE.Group {
  return R3F_SCENE_DESCRIPTORS[sceneId].buildThreeGroup({ mood, timeSec, seed });
}

/** Releases geometries & materials to keep M1 8GB unified GPU memory flat. */
export function disposeThreeGroup(group: THREE.Group): void {
  group.traverse((obj) => {
    const maybeMesh = obj as THREE.Mesh;
    if (maybeMesh.geometry && typeof maybeMesh.geometry.dispose === "function") {
      maybeMesh.geometry.dispose();
    }
    const maybeMaterial = (maybeMesh as { material?: THREE.Material | THREE.Material[] }).material;
    if (Array.isArray(maybeMaterial)) {
      maybeMaterial.forEach((mat) => mat.dispose());
    } else if (maybeMaterial && typeof maybeMaterial.dispose === "function") {
      maybeMaterial.dispose();
    }
  });
}
