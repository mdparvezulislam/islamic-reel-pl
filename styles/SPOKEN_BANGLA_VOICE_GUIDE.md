# Spoken Bangladeshi Bangla Voice Guide (Permanent Studio Rule)

> **Authority:** Mandatory rule for ALL Hadith narration scripts (`narration_bn`, `spoken_script_bn`) and TTS synthesis across `islamic-reel-pl`.

## 1. Strict Authenticity Separation
- **On-screen DB-locked fields (NEVER alter):** `arabic_text`, `bangla_translation` (inside Vault proof), `hadith_number`, `grade`, `grade_source`.
- **Spoken narration script (ALWAYS simplify):** Convert bookish/translation prose into **warm, natural, everyday Bangladeshi Bangla** — like two ordinary Bangladeshi people talking respectfully with each other.

## 2. Rules for Spoken Narration
1. **No word-for-word book reading.** Read the meaning, then explain it naturally in simple spoken sentences with **correct Bangla spelling**.
2. **Everyday words > heavy book words:**
   | Heavy Book Word (Avoid in Voice) | Natural Bangladeshi Word (Use in Voice) |
   |---|---|
   | অতএব / সুতরাং | তাই |
   | অতঃপর | এরপর / তারপর |
   | সম্পাদন করা | করা / শেষ করা |
   | লিপিবদ্ধ করা | লিখে রাখা |
   | বিনিময়ে | বদলে |
   | সংকল্প / ইচ্ছা পোষণ | মন থেকে নিয়ত / ইচ্ছা করা |
   | বিবৃত করা / বর্ণনা করতে গিয়ে | বলা / বোঝানো |
   | মহামান্বিত প্রভু | আল্লাহ তাআলা |
   | পরিপ্রেক্ষিতে | কারণে / নিয়ে |
   | যৎকিঞ্চিৎ | একটু / সামান্য |
   | প্রভৃতি | ইত্যাদি / এসব |
   | পরিত্যাগ করা | ছেড়ে দেওয়া |
   | প্রতিদান | সওয়াব / পুরস্কার |
   | প্রারম্ভে | শুরুতে |
   | ক্ষমা প্রার্থনা | মাফ চাওয়া |
   | অন্যায় আচরণ | খারাপ ব্যবহার / জুলুম |
3. **Short breathing sentences:** 8–14 words per sentence, natural pauses, zero robotic cadence.
4. **Pure Bangla text to TTS ONLY:** Never pass English style instructions inside the `contents` text sent to Gemini TTS.
5. **Respectful honorifics:** Keep natural spoken form (`সাল্লাল্লাহু আলাইহি ওয়াসাল্লাম`, `রাদিয়াল্লাহু আনহু`, `সুবহানাল্লাহ`).
6. **Zero hallucination:** Simplify the wording ONLY — never invent new promises, numbers, stories, or Hadith grading.
