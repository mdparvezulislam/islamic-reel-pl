"""Spike 0A — Bangla Male Alim TTS Shootout (5 Hadith sentences w/ Arabic honorifics).

Providers evaluated:
  - gemini-3.8-flash-tts (bn-BD, v1beta, speech_metadata Alim style prompt)
  - eleven_v3 (NEVER eleven_multilingual_v2 or eleven_flash_v2_5 — verified no Bangla)
  - edge-tts (bn-BD-PradeepNeural male draft)
  - optional: EMTIAZZ/banglabox-bangladeshi-bangla-tts (MIT, consent-only)

Go/No-Go: Natural Bangladeshi male tone, 0 garbled Arabic honorifics, round-trip WER <= 12%.
"""

from __future__ import annotations

import json

SENTENCES_BN = [
    "আবু হুরাইরা রাদিয়াল্লাহু আনহু থেকে বর্ণিত।",
    "রাসূলুল্লাহ সাল্লাল্লাহু আলাইহি ওয়া সাল্লাম ইরশাদ করেছেন, নিয়তের ওপরই সকল আমল নির্ভরশীল।",
    "সহীহ বুখারী, হাদিস নম্বর ৬৪১২, মান: সহীহ (ইমাম বুখারী)।",
    "আজকের এই ব্যস্ত জীবনে আমরা অনেকেই সময়ের প্রকৃত মূল্য ভুলে যাই।",
    "তাই আসুন, আজ থেকেই প্রতিটি মুহূর্তকে নেক আমলের মাধ্যমে সাজিয়ে তুলি।",
]

PROVIDERS = [
    {"id": "gemini_tts", "model": "gemini-3.8-flash-tts", "status": "requires GEMINI_API_KEY"},
    {"id": "elevenlabs", "model": "eleven_v3", "status": "requires ELEVENLABS_API_KEY"},
    {"id": "edge_tts", "voice": "bn-BD-PradeepNeural", "status": "ready (free male draft)"},
]


def main() -> None:
    print(json.dumps({
        "spike": "0A_tts_shootout",
        "sentences": SENTENCES_BN,
        "providers": PROVIDERS,
        "go_no_go": {"round_trip_wer_max": 0.12, "garbled_honorifics_max": 0},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
