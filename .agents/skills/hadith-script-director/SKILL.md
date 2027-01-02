---
name: hadith-script-director
description: Direct, draft, audit, and refine 100% complete, emotionally powerful, natural everyday Bangladeshi Bangla voiceover scripts for Hadith Reels with zero missing clauses, zero hallucination, gender-accurate honorifics, and dynamic duration scaling. Use whenever generating, rewriting, reviewing, or upgrading Hadith reel scripts inside islamic-reel-pl.
---

# Hadith Script Director (`hadith-script-director`)

> **Mission:** Every single Hadith Reel script must deliver **100% of the authentic Hadith content** (every clause, dialogue, condition, number, reward, warning, and ruling) in **powerful, heart-touching, easy everyday Bangladeshi Bangla** — never summarized down to a weak 30% snippet, never fabricated, and never dry book-translation prose.

## 1. Non-Negotiable Authenticity & Ethics Rules
- **Source of Truth:** Only SQLite verbatim `bangla_translation`, `arabic_text`, `narrator_bn`, `book_name_bn`, `hadith_number`, `grade`, and `grade_source`.
- **Zero Fabrication:** Never invent extra miracles, historical details, statistics, promises, or rulings not stated in the source Hadith.
- **Clean Spoken Book Name:** Always speak `রিয়াদুস সালেহীন` (NEVER `(১-৪ খন্ড)` or volume numbers) — SQLite keeps the original raw string untouched.
- **Gender-Accurate Honorifics:**
  - Female Companions (`আয়শা`, `ফাতেমা`, `হাফসা`, `খাদিজা`, `যয়নব`, `মায়মুনা`, `উম্মে সালামা`, `উম্মে হাবীবা`, `সাফিয়্যা`, `জুওয়াইরিয়া`, `আসমা`, `রুকাইয়া`, `উম্মে কুলসুম`, `সুমাইয়া`) → **`রাদিয়াল্লাহু আনহা`** (NEVER `আনহু`!).
  - Dual (`ইবনে আব্বাস`, `ইবনে উমর`) → `রাদিয়াল্লাহু আনহুমা` when appropriate; Male Companions → `রাদিয়াল্লাহু আনহু`.
  - Prophet Muhammad → `সাল্লাল্লাহু আলাইহি ওয়াসাল্লাম`.

## 2. Dynamic Beat & Duration Scaling (NO 8-Beat Hard Cap!)
Never crush a long Hadith into 8 beats / 150 words. Scale cleanly with the real Hadith length:
- **Short Hadith (`< 90` words):** `6–8` beats (`~125–155` words, `~45–60s`)
- **Medium Hadith (`90–180` words):** `8–11` beats (`~165–240` words, `~60–95s`)
- **Long Hadith (`180–300` words):** `11–14` beats (`~240–340` words, `~95–135s`)
- **Extra-Long Hadith (`300+` words):** `14–18` beats (split naturally by scene/dialogue, **zero omitted clauses**)

Target natural pacing: **`~125–138 WPM`** (warm, unhurried, human Bangladeshi storyteller cadence matching `job_riyadus--৬`).

## 3. Powerful 5-Part Storytelling Arc
1. **Pattern-Interrupt Hook (Beat 1):** One gripping question or relatable human tension taken directly from the Hadith's heart — makes viewers stop scrolling in 2 seconds. *(Ban generic intros like "একটা সুন্দর হাদিস জানুন" or "মুত্তাফাকুন আলাইহি এই হাদিসটি অত্যন্ত মর্যাদাপূর্ণ"!)*
2. **Crisp Source & Scene Entry (Beat 2):** Clean book name + Hadith number + narrator + instant entry into the moment (where/when it happened).
3. **Full Clause-by-Clause Story / Teaching (Beats 3 .. N-2):** Walk through **EVERY numbered clause** of the original `bangla_translation` in vivid, respectful everyday Bangladeshi Bangla — keeping every quote, question, answer, number, exception, reward, and warning intact! One beat = `16–28` clear words advancing the story forward (zero repetition).
4. **Sharp Real-Life Takeaway (Beat N-1):** Concrete daily-life reflection anchored strictly in the Hadith's lesson.
5. **Heartfelt Short Du'a & Action Closing (Beat N):** Sincere 1-sentence du'a + subtle question inviting reflection + clean source reference (`grade (grade_source)` stays in the on-screen locked pill).

## 4. Forbidden Weak / Bookish / Filler Phrases & Short-Sentence Rule
- **Short Breathable Sentences:** Every sentence **8–16 words**, every beat **≤ 22 words** (long 30-word sentences force TTS to rush and slur!).
- **Ban Archaic / Textbook Prose:** `অতএব`, `অতঃপর`, `একদা`, `এমতাবস্থায়`, `উপস্থিত হলেন`, `অন্বেষণকারী`, `অন্বেষণ`, `অবধি`, `জানাবাত`, `মলমূত্র ত্যাগ`, `নিদ্রার পর`, `মূলত`, `উদ্দেশ্যে`, `অর্থাৎ`, `পরম ভালোবেসে`, `সম্মানিত`, `নিবেদন করলেন`, `সম্পাদন`, `লিপিবদ্ধ`, `সংকল্প`, `ইচ্ছা পোষণ`, `পরিত্যাগ`, `প্রারম্ভে`, `প্রতিটি পদক্ষেপে`, `বারণ করেছেন`, `বিত্তবান`.
- **Replace With Warm Everyday Bangladeshi Bangla:** `তাই`, `এরপর`, `একদিন`, `এমন অবস্থায়`, `গেলেন`, `যে শিখতে চায়`, `শেখা`, `পর্যন্ত`, `বড় নাপাকি (গোসল ফরজ হওয়া)`, `টয়লেট/প্রস্রাব-পায়খানা`, `ঘুম থেকে ওঠার পর`, `আসলে`, `জন্য`, `মানে`, `ভীষণ ভালোবেসে`, `বললেন`, `করা`, `লিখে রাখা`, `নিয়ত`, `ছেড়ে দেয়`, `শুরুতে`, `প্রতিটা কাজে`, `মানা করেছেন`, `সচ্ছল`.
- **Ban Empty Filler:** `এই হাদিসটি অত্যন্ত মর্যাদাপূর্ণ`, `একটি চমৎকার ঘটনা এসেছে`, `জেনে নিই এই চমৎকার ঘটনা`, `আসুন জেনে নেই`, `বিস্তারিত জানি`, `খুবই গুরুত্বপূর্ণ একটি হাদিস`, `জীবনের প্রতিটি পদক্ষেপে`.
- **Ban Duplicate Beats:** Never retell the same point in two beats.
- **2-Part Balanced TTS Lock:** For scripts > 145 words, split cleanly into 2 equal halves with the same `Charon` voice + independent rate-guarded acoustic DP alignment (`1.1–3.4 wps`) so voice tone and captions stay locked from `00:00` to the final second!

## 5. Mandatory Two-Pass Verification Rubric (Implemented in `workers/py-ai/hadith_script_agent.py`)
1. **Clause Extraction:** Split verbatim `bangla_translation` into ordered content clauses.
2. **Pass 1 (Draft):** Provide ALL numbered clauses as a mandatory checklist.
3. **Critic Audit:** Compute **Clause Coverage %**, missing clauses list, filler hits, duplicate beats, book-name leaks, and honorific gender errors.
4. **Pass 2 (Auto-Refine):** If `clause_coverage < 85%` (or any critical number/dialogue clause is missing), run a targeted refinement pass weaving EVERY missing clause naturally into the script before finishing.
5. **Offline Guarantee:** If cloud LLM is unavailable, run deterministic full-clause simplification so **100% of clauses** are still narrated faithfully without dropping a single sentence.
