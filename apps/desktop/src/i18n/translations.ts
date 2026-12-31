import type { UiLocale } from "../stores/studioStore";

export type StudioRoute =
  | "dashboard"
  | "books"
  | "vault"
  | "planner"
  | "script_review"
  | "voice"
  | "scene_studio"
  | "timeline"
  | "queue"
  | "models"
  | "connections"
  | "settings";

export const NAV_LABELS: Record<UiLocale, Record<StudioRoute, string>> = {
  en: {
    dashboard: "Overview",
    vault: "Hadith Vault",
    books: "Book Library",
    planner: "Planner & Dedupe",
    script_review: "Script Studio",
    voice: "Voice Studio",
    scene_studio: "Scene & VFX",
    timeline: "Timeline & SRT",
    queue: "Exports & Publish",
    models: "Model Manager",
    connections: "Connections & Auto",
    settings: "Storage & Settings",
  },
  bn: {
    dashboard: "সারসংক্ষেপ",
    vault: "হাদিস ভল্ট",
    books: "গ্রন্থ লাইব্রেরি",
    planner: "পরিকল্পনা ও ডিডুপ",
    script_review: "স্ক্রিপ্ট স্টুডিও",
    voice: "ভয়েস স্টুডিও",
    scene_studio: "দৃশ্য ও ভিএফএক্স",
    timeline: "টাইমলাইন ও সাবটাইটেল",
    queue: "এক্সপোর্ট ও পাবলিশ",
    models: "মডেল ম্যানেজার",
    connections: "কানেকশন ও অটো",
    settings: "স্টোরেজ ও সেটিংস",
  },
};

export const NAV_GROUP_LABELS: Record<UiLocale, { studio: string; production: string; system: string }> = {
  en: {
    studio: "Library & Intake",
    production: "Production",
    system: "System",
  },
  bn: {
    studio: "লাইব্রেরি",
    production: "প্রোডাকশন",
    system: "সিস্টেম",
  },
};

export const UI_COPY = {
  en: {
    brandTitle: "Hadith Motion",
    brandSub: "M1 Local Studio",
    demoBanner:
      "Static preview mode — start the local server (`pnpm dev` or `pnpm tauri:dev`) to connect your live SQLite Vault.",
    themeLight: "Light",
    themeDark: "Dark",
    switchToDark: "Switch to Studio Dark theme",
    switchToLight: "Switch to Sweet Light theme",
    switchLang: "Switch UI language to Bangla",
    shortcutsTitle: "Keyboard Shortcuts",
    ramLabel: "M1 RAM",
    cacheLabel: "Cache",
    cleanCache: "Clean",
    freeRam: "Free RAM",
    phaseBadge: "Local · M1 8GB",
    openMenu: "Open navigation menu",
    closeMenu: "Close navigation menu",
    saveNow: "Save",
    savedLabel: "Saved",
    savingLabel: "Editing…",
    undo: "Undo",
    redo: "Redo",
    approve: "Approve & Lock",
    regenerate: "Generate Draft",
    searchPlaceholder: "Search narrator, number, text…",
    importPdf: "Import PDF to Vault",
  },
  bn: {
    brandTitle: "হাদিস মোশন",
    brandSub: "লোকাল স্টুডিও",
    demoBanner:
      "স্ট্যাটিক প্রিভিউ — লাইভ SQLite ভল্ট যুক্ত করতে `pnpm dev` অথবা `pnpm tauri:dev` চালু করুন।",
    themeLight: "লাইট",
    themeDark: "ডার্ক",
    switchToDark: "স্টুডিও ডার্ক থিমে যান",
    switchToLight: "সুইট লাইট থিমে যান",
    switchLang: "ইউআই ভাষা ইংরেজিতে পরিবর্তন করুন",
    shortcutsTitle: "কীবোর্ড শর্টকাট",
    ramLabel: "M1 র‍্যাম",
    cacheLabel: "ক্যাশ",
    cleanCache: "ক্লিন",
    freeRam: "ফ্রি র‍্যাম",
    phaseBadge: "লোকাল · M1 8GB",
    openMenu: "মেনু খুলুন",
    closeMenu: "মেনু বন্ধ করুন",
    saveNow: "সংরক্ষণ",
    savedLabel: "সংরক্ষিত",
    savingLabel: "এডিট হচ্ছে…",
    undo: "আনডু",
    redo: "রিডু",
    approve: "অনুমোদন ও লক",
    regenerate: "খসড়া তৈরি",
    searchPlaceholder: "রাবী, নম্বর বা অনুবাদ খুঁজুন…",
    importPdf: "ভল্টে PDF যুক্ত করুন",
  },
} as const;
