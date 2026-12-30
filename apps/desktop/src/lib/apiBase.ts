/**
 * Unified Local API Origin Resolver.
 * - Web (`pnpm dev` / `pnpm preview`): relative `""` (`/api/...`).
 * - Standalone macOS Tauri App: resolves live loopback server URL from Rust (`get_local_api_url`).
 */
import { invoke } from "@tauri-apps/api/core";
import { isTauriRuntime } from "./tauriBridge";

let cachedOrigin: string | null = null;

export async function resolveApiOrigin(): Promise<string> {
  if (cachedOrigin !== null) return cachedOrigin;
  if (!isTauriRuntime()) {
    cachedOrigin = "";
    return "";
  }
  try {
    const url = await invoke<string>("get_local_api_url");
    cachedOrigin = url.replace(/\/+$/, "");
    return cachedOrigin;
  } catch {
    cachedOrigin = "http://127.0.0.1:14210";
    return cachedOrigin;
  }
}

export function getApiOriginSync(): string {
  return cachedOrigin ?? "";
}

export function apiUrl(path: string): string {
  if (!path) return path;
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  const origin = getApiOriginSync();
  return origin ? `${origin}${path.startsWith("/") ? path : `/${path}`}` : path;
}
