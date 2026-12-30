import lexiconJson from "../data/arabic_bangla_lexicon.json";

export interface LexiconEntry {
  source: string;
  spoken_bn: string;
  category: "honorific" | "book_name" | "grade" | "dhikr" | "custom";
  pause_after_ms: number;
}

export const DEFAULT_PRONUNCIATION_LEXICON: LexiconEntry[] =
  lexiconJson.entries as LexiconEntry[];

export function applyPronunciationLexicon(
  text: string,
  entries: LexiconEntry[] = DEFAULT_PRONUNCIATION_LEXICON
): string {
  let output = text;
  for (const entry of entries) {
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
