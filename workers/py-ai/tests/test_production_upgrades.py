"""Unit tests for production-grade voice, live graphics, and full-Hadith script upgrades."""

from __future__ import annotations

import pathlib
import sqlite3
import sys
import tempfile
import types
import unittest

PY_AI_DIR = pathlib.Path(__file__).resolve().parents[1]
if str(PY_AI_DIR) not in sys.path:
    sys.path.insert(0, str(PY_AI_DIR))

import build_synced_audio  # noqa: E402
import hadith_script_agent  # noqa: E402
import render_cinema_film  # noqa: E402


class TestProductionUpgrades(unittest.TestCase):
    def test_extract_interaction_audio_bytes(self) -> None:
        fake_obj = types.SimpleNamespace(
            output_audio=types.SimpleNamespace(data=b"RIFFdemo", mime_type="audio/wav"),
            steps=[],
        )
        raw, mime = build_synced_audio._extract_interaction_audio_bytes(fake_obj)
        self.assertEqual(raw, b"RIFFdemo")
        self.assertEqual(mime, "audio/wav")
        self.assertIn("warm", build_synced_audio.DEFAULT_STORYTELLER_STYLE.lower())
        self.assertIn("heartfelt", build_synced_audio.DEFAULT_STORYTELLER_STYLE.lower())

    def test_stage_html_has_production_polish_and_clean_credit(self) -> None:
        manifest = {
            "book_name_bn": "রিয়াদুস সালেহীন (১-৪ খন্ড)",
            "hadith_number": "১১",
            "grade": "সহীহ",
            "grade_source": "ইমাম বুখারী ও মুসলিম",
            "duration_sec": 30.0,
            "beats": [
                {
                    "scene": "scene1_arch.jpg",
                    "mood": "fajr",
                    "icon": "book",
                    "fx_preset": "god_rays",
                    "live_svg": "live_mandala_halo",
                    "start_sec": 0.0,
                    "end_sec": 6.0,
                    "arabic": "إِنَّ اللَّهَ كَتَبَ الْحَسَنَاتِ",
                    "pill": "ভালো নিয়ত",
                    "word_timings": [{"word": "আল্লাহ", "start_ms": 200, "end_ms": 700}],
                }
            ],
        }
        html = render_cinema_film.build_stage_html(manifest)
        self.assertIn("id=\"film-grain\"", html)
        self.assertIn("phrase-progress-fill", html)
        self.assertIn("word-bar-fill", html)
        self.assertIn("paginateWords", html)
        self.assertIn("padding: 132px 58px 258px", html)
        self.assertIn("cleanDisplayPill", html)
        self.assertIn("isSpeakingNow", html)
        self.assertNotIn("হাদিস মোশন স্টুডিও · islamic-reel-pl", html)
        self.assertIn("হাদিস মোশন স্টুডিও", html)

    def test_pick_core_arabic_matn_skips_narrator_chain(self) -> None:
        raw = "عَنْ أَبِي هُرَيْرَةَ رَضِيَ اللَّهُ عَنْهُ قَالَ: قَالَ رَسُولُ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ: إِنَّ اللَّهَ لَا يَنْظُرُ إِلَى صُوَرِكُمْ وَأَمْوَالِكُمْ"
        matn = hadith_script_agent.pick_core_arabic_matn(raw, max_words=8)
        self.assertTrue(matn.startswith("إِنَّ اللَّهَ"))

    def test_upgrade_existing_scripts_backs_up_and_preserves_locked_fields(self) -> None:
        orig_bn = (
            "আবু হুরাইরা (রা.) বলেন, রাসূলুল্লাহ (সা.) বলেছেন: "
            "যে ব্যক্তি আল্লাহর ওপর ঈমান রাখে এবং পরকালে বিশ্বাস রাখে, সে যেন উত্তম কথা বলে অথবা চুপ থাকে। "
            "আর যে প্রতিবেশীকে সম্মান করে, আল্লাহ তার ঘরে বরকত দান করেন।"
        )
        orig_ar = "مَنْ كَانَ يُؤْمِنُ بِاللَّهِ وَالْيَوْمِ الآخِرِ"
        with tempfile.TemporaryDirectory() as td:
            db = pathlib.Path(td) / "test.db"
            conn = sqlite3.connect(str(db))
            conn.execute(
                """
                CREATE TABLE hadiths (
                    id TEXT PRIMARY KEY,
                    sort_order INTEGER,
                    book_name_bn TEXT,
                    hadith_number TEXT,
                    grade TEXT,
                    grade_source TEXT,
                    narrator_bn TEXT,
                    arabic_text TEXT,
                    bangla_translation TEXT,
                    spoken_script_bn TEXT
                )
                """
            )
            conn.execute(
                "INSERT INTO hadiths VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    "t-1", 1, "রিয়াদুস সালেহীন (১-৪ খন্ড)", "৫৫", "সহীহ", "ইমাম বুখারী",
                    "আবু হুরাইরা (রা.)", orig_ar, orig_bn, "ভালো কথা বলো।",
                ),
            )
            conn.commit()
            conn.close()

            res = hadith_script_agent.upgrade_existing_scripts(
                db, hadith_ids=["t-1"], limit=1, min_coverage=85.0, use_ai=False
            )
            self.assertEqual(res["upgraded_count"], 1)
            self.assertGreaterEqual(res["upgraded"][0]["new_coverage_pct"], 85.0)

            conn = sqlite3.connect(str(db))
            row = conn.execute("SELECT arabic_text, bangla_translation, grade, grade_source, spoken_script_bn FROM hadiths WHERE id='t-1'").fetchone()
            bak = conn.execute("SELECT old_script_bn, new_coverage_pct FROM spoken_script_backups WHERE hadith_id='t-1'").fetchone()
            conn.close()

            # Locked fields MUST remain byte-identical!
            self.assertEqual(row[0], orig_ar)
            self.assertEqual(row[1], orig_bn)
            self.assertEqual(row[2], "সহীহ")
            self.assertEqual(row[3], "ইমাম বুখারী")
            self.assertIn("উত্তম কথা", row[4])
            self.assertNotIn("১-৪ খন্ড", row[4])
            # Backup MUST preserve old script!
            self.assertEqual(bak[0], "ভালো কথা বলো।")
            self.assertGreaterEqual(bak[1], 85.0)


if __name__ == "__main__":
    unittest.main()
