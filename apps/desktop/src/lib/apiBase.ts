/**
 * Unified Local API Origin & Per-Launch Auth Token Resolver.
 * - Web (`pnpm dev` / `pnpm preview`): relative `""` (`/api/...`), token fetched once from same-origin `/api/auth/dev-token`.
 * - Standalone macOS Tauri App: resolves live loopback server URL + bearer token from Rust IPC.
 */
import { invoke } from "@tauri-apps/api/core";
import { isTauriRuntime } from "./tauriBridge";

let cachedOrigin: string | null = null;
let cachedToken: string | null = null;

export async function resolveApiOrigin(): Promise<string> {
  if (cachedOrigin !== null) return cachedOrigin;
  if (!isTauriRuntime()) {
    cachedOrigin = "";
    try {
      const r = await fetch("/api/auth/dev-token", { cache: "no-store" });
      if (r.ok) {
        const data = (await r.json()) as { token?: string };
        if (data.token) cachedToken = data.token;
      }
    } catch {
      // ignore if dev server doesn't provide token
    }
    return "";
  }
  try {
    const [url, token] = await Promise.all([
      invoke<string>("get_local_api_url"),
      invoke<string>("get_api_token").catch(() => ""),
    ]);
    cachedOrigin = url.replace(/\/+$/, "");
    if (token) cachedToken = token;
    return cachedOrigin;
  } catch {
    cachedOrigin = "http://127.0.0.1:14210";
    return cachedOrigin;
  }
}

export function getApiOriginSync(): string {
  return cachedOrigin ?? "";
}

export function getApiTokenSync(): string {
  return cachedToken ?? "";
}

export function apiHeaders(extra?: HeadersInit): Headers {
  const h = new Headers(extra);
  if (cachedToken && !h.has("X-HMS-Token")) {
    h.set("X-HMS-Token", cachedToken);
  }
  return h;
}

export async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  await resolveApiOrigin();
  const headers = apiHeaders(init?.headers);
  return fetch(apiUrl(path), { ...init, headers });
}

export function apiUrl(path: string): string {
  if (!path) return path;
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  const origin = getApiOriginSync();
  return origin ? `${origin}${path.startsWith("/") ? path : `/${path}`}` : path;
}
