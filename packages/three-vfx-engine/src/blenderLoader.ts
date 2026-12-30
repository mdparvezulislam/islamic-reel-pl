/**
 * Optional headless Blender pre-rendered asset manifest & loader helper.
 * Hard Rule (M1 8GB): Daily pipeline runs MUST NEVER force Blender.
 * Procedural Three.js scenes remain the default; Blender `.mp4`/`.webm`/`.glb`
 * clips are only loaded when explicitly registered and RAM permits.
 */

export type BlenderAssetKind = "mp4" | "webm" | "glb";

export interface BlenderAssetEntry {
  sceneId: string;
  kind: BlenderAssetKind;
  /** Absolute or data-dir-relative path to the pre-rendered artifact. */
  assetPath: string;
  /** Expected SHA-256 hex digest for integrity verification before playback. */
  sha256: string;
  durationSec?: number;
  width?: number;
  height?: number;
  fps?: number;
  alphaChannel?: boolean;
  /** Minimum free unified RAM (MB) recommended before loading this asset. */
  minFreeRamMb?: number;
  sizeBytes?: number;
  renderedAt?: string;
  blenderVersion?: string;
}

export interface BlenderAssetManifest {
  schema_version: "1.0.0";
  blenderRequired: false;
  assets: BlenderAssetEntry[];
}

export interface BlenderAssetResolution {
  source: "blender_asset" | "procedural_three";
  sceneId: string;
  entry: BlenderAssetEntry | null;
  reason: string;
}

export const DEFAULT_BLENDER_MIN_FREE_RAM_MB = 1536;

export function createEmptyBlenderManifest(): BlenderAssetManifest {
  return {
    schema_version: "1.0.0",
    blenderRequired: false,
    assets: [],
  };
}

export function validateBlenderManifest(raw: unknown): BlenderAssetManifest {
  if (!raw || typeof raw !== "object") {
    throw new Error("Invalid Blender asset manifest: expected an object.");
  }

  const candidate = raw as Partial<BlenderAssetManifest>;
  if (candidate.schema_version !== "1.0.0") {
    throw new Error(`Unsupported Blender manifest schema_version: ${String(candidate.schema_version)}`);
  }

  if (!Array.isArray(candidate.assets)) {
    throw new Error("Invalid Blender asset manifest: assets must be an array.");
  }

  const validKinds: readonly BlenderAssetKind[] = ["mp4", "webm", "glb"];
  const validatedAssets: BlenderAssetEntry[] = candidate.assets.map((item, idx) => {
    if (!item || typeof item !== "object") {
      throw new Error(`Invalid Blender asset entry at index ${idx}.`);
    }
    const entry = item as Partial<BlenderAssetEntry>;
    if (!entry.sceneId || typeof entry.sceneId !== "string") {
      throw new Error(`Blender asset at index ${idx} missing sceneId.`);
    }
    if (!entry.kind || !validKinds.includes(entry.kind)) {
      throw new Error(`Blender asset ${entry.sceneId} has unsupported kind: ${String(entry.kind)}`);
    }
    if (!entry.assetPath || typeof entry.assetPath !== "string") {
      throw new Error(`Blender asset ${entry.sceneId} missing assetPath.`);
    }
    if (!entry.sha256 || !/^[a-f0-9]{64}$/i.test(entry.sha256)) {
      throw new Error(`Blender asset ${entry.sceneId} has invalid sha256 digest.`);
    }

    return {
      ...entry,
      sceneId: entry.sceneId,
      kind: entry.kind,
      assetPath: entry.assetPath,
      sha256: entry.sha256.toLowerCase(),
      minFreeRamMb:
        typeof entry.minFreeRamMb === "number" && entry.minFreeRamMb > 0
          ? entry.minFreeRamMb
          : DEFAULT_BLENDER_MIN_FREE_RAM_MB,
    };
  });

  return {
    schema_version: "1.0.0",
    blenderRequired: false,
    assets: validatedAssets,
  };
}

export function shouldUseBlenderAsset(
  entry: BlenderAssetEntry | null | undefined,
  availableFreeRamMb: number,
  enableBlenderAssets: boolean
): boolean {
  if (!enableBlenderAssets || !entry) return false;
  const requiredMb = entry.minFreeRamMb ?? DEFAULT_BLENDER_MIN_FREE_RAM_MB;
  return Number.isFinite(availableFreeRamMb) && availableFreeRamMb >= requiredMb;
}

/**
 * Resolves an optional Blender asset for `sceneId`, gracefully falling back
 * to the deterministic procedural Three.js scene when unavailable or low RAM.
 */
export function resolveBlenderAsset(
  manifest: BlenderAssetManifest | null | undefined,
  sceneId: string,
  options?: {
    enableBlenderAssets?: boolean;
    availableFreeRamMb?: number;
    preferredOrder?: readonly BlenderAssetKind[];
  }
): BlenderAssetResolution {
  const enable = options?.enableBlenderAssets ?? false;
  const freeRamMb = options?.availableFreeRamMb ?? 0;
  const preferredOrder = options?.preferredOrder ?? (["glb", "webm", "mp4"] as const);

  if (!enable) {
    return {
      source: "procedural_three",
      sceneId,
      entry: null,
      reason: "Blender assets disabled (M1 8GB default uses procedural Three.js).",
    };
  }

  if (!manifest || manifest.assets.length === 0) {
    return {
      source: "procedural_three",
      sceneId,
      entry: null,
      reason: "No optional Blender manifest provided.",
    };
  }

  const matches = manifest.assets.filter((asset) => asset.sceneId === sceneId);
  if (matches.length === 0) {
    return {
      source: "procedural_three",
      sceneId,
      entry: null,
      reason: `No pre-rendered Blender asset registered for scene "${sceneId}".`,
    };
  }

  const sorted = [...matches].sort(
    (a, b) => preferredOrder.indexOf(a.kind) - preferredOrder.indexOf(b.kind)
  );
  const chosen = sorted[0];

  if (!shouldUseBlenderAsset(chosen, freeRamMb, enable)) {
    return {
      source: "procedural_three",
      sceneId,
      entry: chosen,
      reason: `Insufficient free RAM (${freeRamMb} MB < ${chosen.minFreeRamMb ?? DEFAULT_BLENDER_MIN_FREE_RAM_MB} MB); falling back to procedural Three.js.`,
    };
  }

  return {
    source: "blender_asset",
    sceneId,
    entry: chosen,
    reason: `Resolved optional Blender .${chosen.kind} asset.`,
  };
}

export interface HeadlessBlenderCommandOptions {
  blenderBinary?: string;
  blendFile?: string;
  scriptPath: string;
  outputPath: string;
  threads?: number;
  frameStart?: number;
  frameEnd?: number;
}

/**
 * Generates an argument list for optional headless Blender batch baking.
 * Never spawns automatically during daily studio runs.
 */
export function buildHeadlessBlenderCommand(opts: HeadlessBlenderCommandOptions): string[] {
  const args = [opts.blenderBinary ?? "blender", "--background"];
  if (opts.blendFile) {
    args.push(opts.blendFile);
  }
  if (typeof opts.threads === "number" && opts.threads > 0) {
    args.push("--threads", String(Math.min(4, Math.floor(opts.threads))));
  }
  if (typeof opts.frameStart === "number") {
    args.push("--frame-start", String(Math.floor(opts.frameStart)));
  }
  if (typeof opts.frameEnd === "number") {
    args.push("--frame-end", String(Math.floor(opts.frameEnd)));
  }
  args.push("--python", opts.scriptPath, "--render-output", opts.outputPath);
  return args;
}
