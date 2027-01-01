"""Comprehensive unit tests for workers/py-ai/ and evals/run_eval.py.

Run with:
    python3 -m unittest discover -s workers/py-ai/tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
import warnings
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
PY_AI_DIR = REPO_ROOT / "workers" / "py-ai"
EVALS_DIR = REPO_ROOT / "evals"

for p in (str(PY_AI_DIR), str(EVALS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import bijoy_to_unicode as bijoy  # noqa: E402
import pdf_extract  # noqa: E402
import run_eval  # noqa: E402
import script_writer  # noqa: E402
import voice_master  # noqa: E402
import word_align_bn  # noqa: E402
from voice_adapters import (  # noqa: E402
    BanglaBoxBnAdapter,
    ChatterboxBnAdapter,
    EdgeTtsAdapter,
    ElevenLabsV3Adapter,
    GeminiTtsAdapter,
    VoiceSynthesisRequest,
)
from voice_adapters.bangla_vits import BanglaVitsAdapter  # noqa: E402
from voice_adapters.elevenlabs import ElevenLabsAdapter  # noqa: E402


SAMPLE_HADITH = {
    "id": "bukhari_6412",
    "book_slug": "sahih-bukhari",
    "book_name_bn": "সহীহ বুখারী",
    "hadith_number": "৬৪১২",
    "narrator_bn": "আবু হুরাইরা (রা.)",
    "grade": "সহীহ",
    "grade_source": "ইমাম বুখারী",
    "arabic_text": "نِعْمَتَانِ مَغْبُونٌ فِيهِمَا كَثِيرٌ مِنَ النَّاسِ الصِّحَّةُ وَالْفَرَاغُ",
    "bangla_translation": "দুটি নেয়ামত এমন আছে যে বিষয়ে বহু মানুষ ধোঁকায় পতিত: সুস্থতা ও অবসর সময়।",
    "source_pdf_file": "sahih_bukhari_bn.pdf",
    "source_pdf_page": 112,
}


class TestBijoyToUnicode(unittest.TestCase):
    def test_pre_base_kar_reordering(self) -> None:
        # wK -> কি, ‡K -> কে, ˆK -> কৈ
        self.assertEqual(bijoy.bijoy_to_unicode("wK"), "কি")
        self.assertEqual(bijoy.bijoy_to_unicode("‡K"), "কে")
        self.assertEqual(bijoy.bijoy_to_unicode("ˆK"), "কৈ")

    def test_o_and_ou_kar_folding(self) -> None:
        # ‡Kv -> কো, ‡KŠ -> কৌ
        self.assertEqual(bijoy.bijoy_to_unicode("‡Kv"), "কো")
        self.assertEqual(bijoy.bijoy_to_unicode("‡KŠ"), "কৌ")

    def test_reph_reordering(self) -> None:
        # Kg© -> কর্ম, ag© -> ধর্ম
        self.assertEqual(bijoy.bijoy_to_unicode("Kg©"), "কর্ম")
        self.assertEqual(bijoy.bijoy_to_unicode("ag©"), "ধর্ম")

    def test_conjuncts_and_digits(self) -> None:
        self.assertEqual(bijoy.bijoy_to_unicode("¶"), "ক্ষ")
        self.assertEqual(bijoy.bijoy_to_unicode("Á"), "জ্ঞ")
        self.assertEqual(bijoy.bijoy_to_unicode("12345"), "১২৩৪৫")
        self.assertEqual(bijoy.bijoy_to_unicode("123", convert_digits=False), "123")

    def test_looks_like_bijoy_detector(self) -> None:
        self.assertTrue(bijoy.looks_like_bijoy("Avwg evsjvq K_v ewj|"))
        self.assertFalse(bijoy.looks_like_bijoy("আমি বাংলায় কথা বলি।"))


class TestPdfExtract(unittest.TestCase):
    def test_classify_page_mode(self) -> None:
        self.assertEqual(pdf_extract.classify_page_mode("", image_count=1), "scanned")
        self.assertEqual(
            pdf_extract.classify_page_mode("Avwg evsjvq nvw`m cwo| ‡mB mv‡_ Avgwj Kiæb", image_count=0),
            "mixed_bijoy",
        )
        self.assertEqual(
            pdf_extract.classify_page_mode(
                "সহীহ বুখারী হাদিস নম্বর ৬৪১২: দুটি নেয়ামত সম্পর্কে রাসূলুল্লাহ বলেছেন।",
                image_count=0,
            ),
            "text_unicode",
        )

    def test_hadith_number_regex_bangla_and_arabic_indic(self) -> None:
        text_bn = "হাদিস নম্বর ৬৪১২: সুস্থতা ও অবসর সময়।"
        nums_bn = pdf_extract.extract_hadith_numbers(text_bn)
        self.assertEqual(nums_bn[0]["ascii"], "6412")
        self.assertEqual(nums_bn[0]["raw"], "৬৪১২")

        text_ar = "حديث رقم ٦٤١٢: نعمتان مغبون فيهما"
        nums_ar = pdf_extract.extract_hadith_numbers(text_ar)
        self.assertEqual(nums_ar[0]["ascii"], "6412")

    def test_parse_page_range(self) -> None:
        self.assertEqual(pdf_extract.parse_page_range("1-3, 5", total_pages=10), [1, 2, 3, 5])
        with self.assertRaises(ValueError):
            pdf_extract.parse_page_range("5-2")

    def test_missing_fitz_reports_clear_error(self) -> None:
        with mock.patch.dict(sys.modules, {"fitz": None}):
            with self.assertRaises(RuntimeError) as ctx:
                pdf_extract._require_pymupdf()
            self.assertIn("PyMuPDF", str(ctx.exception))


class TestScriptWriterAndGrounding(unittest.TestCase):
    def test_ollama_payload_always_sets_keep_alive_zero(self) -> None:
        for model in ("qwen3:4b", "qwen3.5:4b"):
            payload = script_writer.build_ollama_payload("test prompt", model=model)
            self.assertEqual(payload["keep_alive"], "0s")
            self.assertEqual(payload["model"], model)
            self.assertFalse(payload["stream"])

    def test_template_script_passes_grounding_at_100(self) -> None:
        result = script_writer.generate_script(SAMPLE_HADITH, provider="template")
        self.assertTrue(result["verification"]["passed"])
        self.assertEqual(result["verification"]["grounding_pct"], 100.0)
        self.assertIn("সহীহ (ইমাম বুখারী)", result["script_text"])

    def test_grounding_catches_fabricated_hadith_number(self) -> None:
        clean = script_writer.build_template_script(SAMPLE_HADITH)
        bad = clean.replace("৬৪১২", "৯৯৯৯")
        res = script_writer.verify_script_grounding(SAMPLE_HADITH, bad)
        self.assertFalse(res["passed"])
        self.assertIn("9999", res["mismatched_hadith_numbers"])
        self.assertLess(res["grounding_pct"], 100.0)

    def test_grounding_catches_missing_grade_source(self) -> None:
        clean = script_writer.build_template_script(SAMPLE_HADITH)
        bad = clean.replace(" (ইমাম বুখারী)", "")
        res = script_writer.verify_script_grounding(SAMPLE_HADITH, bad)
        self.assertFalse(res["passed"])
        self.assertTrue(res["missing_grade_source"])
        self.assertLess(res["grounding_pct"], 100.0)

    def test_grounding_catches_altered_arabic_matn(self) -> None:
        clean = script_writer.build_template_script(SAMPLE_HADITH)
        bad = clean.replace("وَٱلْفَرَاغُ", "وَغَيْرُهُ").replace("وَالْفَرَاغُ", "وَالْمَالُ")
        res = script_writer.verify_script_grounding(SAMPLE_HADITH, bad)
        self.assertFalse(res["passed"])
        self.assertTrue(res["arabic_altered"])


class TestVoiceMaster(unittest.TestCase):
    def test_load_real_lexicon_and_apply(self) -> None:
        lex = voice_master.load_lexicon()
        self.assertEqual(lex["version"], "2.0.0")
        processed, applied = voice_master.apply_lexicon("রাসূলুল্লাহ সা. বুখারী শরীফে বলেছেন।", lex)
        self.assertIn("সাল্লাল্লাহু আলাইহি ওয়া সাল্লাম", processed)
        self.assertIn("বু-খা-রী", processed)
        self.assertGreaterEqual(len(applied), 2)

    def test_chunk_bangla_preserves_honorifics(self) -> None:
        text = "আবু হুরাইরা রা. বর্ণনা করেন। রাসূলুল্লাহ সা. বলেছেন, সময় মূল্যবান।"
        chunks = voice_master.chunk_bangla_script(text, max_chars=240)
        self.assertEqual(len(chunks), 1)
        self.assertIn("রা.", chunks[0])
        self.assertIn("সা.", chunks[0])

    def test_presets_exist_and_follow_audio_targets(self) -> None:
        for preset_id in ("alim_deep", "gentle_nasihat", "dramatic_reminder"):
            p = voice_master.get_voice_profile(preset_id)
            self.assertEqual(p["target_lufs"], -14.0)
            self.assertEqual(p["true_peak_dbtp"], -1.0)
            self.assertEqual(p["ambience_gain_db"], -24.0)

    def test_ffmpeg_loudnorm_and_ambience_args(self) -> None:
        pass1 = voice_master.build_loudnorm_pass1_cmd(Path("in.wav"))
        joined1 = " ".join(pass1)
        self.assertIn("I=-14.0", joined1)
        self.assertIn("TP=-1.0", joined1)
        self.assertIn("equalizer=f=150", joined1)
        self.assertIn("acompressor=", joined1)

        sample_stderr = json.dumps(
            {
                "input_i": "-18.42",
                "input_tp": "-3.10",
                "input_lra": "6.50",
                "input_thresh": "-28.60",
                "target_offset": "0.12",
            }
        )
        stats = voice_master.parse_loudnorm_stats(sample_stderr)
        pass2 = voice_master.build_loudnorm_pass2_cmd(Path("in.wav"), Path("out.wav"), stats)
        joined2 = " ".join(pass2)
        self.assertIn("measured_I=-18.42", joined2)
        self.assertIn("linear=true", joined2)

        mix = voice_master.build_ambience_mix_cmd(Path("vox.wav"), Path("amb.wav"), Path("final.wav"))
        self.assertIn("-24.0dB", " ".join(mix))

        with self.assertRaises(ValueError):
            voice_master.build_ambience_mix_cmd(
                Path("vox.wav"), Path("amb.wav"), Path("final.wav"), ambience_gain_db=-10.0
            )


class TestVoiceAdapters(unittest.TestCase):
    def _req(self, **kwargs) -> VoiceSynthesisRequest:
        return VoiceSynthesisRequest(
            text_bn_phonetic="আসসালামু আলাইকুম।",
            output_wav=Path("/tmp/hms_test_voice.wav"),
            **kwargs,
        )

    def test_gemini_tts_request_uses_v1beta_and_speech_metadata(self) -> None:
        adapter = GeminiTtsAdapter()
        payload = adapter.build_request(self._req())
        self.assertEqual(payload["model"], "gemini-3.8-flash-tts")
        self.assertEqual(payload["api_version"], "v1beta")
        self.assertEqual(payload["language_code"], "bn-BD")
        ann = payload["input"][0]["content"][0]["annotations"][0]
        self.assertEqual(ann["type"], "speech_metadata")
        self.assertIn("Alim", ann["style"])

    def test_elevenlabs_v3_locks_model_and_rejects_unsupported(self) -> None:
        ok = ElevenLabsV3Adapter(voice_id="voice_123")
        self.assertEqual(ok.model_id, "eleven_v3")
        req = ok.build_request(self._req())
        self.assertEqual(req["payload"]["model_id"], "eleven_v3")

        for bad_model in ("eleven_multilingual_v2", "eleven_flash_v2_5", "eleven_monolingual_v1"):
            with self.assertRaises(ValueError):
                ElevenLabsV3Adapter(model_id=bad_model)
            with self.assertRaises(ValueError):
                ok.build_request(self._req(model_id=bad_model))

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            with self.assertRaises(ValueError):
                ElevenLabsAdapter(model_id="eleven_multilingual_v2")
            self.assertTrue(any(issubclass(w.category, DeprecationWarning) for w in caught))

    def test_edge_tts_uses_pradeep_male_voice(self) -> None:
        adapter = EdgeTtsAdapter()
        self.assertEqual(adapter.voice_id, "bn-BD-PradeepNeural")
        with self.assertRaises(ValueError):
            EdgeTtsAdapter(voice_id="bn-BD-NabanitaNeural")

    def test_banglabox_requires_consent_verified(self) -> None:
        adapter = BanglaBoxBnAdapter(consent_verified=False)
        with self.assertRaises(PermissionError):
            adapter.synthesize(self._req(consent_verified=False))

        legacy = ChatterboxBnAdapter(consent_verified=False)
        with self.assertRaises(PermissionError):
            legacy.synthesize(self._req(consent_verified=False))

        with self.assertRaises(ValueError):
            BanglaBoxBnAdapter(model_id="EMTIAZZ/bangladeshi-bangla-tts-xtts-v2")

        # Excluded female VITS adapter must refuse synthesis.
        with self.assertRaises(ValueError):
            BanglaVitsAdapter().synthesize(self._req())


class TestWordAlignmentAndSrt(unittest.TestCase):
    def test_pause_shift_400ms_exact_and_non_mutating(self) -> None:
        words = [
            {"word": "আজকের", "start_ms": 0, "end_ms": 420, "confidence": 0.96},
            {"word": "মূল", "start_ms": 1500, "end_ms": 1820, "confidence": 0.97},
            {"word": "শিক্ষা", "start_ms": 1850, "end_ms": 2300, "confidence": 0.95},
        ]
        shifted = word_align_bn.shift_word_timings_after_pause(words, insert_at_ms=1500, offset_ms=400)
        self.assertEqual(shifted[0]["start_ms"], 0)
        self.assertEqual(shifted[1]["start_ms"], 1900)
        self.assertEqual(shifted[1]["end_ms"], 2220)
        self.assertEqual(shifted[2]["start_ms"], 2250)
        self.assertEqual(shifted[2]["end_ms"], 2700)
        # Ensure original list was not mutated.
        self.assertEqual(words[1]["start_ms"], 1500)

    def test_format_srt(self) -> None:
        words = [
            {"word": "সকল", "start_ms": 0, "end_ms": 300, "confidence": 0.95},
            {"word": "আমল", "start_ms": 320, "end_ms": 750, "confidence": 0.96},
            {"word": "নিয়তের", "start_ms": 1150, "end_ms": 1600, "confidence": 0.94},
        ]
        srt = word_align_bn.format_srt(words, max_words_per_cue=2)
        self.assertIn("1\n00:00:00,000 --> 00:00:00,750\nসকল আমল", srt)
        self.assertIn("2\n00:00:01,150 --> 00:00:01,600\nনিয়তের", srt)


class TestEvalHarness(unittest.TestCase):
    def test_cer_and_wer(self) -> None:
        self.assertEqual(run_eval.compute_cer("আমি", "আমি"), 0.0)
        self.assertGreater(run_eval.compute_cer("বাংলা", "বাংল"), 0.0)
        self.assertEqual(run_eval.compute_wer("সকল আমল নিয়তের ওপর", "সকল আমল নিয়তের ওপর"), 0.0)
        self.assertAlmostEqual(run_eval.compute_wer("a b c d", "a b x d"), 0.25)

    def test_timestamp_errors_median_p95(self) -> None:
        ref = [{"word": f"w{i}", "start_ms": i * 500, "end_ms": i * 500 + 300} for i in range(10)]
        pred = [{"word": f"w{i}", "start_ms": i * 500 + (i * 10), "end_ms": i * 500 + 300 + (i * 10)} for i in range(10)]
        stats = run_eval.compute_timestamp_errors_ms(ref, pred)
        self.assertEqual(stats["matched_count"], 10)
        self.assertAlmostEqual(stats["median_ms"], 45.0)
        self.assertAlmostEqual(stats["p95_ms"], 85.5)

    def test_determinism_hash_check(self) -> None:
        digest = "a" * 64
        self.assertTrue(run_eval.check_determinism_hash(digest, digest)["matched"])
        self.assertFalse(run_eval.check_determinism_hash(digest, "b" * 64)["matched"])
        self.assertFalse(run_eval.check_determinism_hash("short", "short")["matched"])

    def test_evaluate_template_returns_incomplete_with_markdown(self) -> None:
        tpl_path = EVALS_DIR / "sample_golden_template.json"
        dataset = json.loads(tpl_path.read_text(encoding="utf-8"))
        report = run_eval.evaluate_dataset(dataset)
        self.assertEqual(report["overall_status"], "INCOMPLETE")
        self.assertTrue(report["is_template"])
        md = run_eval.render_markdown_report(report)
        self.assertIn("TEMPLATE ONLY" if "TEMPLATE ONLY" in md else "template fixture", md)


if __name__ == "__main__":
    unittest.main()
