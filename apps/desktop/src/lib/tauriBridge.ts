/**
 * Live Tauri 2 IPC Bridge (`@tauri-apps/api/core`).
 * Detects native Tauri desktop runtime vs. plain browser preview honestly.
 * Never fabricates success when native IPC is unavailable.
 */
import { invoke } from "@tauri-apps/api/core";
import type { SystemMetrics } from "@islamic-reel-pl/shared-types";

export interface VaultInfo {
  bundle_id: string;
  data_dir: string;
  cache_dir: string;
  db_path: string;
  vector_backend: string;
  schema_contracts_count: number;
  active_heavy_job: string | null;
}

export function isTauriRuntime(): boolean {
  return (
    typeof window !== "undefined" &&
    ("__TAURI_INTERNALS__" in window || "__TAURI__" in window)
  );
}

export async function fetchSystemMetrics(): Promise<SystemMetrics | null> {
  if (!isTauriRuntime()) return null;
  return invoke<SystemMetrics>("get_system_metrics");
}

export async function fetchVaultInfo(): Promise<VaultInfo | null> {
  if (!isTauriRuntime()) return null;
  return invoke<VaultInfo>("get_vault_info");
}

export async function invokeCleanCache(): Promise<{ ok: boolean; freedBytes?: number; message: string }> {
  if (!isTauriRuntime()) {
    return {
      ok: false,
      message: "Browser preview mode — open in Tauri desktop app (`pnpm tauri:dev`) to clean ~/Library/Caches.",
    };
  }
  const freedBytes = await invoke<number>("clean_cache");
  return { ok: true, freedBytes, message: `Cleaned ${(freedBytes / (1024 * 1024)).toFixed(2)} MB from Tier-1/Tier-2 cache.` };
}

export async function invokeBackupDatabase(): Promise<{ ok: boolean; backupPath?: string; message: string }> {
  if (!isTauriRuntime()) {
    return {
      ok: false,
      message: "Browser preview mode — open in Tauri desktop app or run `./scripts/hms.sh backup`.",
    };
  }
  const res = await invoke<{ backup_path: string; integrity_ok: boolean }>("backup_database");
  return {
    ok: res.integrity_ok,
    backupPath: res.backup_path,
    message: res.integrity_ok
      ? `Online backup verified (integrity_check=ok): ${res.backup_path}`
      : `Backup integrity check failed: ${res.backup_path}`,
  };
}

export async function invokeListSettings(): Promise<Record<string, string> | null> {
  if (!isTauriRuntime()) return null;
  return invoke<Record<string, string>>("list_settings");
}

export async function invokeSaveSetting(key: string, value: string): Promise<boolean> {
  if (!isTauriRuntime()) return false;
  return invoke<boolean>("save_setting", { key, value });
}
