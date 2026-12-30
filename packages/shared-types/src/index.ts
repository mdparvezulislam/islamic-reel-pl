// Single source of truth: re-exports generated contract types, Zod validators, and runtime UI types.
export * from "./generated/types";
export * from "./generated/validators";

export interface SystemMetrics {
  ram_used_mb: number;
  ram_total_mb: number;
  ram_pressure_pct: number;
  cache_size_bytes: number;
  cache_cap_bytes: number;
  vault_size_bytes: number;
  library_size_bytes: number;
  exports_size_bytes: number;
  active_heavy_job: string | null;
  ollama_loaded: boolean;
}

export interface LocalModelEntry {
  id: string;
  display_name: string;
  purpose: string;
  disk_estimate_gb: number;
  size_bytes: number;
  license: string;
  commercial_ok: boolean;
  sha256: string;
  download_url: string;
  runtime: "ollama" | "mlx" | "cpu" | "optional-plugin";
  installed: boolean;
  path_hint: string;
}
