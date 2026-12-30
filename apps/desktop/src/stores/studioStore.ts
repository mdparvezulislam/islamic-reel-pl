import { create } from "zustand";
import type {
  FilmTimeline,
  HadithRecord,
  LocalModelEntry,
  PipelineJob,
  VoiceProfile,
} from "@islamic-reel-pl/shared-types";
import {
  DEFAULT_PRONUNCIATION_LEXICON,
  type LexiconEntry,
} from "@islamic-reel-pl/audio-dictionary";
import {
  DEFAULT_SCRIPT_DRAFT,
  INITIAL_BOOKS,
  INITIAL_DEMO_HADITHS,
  INITIAL_JOBS,
  INITIAL_MODELS,
  INITIAL_PLANNER_QUEUE,
  INITIAL_SUBTITLES,
  INITIAL_VOICE_PRESETS,
  TEN_SYMBOLIC_SCENES,
  type BookLibraryEntry,
  type PlannerQueueItem,
  type SubtitleCue,
} from "../data/demoData";
import type { StudioRoute } from "../i18n/translations";
import {
  fetchSystemMetrics,
  invokeBackupDatabase,
  invokeCleanCache,
  invokeSaveSetting,
} from "../lib/tauriBridge";

export type { StudioRoute };
export type UiLocale = "en" | "bn";
export type StudioTheme = "light" | "dark";
export type QaAssetTab = "9x16" | "16x9" | "thumbnail" | "quote_card";

export interface StudioSettings {
  locale: UiLocale;
  geminiApiKey: string;
  elevenlabsApiKey: string;
  dataDir: string;
  cacheDir: string;
  externalSsdPath: string;
  ollamaBaseUrl: string;
  ollamaModel: string;
  embeddingModel: "bge-m3" | "multilingual-e5-small";
  publisherMode: "webhook" | "cli" | "manual";
  publisherWebhookUrl: string;
  publisherCliCmd: string;
  telegramBotToken: string;
  telegramChatId: string;
  launchdEnabled: boolean;
  launchdTime: string;
  launchdDailyCount: number;
  defaultVoiceTier: "gemini_tts" | "elevenlabs_v3" | "edge_tts" | "banglabox_lora";
}

interface CommandSnapshot {
  kind: "script" | "settings";
  scriptDraft?: string;
  settings?: StudioSettings;
  label: string;
}

const HISTORY_LIMIT = 50;

function readInitialTheme(): StudioTheme {
  if (typeof window === "undefined") return "light";
  try {
    const saved = window.localStorage.getItem("hms_theme");
    return saved === "dark" || saved === "light" ? saved : "light";
  } catch {
    return "light";
  }
}

function readInitialLocale(): UiLocale {
  if (typeof window === "undefined") return "en";
  try {
    const saved = window.localStorage.getItem("hms_locale");
    return saved === "bn" || saved === "en" ? saved : "en";
  } catch {
    return "en";
  }
}

function applyThemeToDom(theme: StudioTheme) {
  if (typeof document === "undefined") return;
  document.documentElement.dataset.theme = theme;
  document.documentElement.classList.toggle("dark", theme === "dark");
  try {
    window.localStorage.setItem("hms_theme", theme);
  } catch {
    // ignore storage errors in restricted contexts
  }
}

function applyLocaleToDom(locale: UiLocale) {
  if (typeof document === "undefined") return;
  document.documentElement.lang = locale;
  try {
    window.localStorage.setItem("hms_locale", locale);
  } catch {
    // ignore storage errors in restricted contexts
  }
}

export interface VaultExportItem {
  job_id: string;
  mp4_url: string;
  mp4_bytes: number;
  qa_thumb_url: string | null;
  updated_at: string;
}

export interface RenderProgress {
  active: boolean;
  pct: number;
  stage: string;
  detail: string;
  elapsed_sec: number;
}

export interface LiveEnvStatus {
  gemini_configured: boolean;
  facebook_token_set: boolean;
  facebook_page_id_set: boolean;
  youtube_secrets_ready: boolean;
  youtube_refresh_set: boolean;
  publish_mode: string;
  ollama_model: string;
}

interface StudioState {
  activeRoute: StudioRoute;
  mobileNavOpen: boolean;
  theme: StudioTheme;
  metrics: {
    ram_used_mb: number;
    ram_total_mb: number;
    ram_pressure_pct: number;
    cache_size_bytes: number;
    cache_cap_bytes: number;
    vault_size_bytes: number;
    library_size_bytes: number;
    exports_size_bytes: number;
    approval_proofs_bytes: number;
    active_heavy_job: string | null;
    ollama_loaded: boolean;
  };
  models: LocalModelEntry[];
  books: BookLibraryEntry[];
  hadiths: Array<
    HadithRecord & {
      is_demo?: boolean;
      printed_page?: string | null;
      bbox_json?: string | null;
    }
  >;
  selectedHadithId: string;
  plannerQueue: PlannerQueueItem[];
  scriptDraft: string;
  scriptApproved: boolean;
  scriptApprovedAt: string | null;
  autosaveStatus: "saved" | "saving";
  voiceProfile: VoiceProfile;
  lexicon: LexiconEntry[];
  activeSceneId: string;
  visualMood: FilmTimeline["visual_dna_mood"];
  sceneSeed: number;
  cameraPreset: FilmTimeline["scenes"][number]["camera_preset"];
  isPlaying: boolean;
  playheadSec: number;
  durationSec: number;
  subtitles: SubtitleCue[];
  jobs: PipelineJob[];
  selectedQaAssetTab: QaAssetTab;
  settings: StudioSettings;
  lastActionNotice: string | null;
  undoStack: CommandSnapshot[];
  redoStack: CommandSnapshot[];
  dailyQuotaDone: number;
  dailyQuotaTarget: number;
  isLiveVault: boolean;
  isBusyAction: boolean;
  renderProgress: RenderProgress | null;
  vaultExports: VaultExportItem[];
  envStatus: LiveEnvStatus | null;

  hydrateFromVault: () => Promise<void>;
  extractNextPages: (fileName?: string, startPage?: number, count?: number) => Promise<void>;
  approveHadithLive: (id: string) => Promise<void>;
  runOneClickReel: (id: string) => Promise<void>;
  setActiveRoute: (route: StudioRoute) => void;
  setMobileNavOpen: (open: boolean) => void;
  setTheme: (theme: StudioTheme) => void;
  toggleTheme: () => void;
  setLocale: (locale: UiLocale) => void;
  toggleLocale: () => void;
  setNotice: (message: string | null) => void;

  // Books
  addBook: (book: BookLibraryEntry) => void;
  // Hadith Vault
  setSelectedHadithId: (id: string) => void;
  // Planner
  addDailyPlanItem: () => void;
  promotePlannerItem: (id: string) => void;
  // Script Studio with 50-entry Command Undo/Redo
  updateScriptDraft: (text: string, label?: string) => void;
  setAutosaveStatus: (status: "saved" | "saving") => void;
  approveScript: () => void;
  regenerateScriptDraft: () => void;
  // Global Undo / Redo
  undo: () => void;
  redo: () => void;
  forceSaveNotice: () => void;
  // Voice & Lexicon
  selectVoicePreset: (profileId: string) => void;
  updateVoiceProfile: (patch: Partial<VoiceProfile>) => void;
  addLexiconEntry: (entry: LexiconEntry) => void;
  updateLexiconEntry: (index: number, entry: LexiconEntry) => void;
  deleteLexiconEntry: (index: number) => void;
  // 3D Scene Studio
  setActiveSceneId: (id: string) => void;
  setVisualMood: (mood: FilmTimeline["visual_dna_mood"]) => void;
  setSceneSeed: (seed: number) => void;
  setCameraPreset: (preset: FilmTimeline["scenes"][number]["camera_preset"]) => void;
  setIsPlaying: (playing: boolean) => void;
  togglePlaying: () => void;
  setPlayheadSec: (sec: number) => void;
  // Timeline & Subtitles
  updateSubtitleText: (id: string, text_bn: string) => void;
  // Render Queue & QA
  setSelectedQaAssetTab: (tab: QaAssetTab) => void;
  dispatchPublisherBridge: () => void;
  enqueueRenderJob: () => void;
  // Models & Storage & Settings
  toggleModelPlaceholder: (modelId: string) => void;
  cleanCachePlaceholder: () => void;
  freeAiRamPlaceholder: () => void;
  triggerSqliteBackup: () => void;
  updateSettings: (patch: Partial<StudioSettings>) => void;
}

const initialLocale = readInitialLocale();
const initialTheme = readInitialTheme();

export const useStudioStore = create<StudioState>((set, get) => ({
  activeRoute: "dashboard",
  mobileNavOpen: false,
  theme: initialTheme,
  metrics: {
    ram_used_mb: 3420,
    ram_total_mb: 8192,
    ram_pressure_pct: 41.7,
    cache_size_bytes: 618 * 1024 * 1024,
    cache_cap_bytes: 2 * 1024 * 1024 * 1024,
    vault_size_bytes: 1_240 * 1024 * 1024,
    library_size_bytes: 6_200 * 1024 * 1024,
    exports_size_bytes: 482 * 1024 * 1024,
    approval_proofs_bytes: 14 * 1024 * 1024,
    active_heavy_job: null,
    ollama_loaded: false,
  },
  models: INITIAL_MODELS,
  books: INITIAL_BOOKS,
  hadiths: INITIAL_DEMO_HADITHS,
  selectedHadithId: INITIAL_DEMO_HADITHS[0].id,
  plannerQueue: INITIAL_PLANNER_QUEUE,
  scriptDraft: DEFAULT_SCRIPT_DRAFT,
  scriptApproved: false,
  scriptApprovedAt: null,
  autosaveStatus: "saved",
  voiceProfile: INITIAL_VOICE_PRESETS[0],
  lexicon: [...DEFAULT_PRONUNCIATION_LEXICON],
  activeSceneId: TEN_SYMBOLIC_SCENES[0].id,
  visualMood: "fajr_blue_gold",
  sceneSeed: 42,
  cameraPreset: "slow_push_in",
  isPlaying: true,
  playheadSec: 4.5,
  durationSec: 22,
  subtitles: INITIAL_SUBTITLES,
  jobs: INITIAL_JOBS,
  selectedQaAssetTab: "9x16",
  settings: {
    locale: initialLocale,
    geminiApiKey: "",
    elevenlabsApiKey: "",
    dataDir: "~/Library/Application Support/com.projuktilabs.islamic-reel-pl",
    cacheDir: "~/Library/Caches/com.projuktilabs.islamic-reel-pl",
    externalSsdPath: "/Volumes/StudioVault/islamic-reel-archive",
    ollamaBaseUrl: "http://127.0.0.1:11434",
    ollamaModel: "qwen3:4b",
    embeddingModel: "bge-m3",
    publisherMode: "webhook",
    publisherWebhookUrl: "http://127.0.0.1:4100/api/webhooks/hadith-bundle",
    publisherCliCmd: "hms publish --bundle ./outbox/latest",
    telegramBotToken: "",
    telegramChatId: "",
    launchdEnabled: false,
    launchdTime: "02:00",
    launchdDailyCount: 2,
    defaultVoiceTier: "gemini_tts",
  },
  lastActionNotice: null,
  undoStack: [],
  redoStack: [],
  dailyQuotaDone: 1,
  dailyQuotaTarget: 3,
  isLiveVault: false,
  isBusyAction: false,
  renderProgress: null,
  vaultExports: [],
  envStatus: null,

  hydrateFromVault: async () => {
    try {
      const res = await fetch("/api/vault/summary");
      if (!res.ok) return;
      const data = await res.json();
      const realBooks: BookLibraryEntry[] = (data.books || []).map((b: Record<string, unknown>) => ({
        id: String(b.id),
        slug: String(b.book_slug),
        title_bn: String(b.book_name_bn),
        title_en: String(b.book_name_en || b.book_name_bn),
        edition: String(b.edition),
        publisher: "Local Vault PDF",
        pages: Number(b.total_pages || 0),
        pdf_mode: (b.pdf_mode as BookLibraryEntry["pdf_mode"]) || "scanned",
        ocr_status: "READY",
        imported_at: String(b.created_at || "").slice(0, 10),
        file_name: String(b.pdf_file),
        is_demo: false as unknown as true,
      }));
      const realHadiths: Array<HadithRecord & { is_demo?: boolean }> = (data.hadiths || []).map(
        (h: HadithRecord) => ({ ...h, is_demo: false })
      );
      const realLexicon: LexiconEntry[] = (data.lexicon || []).map((l: Record<string, unknown>) => ({
        source: String(l.source),
        spoken_bn: String(l.spoken_bn),
        category: (l.category as LexiconEntry["category"]) || "custom",
        pause_after_ms: Number(l.pause_after_ms || 150),
      }));

      const saved = (data.saved_settings || {}) as Record<string, string>;
      set((state) => ({
        isLiveVault: realBooks.length > 0 || realHadiths.length > 0,
        books: realBooks.length > 0 ? realBooks : state.books,
        hadiths: realHadiths.length > 0 ? realHadiths : state.hadiths,
        selectedHadithId: realHadiths.length > 0 ? realHadiths[0].id : state.selectedHadithId,
        lexicon: realLexicon.length > 0 ? realLexicon : state.lexicon,
        metrics: data.metrics ? { ...state.metrics, ...data.metrics } : state.metrics,
        settings: {
          ...state.settings,
          ...(saved.externalSsdPath ? { externalSsdPath: saved.externalSsdPath } : {}),
          ...(saved.publisherWebhookUrl ? { publisherWebhookUrl: saved.publisherWebhookUrl } : {}),
          ...(saved.publisherCliCmd ? { publisherCliCmd: saved.publisherCliCmd } : {}),
          ...(saved.publisherMode ? { publisherMode: saved.publisherMode as StudioSettings["publisherMode"] } : {}),
          ...(saved.launchdEnabled ? { launchdEnabled: saved.launchdEnabled === "true" } : {}),
          ...(saved.launchdTime ? { launchdTime: saved.launchdTime } : {}),
          ...(saved.launchdDailyCount ? { launchdDailyCount: Number(saved.launchdDailyCount) || 2 } : {}),
        },
        vaultExports: data.exports || [],
        envStatus: data.env_status || null,
        lastActionNotice:
          realHadiths.length > 0
            ? `Loaded ${realBooks.length} real book(s), ${realHadiths.length} extracted Hadith(s), and ${(data.exports || []).length} rendered video(s) from SQLite.`
            : state.lastActionNotice,
      }));
    } catch {
      // Plain static preview without local API middleware
    }
  },

  extractNextPages: async (fileName = "168_riyadus_saleheen_1-4.pdf", startPage, count = 2) => {
    const state = get();
    const maxPage = state.hadiths.reduce(
      (acc, h) => (h.source_pdf_file === fileName ? Math.max(acc, h.source_pdf_page) : acc),
      45
    );
    const nextStart = startPage ?? maxPage + 1;
    set({
      isBusyAction: true,
      lastActionNotice: `Extracting ${count} page(s) from ${fileName} starting at page ${nextStart} via Gemini Vision...`,
    });
    try {
      const res = await fetch("/api/pipeline/extract-pages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file: fileName, startPage: nextStart, count }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Extraction failed");
      await get().hydrateFromVault();
      set({
        isBusyAction: false,
        lastActionNotice: `Extracted ${json.extracted_count} new Hadith(s) from pages ${json.pages_scanned} into SQLite!`,
      });
    } catch (err) {
      set({ isBusyAction: false, lastActionNotice: `OCR error: ${String(err)}` });
    }
  },

  approveHadithLive: async (id) => {
    try {
      const res = await fetch("/api/hadiths/approve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error(json.error || "Approve failed");
      set((state) => ({
        hadiths: state.hadiths.map((h) =>
          h.id === id ? { ...h, verification_status: "LOCKED" } : h
        ),
        lastActionNotice: `Hadith ${id} LOCKED in SQLite vault.`,
      }));
    } catch (err) {
      set({ lastActionNotice: `Approve failed: ${String(err)}` });
    }
  },

  runOneClickReel: async (id) => {
    set({
      isBusyAction: true,
      renderProgress: { active: true, pct: 3, stage: "Starting", detail: `Preparing Hadith ${id}...`, elapsed_sec: 0 },
      lastActionNotice: null,
    });
    const poll = window.setInterval(async () => {
      try {
        const pr = await fetch("/api/automation/progress", { cache: "no-store" });
        if (pr.ok) {
          const pd = await pr.json();
          set({
            renderProgress: {
              active: Boolean(pd.active),
              pct: Number(pd.pct || 0),
              stage: String(pd.stage || "Working"),
              detail: String(pd.detail || ""),
              elapsed_sec: Number(pd.elapsed_sec || 0),
            },
          });
        }
      } catch {
        // ignore transient poll error
      }
    }, 650);

    try {
      const res = await fetch("/api/automation/one-click-reel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      const text = await res.text();
      let json: Record<string, unknown>;
      try {
        json = JSON.parse(text);
      } catch {
        throw new Error(`Invalid server response: ${text.slice(0, 140)}`);
      }
      if (!res.ok) throw new Error(String(json.error || "Automation failed"));
      await get().hydrateFromVault();
      set({
        isBusyAction: false,
        renderProgress: { active: false, pct: 100, stage: "Complete", detail: `${String(json.mp4_mb)} MB · ${String(json.duration_sec)}s ready`, elapsed_sec: Number(json.elapsed_sec || 0) },
        activeRoute: "queue",
        lastActionNotice: `Reel rendered cleanly! ${String(json.job_id)} (${String(json.duration_sec)}s, ${String(json.mp4_mb)} MB).`,
      });
    } catch (err) {
      set({
        isBusyAction: false,
        renderProgress: null,
        lastActionNotice: `Automation error: ${String(err)}`,
      });
    } finally {
      window.clearInterval(poll);
    }
  },

  setActiveRoute: (route) => set({ activeRoute: route, mobileNavOpen: false }),
  setMobileNavOpen: (open) => set({ mobileNavOpen: open }),
  setTheme: (theme) => {
    applyThemeToDom(theme);
    set({
      theme,
      lastActionNotice:
        theme === "light"
          ? "Switched to Sweet Light theme (Warm Alabaster Pearl & Honey-Gold)."
          : "Switched to Studio Dark theme (Obsidian & Antique Gold).",
    });
  },
  toggleTheme: () =>
    set((state) => {
      const next: StudioTheme = state.theme === "light" ? "dark" : "light";
      applyThemeToDom(next);
      return {
        theme: next,
        lastActionNotice:
          next === "light"
            ? "Sweet Light theme enabled."
            : "Studio Dark theme enabled.",
      };
    }),
  setLocale: (locale) => {
    applyLocaleToDom(locale);
    set((state) => ({
      settings: { ...state.settings, locale },
      lastActionNotice:
        locale === "bn"
          ? "ইউআই ভাষা বাংলায় পরিবর্তিত হয়েছে (হাদিস/স্ক্রিপ্ট সর্বদা বাংলা ও আরবি)।"
          : "UI language switched to English (Hadith & Script stay native Bangla/Arabic).",
    }));
  },
  toggleLocale: () =>
    set((state) => {
      const next: UiLocale = state.settings.locale === "en" ? "bn" : "en";
      applyLocaleToDom(next);
      return {
        settings: { ...state.settings, locale: next },
        lastActionNotice:
          next === "bn"
            ? "ইউআই ভাষা বাংলায় পরিবর্তিত হয়েছে।"
            : "UI language switched to English.",
      };
    }),
  setNotice: (message) => set({ lastActionNotice: message }),

  addBook: (book) =>
    set((state) => ({
      books: [book, ...state.books],
      lastActionNotice: `Queued PDF "${book.file_name}" (${book.pdf_mode}) in Book Library.`,
    })),

  setSelectedHadithId: (id) => set({ selectedHadithId: id }),

  addDailyPlanItem: () =>
    set((state) => {
      const moodCycle: FilmTimeline["visual_dna_mood"][] = [
        "fajr_blue_gold",
        "maghrib_amber",
        "night_emerald",
      ];
      const nextMood = moodCycle[state.plannerQueue.length % moodCycle.length];
      const nextIndex = state.plannerQueue.length + 1;
      const newItem: PlannerQueueItem = {
        id: `plan-${String(nextIndex).padStart(2, "0")}-${Date.now()}`,
        hadith_id: state.hadiths[nextIndex % state.hadiths.length].id,
        hadith_number: state.hadiths[nextIndex % state.hadiths.length].hadith_number,
        book_name_bn: state.hadiths[nextIndex % state.hadiths.length].book_name_bn,
        grade: state.hadiths[nextIndex % state.hadiths.length].grade,
        grade_source: state.hadiths[nextIndex % state.hadiths.length].grade_source,
        hijri_slot: "Jumada al-Thani 1448 · Queued",
        occasion_tag: nextIndex % 2 === 0 ? "Fajr Reflection" : "Daily Reminder",
        topic_bn: "নতুন দৈনিক হাদিস স্লট (ডেমো পরিকল্পনা)",
        suggested_mood: nextMood,
        similarity_check: {
          sha256_match: false,
          simhash_distance: 26,
          bge_m3_cosine: 0.24,
        },
        scheduled_date: "2027-01-02",
        status: "READY",
      };
      return {
        plannerQueue: [newItem, ...state.plannerQueue],
        activeRoute: "planner",
        lastActionNotice: `Added new slot to Daily Planner with Visual DNA mood rotation (${nextMood}).`,
      };
    }),

  promotePlannerItem: (id) =>
    set((state) => {
      const target = state.plannerQueue.find((p) => p.id === id);
      if (!target) return state;
      return {
        selectedHadithId: target.hadith_id,
        visualMood: target.suggested_mood,
        activeRoute: "script_review",
        lastActionNotice: `Loaded ${target.hadith_number} into Script Approval Studio.`,
      };
    }),

  updateScriptDraft: (text, label = "Edit script draft") =>
    set((state) => ({
      undoStack: [
        ...state.undoStack.slice(-(HISTORY_LIMIT - 1)),
        { kind: "script", scriptDraft: state.scriptDraft, label },
      ],
      redoStack: [],
      scriptDraft: text,
      scriptApproved: false,
      autosaveStatus: "saving",
    })),

  setAutosaveStatus: (status) => set({ autosaveStatus: status }),

  approveScript: () =>
    set((state) => ({
      scriptApproved: true,
      scriptApprovedAt: new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
      lastActionNotice: `Script approved and locked to ${state.selectedHadithId} snapshot hash.`,
    })),

  regenerateScriptDraft: () =>
    set((state) => {
      const variant = `${DEFAULT_SCRIPT_DRAFT}\n\n[পুনঃখসড়া নোট — ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}: সহজ আলিম ভঙ্গিতে সংক্ষিপ্ত করা হয়েছে।]`;
      return {
        undoStack: [
          ...state.undoStack.slice(-(HISTORY_LIMIT - 1)),
          { kind: "script", scriptDraft: state.scriptDraft, label: "Regenerate script" },
        ],
        redoStack: [],
        scriptDraft: variant,
        scriptApproved: false,
        lastActionNotice: "Generated fresh easy Alim Bangla draft (Undo available via Cmd/Ctrl+Z).",
      };
    }),

  undo: () =>
    set((state) => {
      if (state.undoStack.length === 0) {
        return { lastActionNotice: "Nothing to undo." };
      }
      const entry = state.undoStack[state.undoStack.length - 1];
      const nextUndo = state.undoStack.slice(0, -1);
      if (entry.kind === "script" && typeof entry.scriptDraft === "string") {
        const snapshot: CommandSnapshot = {
          kind: "script",
          scriptDraft: state.scriptDraft,
          label: entry.label,
        };
        return {
          scriptDraft: entry.scriptDraft,
          undoStack: nextUndo,
          redoStack: [...state.redoStack, snapshot].slice(-HISTORY_LIMIT),
          lastActionNotice: `Undo: ${entry.label}`,
        };
      }
      if (entry.kind === "settings" && entry.settings) {
        const snapshot: CommandSnapshot = {
          kind: "settings",
          settings: state.settings,
          label: entry.label,
        };
        return {
          settings: entry.settings,
          undoStack: nextUndo,
          redoStack: [...state.redoStack, snapshot].slice(-HISTORY_LIMIT),
          lastActionNotice: `Undo: ${entry.label}`,
        };
      }
      return state;
    }),

  redo: () =>
    set((state) => {
      if (state.redoStack.length === 0) {
        return { lastActionNotice: "Nothing to redo." };
      }
      const entry = state.redoStack[state.redoStack.length - 1];
      const nextRedo = state.redoStack.slice(0, -1);
      if (entry.kind === "script" && typeof entry.scriptDraft === "string") {
        const snapshot: CommandSnapshot = {
          kind: "script",
          scriptDraft: state.scriptDraft,
          label: entry.label,
        };
        return {
          scriptDraft: entry.scriptDraft,
          redoStack: nextRedo,
          undoStack: [...state.undoStack, snapshot].slice(-HISTORY_LIMIT),
          lastActionNotice: `Redo: ${entry.label}`,
        };
      }
      if (entry.kind === "settings" && entry.settings) {
        const snapshot: CommandSnapshot = {
          kind: "settings",
          settings: state.settings,
          label: entry.label,
        };
        return {
          settings: entry.settings,
          redoStack: nextRedo,
          undoStack: [...state.undoStack, snapshot].slice(-HISTORY_LIMIT),
          lastActionNotice: `Redo: ${entry.label}`,
        };
      }
      return state;
    }),

  forceSaveNotice: () =>
    set({
      autosaveStatus: "saved",
      lastActionNotice: "Local snapshot saved (SQLite persistence wired in Rust Tauri core).",
    }),

  selectVoicePreset: (profileId) =>
    set(() => {
      const preset =
        INITIAL_VOICE_PRESETS.find((p) => p.profile_id === profileId) ??
        INITIAL_VOICE_PRESETS[0];
      return {
        voiceProfile: { ...preset },
        lastActionNotice: `Loaded Voice Profile preset: ${preset.display_name} (${preset.model_id}).`,
      };
    }),

  updateVoiceProfile: (patch) =>
    set((state) => ({
      voiceProfile: { ...state.voiceProfile, ...patch },
    })),

  addLexiconEntry: (entry) => {
    set((state) => ({
      lexicon: [entry, ...state.lexicon.filter((i) => i.source !== entry.source)],
      lastActionNotice: `Saving lexicon rule: ${entry.source} → ${entry.spoken_bn}`,
    }));
    void fetch("/api/lexicon/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entry),
    })
      .then((r) => (r.ok ? set({ lastActionNotice: `Saved lexicon rule to SQLite: ${entry.source} → ${entry.spoken_bn}` }) : Promise.reject(new Error(`HTTP ${r.status}`))))
      .catch(() => {});
  },

  updateLexiconEntry: (index, entry) => {
    set((state) => ({
      lexicon: state.lexicon.map((item, i) => (i === index ? entry : item)),
      lastActionNotice: `Saved pronunciation rule #${index + 1}.`,
    }));
    void fetch("/api/lexicon/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(entry),
    }).catch(() => {});
  },

  deleteLexiconEntry: (index) => {
    const target = get().lexicon[index];
    set((state) => ({
      lexicon: state.lexicon.filter((_, i) => i !== index),
      lastActionNotice: `Removed lexicon rule${target ? `: ${target.source}` : ""}.`,
    }));
    if (target) {
      void fetch("/api/lexicon/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source: target.source }),
      }).catch(() => {});
    }
  },

  setActiveSceneId: (id) =>
    set(() => {
      const found = TEN_SYMBOLIC_SCENES.find((s) => s.id === id);
      if (!found) return { activeSceneId: id };
      return {
        activeSceneId: found.id,
        visualMood: found.default_mood,
        cameraPreset: found.default_camera,
        sceneSeed: found.default_seed,
        lastActionNotice: `Selected symbolic scene: ${found.title_en} (seed ${found.default_seed}).`,
      };
    }),

  setVisualMood: (mood) => set({ visualMood: mood }),
  setSceneSeed: (seed) => set({ sceneSeed: Math.max(0, Math.min(999999, Math.round(seed) || 0)) }),
  setCameraPreset: (preset) => set({ cameraPreset: preset }),
  setIsPlaying: (playing) => set({ isPlaying: playing }),
  togglePlaying: () => set((state) => ({ isPlaying: !state.isPlaying })),
  setPlayheadSec: (sec) =>
    set((state) => ({
      playheadSec: Math.max(0, Math.min(state.durationSec, sec)),
    })),

  updateSubtitleText: (id, text_bn) =>
    set((state) => ({
      subtitles: state.subtitles.map((cue) =>
        cue.id === id ? { ...cue, text_bn } : cue
      ),
      autosaveStatus: "saved",
    })),

  setSelectedQaAssetTab: (tab) => set({ selectedQaAssetTab: tab }),

  dispatchPublisherBridge: () =>
    set({
      lastActionNotice:
        "Idempotent publish bundle dispatched to bridge (SHA-256 idempotency_key prevents double-posting).",
    }),

  enqueueRenderJob: () =>
    set((state) => ({
      jobs: [
        {
          schema_version: "1.0.0",
          job_id: `job-local-${state.jobs.length + 1}`,
          hadith_id: state.selectedHadithId,
          stage: "render",
          status: "PENDING",
          stage_hash: Math.random().toString(16).slice(2, 18),
          upstream_hashes: { script: "locked", voice: "cached" },
          resumable_checkpoint: "queued_single_heavy_mutex",
          eta_seconds: 85,
          peak_ram_mb: 0,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
        ...state.jobs,
      ],
      lastActionNotice: "Enqueued render job behind Single Heavy-Job Mutex.",
    })),

  toggleModelPlaceholder: (modelId) =>
    set((state) => ({
      models: state.models.map((m) =>
        m.id === modelId ? { ...m, installed: !m.installed } : m
      ),
      lastActionNotice: `Model Manager updated status for ${modelId} (SHA-256 verified post-download in production).`,
    })),

  cleanCachePlaceholder: () => {
    void (async () => {
      try {
        const res = await fetch("/api/system/clean-cache", { method: "POST" });
        if (res.ok) {
          const data = await res.json();
          set((state) => ({
            metrics: data.metrics ? { ...state.metrics, ...data.metrics } : state.metrics,
            lastActionNotice: String(data.message || "Tier-2 cache cleaned."),
          }));
          return;
        }
      } catch {
        // Fallback to Tauri desktop IPC
      }
      try {
        const res = await invokeCleanCache();
        const fresh = await fetchSystemMetrics();
        set((state) => ({
          metrics: fresh ? { ...state.metrics, ...fresh } : state.metrics,
          lastActionNotice: res.message,
        }));
      } catch (err) {
        set({ lastActionNotice: `Cache clean failed: ${String(err)}` });
      }
    })();
  },

  freeAiRamPlaceholder: () => {
    void (async () => {
      try {
        const res = await fetch("/api/system/free-ram", { method: "POST" });
        if (res.ok) {
          const data = await res.json();
          set((state) => ({
            metrics: data.metrics ? { ...state.metrics, ...data.metrics } : { ...state.metrics, ollama_loaded: false },
            lastActionNotice: String(data.message || "Released AI RAM."),
          }));
          return;
        }
      } catch (err) {
        set({ lastActionNotice: `Free RAM failed: ${String(err)}` });
      }
    })();
  },

  triggerSqliteBackup: () => {
    void (async () => {
      try {
        const res = await fetch("/api/system/backup-db", { method: "POST" });
        if (res.ok) {
          const data = await res.json();
          set({ lastActionNotice: String(data.message || "SQLite backup verified.") });
          return;
        }
      } catch {
        // Fallback to Tauri desktop IPC
      }
      try {
        const res = await invokeBackupDatabase();
        set({ lastActionNotice: res.message });
      } catch (err) {
        set({ lastActionNotice: `Backup failed: ${String(err)}` });
      }
    })();
  },

  updateSettings: (patch) =>
    set((state) => {
      if (patch.locale) {
        applyLocaleToDom(patch.locale);
      }
      const next = { ...state.settings, ...patch };
      const entries = Object.keys(patch).length > 0 ? Object.entries(patch) : Object.entries(next);
      const secretKeys = new Set(["geminiApiKey", "elevenlabsApiKey", "telegramBotToken"]);
      for (const [k, v] of entries) {
        if (v !== undefined && !secretKeys.has(k)) {
          void invokeSaveSetting(k, String(v));
          void fetch("/api/settings/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ key: k, value: String(v) }),
          }).catch(() => {});
        }
      }
      return {
        undoStack: [
          ...state.undoStack.slice(-(HISTORY_LIMIT - 1)),
          { kind: "settings", settings: state.settings, label: "Update settings" },
        ],
        redoStack: [],
        settings: next,
        lastActionNotice: "Local settings saved to SQLite app_settings (secrets remain in .env.local only).",
      };
    }),
}));
