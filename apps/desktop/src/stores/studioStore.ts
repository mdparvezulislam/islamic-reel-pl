import { create } from "zustand";
import type { LocalModelEntry, SystemMetrics } from "@islamic-reel-pl/shared-types";

export type StudioRoute =
  | "dashboard"
  | "books"
  | "vault"
  | "script_review"
  | "voice"
  | "scene_studio"
  | "vfx"
  | "timeline"
  | "queue"
  | "models"
  | "storage"
  | "settings";

export type UiLocale = "en" | "bn";

export interface StudioSettings {
  locale: UiLocale;
  geminiApiKey: string;
  dataDir: string;
  cacheDir: string;
  ollamaBaseUrl: string;
  ollamaModel: string;
  embeddingModel: "bge-m3" | "multilingual-e5-small";
  publisherMode: "webhook" | "cli" | "manual";
  publisherWebhookUrl: string;
  publisherCliCmd: string;
  telegramBotToken: string;
  telegramChatId: string;
  defaultVoiceTier: "gemini_tts" | "elevenlabs_v3" | "edge_tts" | "banglabox_lora";
}

interface StudioState {
  activeRoute: StudioRoute;
  mobileNavOpen: boolean;
  metrics: SystemMetrics;
  models: LocalModelEntry[];
  settings: StudioSettings;
  lastActionNotice: string | null;
  undoStack: StudioSettings[];
  redoStack: StudioSettings[];
  setActiveRoute: (route: StudioRoute) => void;
  setMobileNavOpen: (open: boolean) => void;
  updateSettings: (patch: Partial<StudioSettings>) => void;
  undoSettings: () => void;
  redoSettings: () => void;
  cleanCachePlaceholder: () => void;
  freeAiRamPlaceholder: () => void;
  toggleModelPlaceholder: (modelId: string) => void;
}

const HISTORY_LIMIT = 50;

const INITIAL_MODELS: LocalModelEntry[] = [
  {
    id: "qwen3:4b",
    display_name: "Qwen3-4B (Q4)",
    purpose: "Routine Bangla rewrites, SEO tags, timeline JSON (keep_alive=0s)",
    disk_estimate_gb: 2.5,
    size_bytes: 2_684_354_560,
    license: "Apache-2.0",
    commercial_ok: true,
    sha256: "verified-via-ollama-digest",
    download_url: "ollama://qwen3:4b",
    runtime: "ollama",
    installed: false,
    path_hint: "Ollama local store",
  },
  {
    id: "bge-m3",
    display_name: "BGE-M3 Embedding (1024-dim)",
    purpose: "Bangla + Arabic semantic dedupe inside sqlite-vec (keep_alive=0s)",
    disk_estimate_gb: 1.2,
    size_bytes: 1_288_490_188,
    license: "MIT",
    commercial_ok: true,
    sha256: "verified-via-ollama-digest",
    download_url: "ollama://bge-m3",
    runtime: "ollama",
    installed: false,
    path_hint: "Ollama local store",
  },
  {
    id: "mozilla-ai/whisper-large-v3-turbo-bn",
    display_name: "Whisper Large-v3-Turbo-BN",
    purpose: "Bangladeshi Bangla word-level alignment & .srt subtitle sync",
    disk_estimate_gb: 2.5,
    size_bytes: 2_684_354_560,
    license: "Apache-2.0",
    commercial_ok: true,
    sha256: "pending-manifest-pin",
    download_url: "https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn",
    runtime: "mlx",
    installed: false,
    path_hint: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl/library/models/whisper-bn",
  },
  {
    id: "EMTIAZZ/banglabox-bangladeshi-bangla-tts",
    display_name: "BanglaBox TTS (Consent-Only Plugin)",
    purpose: "Optional MIT zero-shot local cloning (never clone without consent)",
    disk_estimate_gb: 2.1,
    size_bytes: 2_254_857_830,
    license: "MIT (corpus dataset gated/non-commercial)",
    commercial_ok: true,
    sha256: "pending-manifest-pin",
    download_url: "https://huggingface.co/EMTIAZZ/banglabox-bangladeshi-bangla-tts",
    runtime: "optional-plugin",
    installed: false,
    path_hint: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl/library/models/banglabox",
  },
];

export const useStudioStore = create<StudioState>((set) => ({
  activeRoute: "dashboard",
  mobileNavOpen: false,
  metrics: {
    ram_used_mb: 3420,
    ram_total_mb: 8192,
    ram_pressure_pct: 41.7,
    cache_size_bytes: 0,
    cache_cap_bytes: 2 * 1024 * 1024 * 1024,
    vault_size_bytes: 0,
    library_size_bytes: 0,
    exports_size_bytes: 0,
    active_heavy_job: null,
    ollama_loaded: false,
  },
  models: INITIAL_MODELS,
  settings: {
    locale: "en",
    geminiApiKey: "",
    dataDir: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl",
    cacheDir: "~/Library/Caches/com.projuktilabs.islamic-reel-pl",
    ollamaBaseUrl: "http://127.0.0.1:11434",
    ollamaModel: "qwen3:4b",
    embeddingModel: "bge-m3",
    publisherMode: "webhook",
    publisherWebhookUrl: "http://127.0.0.1:4100/api/webhooks/hadith-bundle",
    publisherCliCmd: "",
    telegramBotToken: "",
    telegramChatId: "",
    defaultVoiceTier: "gemini_tts",
  },
  lastActionNotice: null,
  undoStack: [],
  redoStack: [],
  setActiveRoute: (route) => set({ activeRoute: route, mobileNavOpen: false }),
  setMobileNavOpen: (open) => set({ mobileNavOpen: open }),
  updateSettings: (patch) =>
    set((state) => ({
      undoStack: [...state.undoStack.slice(-(HISTORY_LIMIT - 1)), state.settings],
      redoStack: [],
      settings: { ...state.settings, ...patch },
      lastActionNotice: "Settings updated (command-pattern history capped at 50; persisted via Tauri SQLite in Phase 2).",
    })),
  undoSettings: () =>
    set((state) => {
      if (state.undoStack.length === 0) return state;
      const previous = state.undoStack[state.undoStack.length - 1];
      return {
        settings: previous,
        undoStack: state.undoStack.slice(0, -1),
        redoStack: [...state.redoStack, state.settings].slice(-HISTORY_LIMIT),
        lastActionNotice: "Reverted settings change.",
      };
    }),
  redoSettings: () =>
    set((state) => {
      if (state.redoStack.length === 0) return state;
      const next = state.redoStack[state.redoStack.length - 1];
      return {
        settings: next,
        redoStack: state.redoStack.slice(0, -1),
        undoStack: [...state.undoStack, state.settings].slice(-HISTORY_LIMIT),
        lastActionNotice: "Reapplied settings change.",
      };
    }),
  cleanCachePlaceholder: () =>
    set((state) => ({
      metrics: { ...state.metrics, cache_size_bytes: 0 },
      lastActionNotice: "Cache purge triggered (~/Library/Caches only; Vault & approval proofs untouched).",
    })),
  freeAiRamPlaceholder: () =>
    set((state) => ({
      metrics: { ...state.metrics, ollama_loaded: false },
      lastActionNotice: "Sent keep_alive=0s unload signal — AI RAM released.",
    })),
  toggleModelPlaceholder: (modelId) =>
    set((state) => ({
      models: state.models.map((m) =>
        m.id === modelId ? { ...m, installed: !m.installed } : m
      ),
      lastActionNotice: `Model Manager action queued for ${modelId} (SHA-256 verification required post-download).`,
    })),
}));
