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
  | "settings";

export const NAV_LABELS: Record<UiLocale, Record<StudioRoute, string>> = {
  en: {
    dashboard: "Dashboard",
    books: "Book Library",
    vault: "Hadith Vault",
    planner: "Daily Planner & Dedupe",
    script_review: "Script Approval Studio",
    voice: "Voice Studio",
    scene_studio: "3D Scene & VFX Studio",
    timeline: "Timeline & Subtitles",
    queue: "Render Queue & Outbox",
    models: "Isolated Model Manager",
    settings: "Storage, Backup & Settings",
  },
  bn: {
    dashboard: "ড্যাশবোর্ড",
    books: "গ্রন্থ লাইব্রেরি",
    vault: "হাদিস ভল্ট",
    planner: "দৈনিক পরিকল্পনা ও ডিডুপ",
    script_review: "স্ক্রিপ্ট অনুমোদন স্টুডিও",
    voice: "ভয়েস স্টুডিও",
    scene_studio: "৩ডি দৃশ্য ও ভিএফএক্স",
    timeline: "টাইমলাইন ও সাবটাইটেল",
    queue: "রেন্ডার কিউ ও আউটবক্স",
    models: "মডেল ম্যানেজার",
    settings: "স্টোরেজ, ব্যাকআপ ও সেটিংস",
  },
};

export const UI_COPY = {
  en: {
    brandTitle: "Hadith Motion Studio",
    brandSub: "islamic-reel-pl · M1 Local",
    demoBanner:
      "DEMO PREVIEW — Import a real verified PDF in Book Library to replace sample records before publishing.",
    themeLight: "Sweet Light",
    themeDark: "Studio Dark",
    switchToDark: "Switch to Studio Dark theme",
    switchToLight: "Switch to Sweet Light theme",
    switchLang: "Switch UI language to Bangla",
    shortcutsTitle: "Keyboard Shortcuts",
    ramLabel: "M1 Unified RAM",
    cacheLabel: "Cache",
    cleanCache: "Clean",
    freeRam: "Free RAM",
    phaseBadge: "Local-Only · M1 8GB",
    openMenu: "Open navigation menu",
    closeMenu: "Close navigation menu",
    saveNow: "Save Changes",
    savedLabel: "Saved locally",
    savingLabel: "Autosaving…",
    undo: "Undo",
    redo: "Redo",
    approve: "Approve Script",
    regenerate: "Regenerate Draft",
    searchPlaceholder: "Search narrator, number, chapter, Arabic…",
    allBooks: "All Books",
    allGrades: "All Grades",
    allStatuses: "All Statuses",
    importPdf: "Import Hadith PDF",
    planToday: "Plan Today's Video",
    sendToBridge: "Send to Publisher Bridge",
    playPreview: "Play Preview",
    pausePreview: "Pause Preview",
  },
  bn: {
    brandTitle: "হাদিস মোশন স্টুডিও",
    brandSub: "islamic-reel-pl · লোকাল M1",
    demoBanner:
      "ডেমো প্রিভিউ — প্রকাশের আগে গ্রন্থ লাইব্রেরিতে আসল যাচাইকৃত PDF যুক্ত করে নমুনা রেকর্ড প্রতিস্থাপন করুন।",
    themeLight: "সুইট লাইট",
    themeDark: "স্টুডিও ডার্ক",
    switchToDark: "স্টুডিও ডার্ক থিমে যান",
    switchToLight: "সুইট লাইট থিমে যান",
    switchLang: "ইউআই ভাষা ইংরেজিতে পরিবর্তন করুন",
    shortcutsTitle: "কীবোর্ড শর্টকাট",
    ramLabel: "M1 ইউনিফাইড র‍্যাম",
    cacheLabel: "ক্যাশ",
    cleanCache: "ক্লিন",
    freeRam: "র‍্যাম ফ্রি",
    phaseBadge: "লোকাল-অনলি · M1 8GB",
    openMenu: "নেভিগেশন মেনু খুলুন",
    closeMenu: "নেভিগেশন মেনু বন্ধ করুন",
    saveNow: "সংরক্ষণ করুন",
    savedLabel: "লোকালি সংরক্ষিত",
    savingLabel: "অটো-সেভ হচ্ছে…",
    undo: "আনডু",
    redo: "রিডু",
    approve: "স্ক্রিপ্ট অনুমোদন",
    regenerate: "পুনরায় তৈরি",
    searchPlaceholder: "রাবী, নম্বর, অধ্যায় বা আরবি খুঁজুন…",
    allBooks: "সকল গ্রন্থ",
    allGrades: "সকল মান",
    allStatuses: "সকল অবস্থা",
    importPdf: "হাদিস PDF যুক্ত করুন",
    planToday: "আজকের ভিডিও পরিকল্পনা",
    sendToBridge: "পাবলিশার ব্রিজে পাঠান",
    playPreview: "প্রিভিউ চালান",
    pausePreview: "বিরতি দিন",
  },
} as const;
