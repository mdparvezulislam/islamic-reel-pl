import lexiconJson from "../data/arabic_bangla_lexicon.json";

export type LexiconCategory =
  | "honorific"
  | "book_name"
  | "grade"
  | "dhikr"
  | "prophet"
  | "sahaba"
  | "islamic_term"
  | "custom";

export interface LexiconEntry {
  source: string;
  spoken_bn: string;
  category: LexiconCategory;
  pause_after_ms: number;
}

export const DEFAULT_PRONUNCIATION_LEXICON: LexiconEntry[] =
  lexiconJson.entries as LexiconEntry[];

/**
 * Applies Arabic-Bangla pronunciation rules longest-source-first so compound
 * honorifics/book names match before shorter abbreviations (e.g. `(রা. আনহুমা)` before `রা.`).
 */
export function applyPronunciationLexicon(
  text: string,
  entries: LexiconEntry[] = DEFAULT_PRONUNCIATION_LEXICON
): string {
  const ordered = [...entries].sort((a, b) => b.source.length - a.source.length);
  let output = text;
  for (const entry of ordered) {
    if (!entry.source) continue;
    output = output.split(entry.source).join(entry.spoken_bn);
  }
  return output;
}

export const MASTERING_DEFAULTS = {
  target_lufs: -14,
  ambience_gain_db: -24,
  low_mid_eq_hz: 150,
  pre_lesson_silence_sec: 0.4,
  paragraph_pause_sec: 0.65,
  chunk_gap_sec: 0.28,
} as const;
