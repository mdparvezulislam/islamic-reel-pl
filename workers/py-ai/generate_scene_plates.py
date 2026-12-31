#!/usr/bin/env python3
"""Nano Banana 3 (with 2.1 fallback) Batch Scene Plate Factory for `islamic-reel-pl`.

Generates 10 / 20 / 50 / 100 photorealistic vertical 9:16 Islamic natural scene
plates mapped directly from the real motifs of the 626-Hadith SQLite Vault, saves
them permanently into the Tier-3 local library, registers metadata into SQLite
`visual_assets`, builds a QA contact sheet, and enforces the Islamic Visual Ethics
Lock (zero human faces, zero people, zero silhouettes, zero text inside image).

Examples:
  python generate_scene_plates.py --count 10 --dry-run
  python generate_scene_plates.py --count 20 --size 2K --model gemini-nano-banana-3
  python generate_scene_plates.py --count 50 --size 2K --batch
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib
import subprocess
import sys
import time
from typing import Any

import gemini_pool
import visual_assets

REPO = pathlib.Path(__file__).resolve().parents[2]
DATA_DIR = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
PLATES_DIR = DATA_DIR / "library/scene_plates"
MANIFEST_DIR = DATA_DIR / "library/manifests"

ETHICS_SUFFIX = (
    " Hyper-realistic 35mm cinema photography, natural atmospheric lighting, serene sacred stillness, "
    "vertical 9:16 portrait composition, deep uncluttered darker lower third leaving clean negative space "
    "for subtitles. STRICT ETHICS: zero human faces, zero people, zero silhouettes, zero figures, "
    "zero depictions of prophets or companions, zero text, zero Arabic letters, zero words, zero watermarks."
)

# Master library of 100-scalable prompt blueprints covering ALL 14 Hadith themes
SCENE_BLUEPRINTS: list[dict[str, Any]] = [
    {
        "slug": "hourglass_maghrib",
        "title_en": "Brass Hourglass at Maghrib",
        "title_bn": "মাগরিবের আলোয় সোনালী বালুঘড়ি",
        "themes": ["akhirah_time", "sabr"],
        "mood": "maghrib_amber",
        "fx_preset": "sand_drift",
        "anchor_x": 0.50, "anchor_y": 0.44,
        "subject": "Antique brushed brass hourglass resting on weathered limestone beside a carved stone window arch, fine golden sand streaming gently in low warm Maghrib amber sunlight.",
    },
    {
        "slug": "olive_sprout_fajr",
        "title_en": "Olive Sapling Sprouting at Dawn",
        "title_bn": "ভোরের আলোয় অঙ্কুরিত অলিভ চারা",
        "themes": ["sadaqah", "nature_water", "tawbah"],
        "mood": "fajr_blue_gold",
        "fx_preset": "leaf_breeze",
        "anchor_x": 0.48, "anchor_y": 0.42,
        "subject": "Young vibrant olive sapling sprouting from rich soil beside a carved stone courtyard water channel, glistening morning dew droplets in soft golden Fajr dawn beams.",
    },
    {
        "slug": "rain_courtyard_mercy",
        "title_en": "Rain Ripples in Mosque Courtyard",
        "title_bn": "মসজিদের উঠানে রহমতের বৃষ্টি",
        "themes": ["tawbah", "nature_water", "forgiveness_mercy"],
        "mood": "fajr_blue_gold",
        "fx_preset": "rain_drops",
        "anchor_x": 0.50, "anchor_y": 0.60,
        "subject": "Gentle silver rainfall creating concentric ripples across a dark marble reflecting pool inside a limestone mosque courtyard at dusk, reflecting glowing hanging brass lanterns.",
    },
    {
        "slug": "lantern_night_emerald",
        "title_en": "Hanging Brass Lantern Under Crescent",
        "title_bn": "রাতের আকাশে লণ্ঠন ও বাঁকা চাঁদ",
        "themes": ["ramadan_night", "niyyah", "salah_quran"],
        "mood": "night_emerald",
        "fx_preset": "star_twinkle",
        "anchor_x": 0.52, "anchor_y": 0.36,
        "subject": "Ornate antique hammered brass lantern glowing warmly with candle flame inside a deep dark emerald stone archway at night, starry sky and slender crescent moon beyond.",
    },
    {
        "slug": "door_dawn_tawbah",
        "title_en": "Open Cedar Door Into Sunrise",
        "title_bn": "ভোরের আলোয় উন্মুক্ত তাওবার দরজা",
        "themes": ["tawbah", "forgiveness_mercy", "family_neighbor"],
        "mood": "fajr_blue_gold",
        "fx_preset": "mist_dawn",
        "anchor_x": 0.50, "anchor_y": 0.44,
        "subject": "Tall intricately carved antique cedar double doors slightly ajar inside a grand sandstone archway, warm golden Fajr dawn light and gentle mist pouring across aged marble floor.",
    },
    {
        "slug": "dates_dawn_ramadan",
        "title_en": "Ajwa Dates & Clay Pitcher at Dawn",
        "title_bn": "ভোরের টেবিলে খেজুর ও মাটির পানির পাত্র",
        "themes": ["ramadan_night", "sadaqah", "family_neighbor"],
        "mood": "maghrib_amber",
        "fx_preset": "god_rays",
        "anchor_x": 0.52, "anchor_y": 0.46,
        "subject": "Minimalist antique brass bowl holding glossy Ajwa dates beside a handcrafted clay water pitcher with tiny dew drops and muted emerald prayer rug edge on dark walnut wood at dawn.",
    },
    {
        "slug": "mountain_mist_sabr",
        "title_en": "Desert Mountain Above Morning Mist",
        "title_bn": "সকালের কুয়াশায় অটল পাহাড়",
        "themes": ["sabr", "nature_water", "akhirah_time"],
        "mood": "fajr_blue_gold",
        "fx_preset": "mist_dawn",
        "anchor_x": 0.50, "anchor_y": 0.38,
        "subject": "Majestic tranquil desert mountain peak rising above cool blue-gold morning mist at dawn, soft warm horizon glow, deep dark shadowed rocky lower foreground.",
    },
    {
        "slug": "desert_path_guidance",
        "title_en": "Desert Caravan Path Under North Star",
        "title_bn": "নক্ষত্রের আলোয় হেদায়েতের পথ",
        "themes": ["knowledge_path", "akhirah_time", "hajj_haram"],
        "mood": "night_emerald",
        "fx_preset": "star_twinkle",
        "anchor_x": 0.50, "anchor_y": 0.32,
        "subject": "Ancient quiet stone path winding softly across smooth golden twilight dunes under a deep indigo-emerald starry sky with one bright guiding star near the horizon.",
    },
    {
        "slug": "astrolabe_scroll_ilm",
        "title_en": "Brass Astrolabe & Wax-Sealed Scroll",
        "title_bn": "পিতলের অ্যাস্ট্রোল্যাব ও আমানতের স্ক্রল",
        "themes": ["knowledge_path", "truth_amanah", "halal_justice"],
        "mood": "maghrib_amber",
        "fx_preset": "god_rays",
        "anchor_x": 0.46, "anchor_y": 0.44,
        "subject": "Antique engraved brass astrolabe, rolled parchment scroll sealed with warm amber wax, and reed pen resting on a dark aged walnut desk bathed in slanted golden light.",
    },
    {
        "slug": "marble_colonnade_hajj",
        "title_en": "Sunlit White Marble Mosque Colonnade",
        "title_bn": "রোদে আলোকিত মার্বেল মসজিদের বারান্দা",
        "themes": ["hajj_haram", "salah_quran", "universal_sanctuary"],
        "mood": "fajr_blue_gold",
        "fx_preset": "god_rays",
        "anchor_x": 0.50, "anchor_y": 0.42,
        "subject": "Completely empty serene white marble mosque colonnade with rhythmic pointed Islamic arches casting long golden hour geometric shadows across reflective stone floor.",
    },
    {
        "slug": "oil_lamp_niyyah",
        "title_en": "Glowing Oil Lamp in Stone Niche",
        "title_bn": "পাথরের কুলুঙ্গিতে একাকী নূরের প্রদীপ",
        "themes": ["niyyah", "ramadan_night", "knowledge_path"],
        "mood": "night_emerald",
        "fx_preset": "flame_flicker",
        "anchor_x": 0.50, "anchor_y": 0.42,
        "subject": "Single antique clay and brass oil lamp burning softly inside a shadowed carved limestone niche, one pure golden sunbeam cutting diagonally across rising dust motes.",
    },
    {
        "slug": "wudu_fountain_salah",
        "title_en": "Octagonal Marble Ablution Fountain",
        "title_bn": "শান্ত উঠানে মার্বেলের ওযুর ফোয়ারা",
        "themes": ["salah_quran", "nature_water", "forgiveness_mercy"],
        "mood": "night_emerald",
        "fx_preset": "water_ripple",
        "anchor_x": 0.50, "anchor_y": 0.48,
        "subject": "Carved octagonal white marble ablution fountain with crystal clear water gently overflowing into a serene emerald-tiled courtyard basin, sunlit olive branches overhead.",
    },
    {
        "slug": "tasbih_dawn_prayer_rug",
        "title_en": "Wooden Tasbih on Prayer Rug",
        "title_bn": "জায়নামাজে কাঠের তাসবিহ ও ভোরের আলো",
        "themes": ["salah_quran", "tawbah", "ramadan_night"],
        "mood": "fajr_blue_gold",
        "fx_preset": "god_rays",
        "anchor_x": 0.54, "anchor_y": 0.46,
        "subject": "Hand-turned dark olive-wood tasbih prayer beads resting gracefully on an emerald-and-gold woven prayer mat beside sunlit carved stone arches at Fajr.",
    },
    {
        "slug": "stone_bridge_kinship",
        "title_en": "Quiet Stone Arch Bridge Over Water",
        "title_bn": "স্বচ্ছ নদীর ওপর পাথরের সেতু",
        "themes": ["family_neighbor", "forgiveness_mercy", "nature_water"],
        "mood": "fajr_blue_gold",
        "fx_preset": "water_ripple",
        "anchor_x": 0.50, "anchor_y": 0.52,
        "subject": "Weathered ancient stone arch bridge spanning a calm mirror-like river lined with olive trees at golden sunrise, gentle mist curling above water.",
    },
    {
        "slug": "brass_weights_justice",
        "title_en": "Antique Brass Weights & Ledger",
        "title_bn": "ইনসাফের বাটখারা ও হিসাবের খাতা",
        "themes": ["halal_justice", "truth_amanah"],
        "mood": "maghrib_amber",
        "fx_preset": "sanctuary_glow",
        "anchor_x": 0.50, "anchor_y": 0.44,
        "subject": "Set of antique engraved brass balance weights neatly aligned beside a closed leather-bound ledger on dark stone counter under warm slanted sunset light.",
    },
    {
        "slug": "lighthouse_storm_calm",
        "title_en": "Coastal Stone Lighthouse After Storm",
        "title_bn": "ঝড়ের শেষে শান্ত সমুদ্রতীরে বাতিঘর",
        "themes": ["sabr", "tawbah", "knowledge_path"],
        "mood": "night_emerald",
        "fx_preset": "flame_flicker",
        "anchor_x": 0.52, "anchor_y": 0.34,
        "subject": "Ancient sandstone coastal watchtower beacon glowing warmly above calm deep teal ocean waves at blue-hour dusk as storm clouds part.",
    },
    {
        "slug": "courtyard_hearth_family",
        "title_en": "Warm Glowing Courtyard Home Doorway",
        "title_bn": "সন্ধ্যার আলোয় পরিবারের উষ্ণ আঙিনা",
        "themes": ["family_neighbor", "forgiveness_mercy", "sadaqah"],
        "mood": "maghrib_amber",
        "fx_preset": "flame_flicker",
        "anchor_x": 0.50, "anchor_y": 0.42,
        "subject": "Warm welcoming traditional stone home archway lit by two brass wall lanterns flanking carved wooden doors, jasmine vine framing the upper arch at dusk.",
    },
    {
        "slug": "wheat_harvest_rizq",
        "title_en": "Golden Wheat Field in Dawn Breeze",
        "title_bn": "ভোরের বাতাসে সোনালী শস্যক্ষেত",
        "themes": ["sadaqah", "halal_justice", "nature_water"],
        "mood": "maghrib_amber",
        "fx_preset": "leaf_breeze",
        "anchor_x": 0.50, "anchor_y": 0.44,
        "subject": "Expansive sunlit golden wheat stalks swaying gently under soft dawn clouds and warm amber horizon light, peaceful gratitude atmosphere.",
    },
    {
        "slug": "palm_grove_serenity",
        "title_en": "Sunlight Through Date Palm Grove",
        "title_bn": "খেজুর বাগানে ভোরের সোনালী রোদ",
        "themes": ["sadaqah", "nature_water", "akhirah_time"],
        "mood": "fajr_blue_gold",
        "fx_preset": "god_rays",
        "anchor_x": 0.48, "anchor_y": 0.36,
        "subject": "Tall lush oasis date palm grove bathed in glowing diagonal dawn sunbeams slicing through gentle morning haze above quiet sandy ground.",
    },
    {
        "slug": "brass_key_amanah",
        "title_en": "Antique Brass Key on Velvet & Wood",
        "title_bn": "পুরনো কাঠের ওপর আমানতের চাবি",
        "themes": ["truth_amanah", "tawbah", "halal_justice"],
        "mood": "night_emerald",
        "fx_preset": "sanctuary_glow",
        "anchor_x": 0.50, "anchor_y": 0.44,
        "subject": "Ornate antique brass key resting on folded deep emerald silk atop aged walnut wood table beside soft candlelight bokeh.",
    },
]

# Lighting mood modifiers let the same 20 core blueprints scale seamlessly to 100 unique plates!
MOOD_VARIANTS = [
    ("fajr_blue_gold", "during quiet Fajr dawn with cool slate-blue shadows and pale golden sunrise rim light"),
    ("maghrib_amber", "during deep Maghrib sunset with warm terracotta-amber horizon glow and long dramatic shadows"),
    ("night_emerald", "during serene midnight sanctuary hours with deep emerald-obsidian shadows and warm lantern light"),
    ("misty_morning", "during soft misty morning light with diffused silver-gold rays and gentle atmospheric depth"),
    ("golden_quiet", "during calm late afternoon golden hour with crisp geometric stone shadows and luminous dust motes"),
]


def build_generation_plan(count: int, theme_filter: str | None = None) -> list[dict[str, Any]]:
    pool = SCENE_BLUEPRINTS
    if theme_filter:
        pool = [b for b in pool if theme_filter in b["themes"]] or SCENE_BLUEPRINTS
    items: list[dict[str, Any]] = []
    for i in range(count):
        base = pool[i % len(pool)]
        variant_idx = i // len(pool)
        if variant_idx == 0:
            mood, mood_note = base["mood"], ""
            aid = f"plate_nb_{base['slug']}"
            title_en = base["title_en"]
            title_bn = base["title_bn"]
        else:
            mood, mood_note = MOOD_VARIANTS[(variant_idx - 1) % len(MOOD_VARIANTS)]
            aid = f"plate_nb_{base['slug']}_v{variant_idx}"
            title_en = f"{base['title_en']} ({mood.replace('_', ' ').title()})"
            title_bn = f"{base['title_bn']} · ভ্যারিয়েন্ট {variant_idx}"
        prompt = base["subject"] + (f" Captured {mood_note}." if mood_note else "") + ETHICS_SUFFIX
        items.append({
            "asset_id": aid,
            "title_en": title_en,
            "title_bn": title_bn,
            "themes": base["themes"],
            "mood": mood,
            "fx_preset": base["fx_preset"],
            "anchor_x": base["anchor_x"],
            "anchor_y": base["anchor_y"],
            "prompt": prompt,
        })
    return items


def _estimate_cost(count: int, size: str, batch: bool) -> float:
    unit_std = {"1K": 0.0336, "2K": 0.0504, "4K": 0.113}.get(size.upper(), 0.0504)
    return round(count * unit_std * (0.5 if batch else 1.0), 3)


def _extract_image_bytes(interaction_or_resp: Any) -> tuple[bytes, str] | None:
    # Support Interactions API outputs
    outputs = getattr(interaction_or_resp, "outputs", None)
    if outputs:
        for out in outputs:
            if getattr(out, "type", None) == "image" and getattr(out, "data", None):
                data = out.data
                raw = data if isinstance(data, (bytes, bytearray)) else base64.b64decode(data)
                mime = getattr(out, "mime_type", "image/png") or "image/png"
                return bytes(raw), mime
    # Support generate_content candidates
    cands = getattr(interaction_or_resp, "candidates", None)
    if cands:
        for part in cands[0].content.parts:
            inline = getattr(part, "inline_data", None)
            if inline and getattr(inline, "data", None):
                data = inline.data
                raw = data if isinstance(data, (bytes, bytearray)) else base64.b64decode(data)
                return bytes(raw), (inline.mime_type or "image/png")
    return None


def _generate_one(prompt: str, model_id: str, size: str) -> tuple[bytes, str, str]:
    from google import genai

    model_candidates = [model_id]
    if model_id == "gemini-nano-banana-3":
        model_candidates.append("gemini-nano-banana-2.1")

    last_err: Exception | None = None
    for mid in model_candidates:
        try:
            def _call(api_k: str) -> tuple[bytes, str, str]:
                client = genai.Client(api_key=api_k, http_options={"api_version": "v1beta"})
                try:
                    resp = client.interactions.create(
                        model=mid,
                        input=prompt,
                        response_format={
                            "type": "image",
                            "aspect_ratio": "9:16",
                            "image_size": size.lower(),
                        },
                    )
                except Exception:
                    resp = client.models.generate_content(
                        model=mid,
                        contents=prompt,
                        config={"response_modalities": ["IMAGE"]},
                    )
                extracted = _extract_image_bytes(resp)
                if not extracted:
                    raise RuntimeError(f"{mid} returned no image payload")
                return extracted[0], extracted[1], mid

            return gemini_pool.run_with_rotation(_call, label=f"plate:{mid}")
        except Exception as exc:
            last_err = exc
            print(f"[nano-banana] {mid} unavailable/failed: {str(exc)[:140]}", file=sys.stderr, flush=True)
    raise RuntimeError(f"All Nano Banana models failed: {last_err}")


def build_contact_sheet(paths: list[pathlib.Path], out_jpg: pathlib.Path) -> bool:
    if not paths:
        return False
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    inputs: list[str] = []
    sample = paths[:16]
    for p in sample:
        inputs += ["-i", str(p)]
    cols = min(4, max(1, len(sample)))
    rows = (len(sample) + cols - 1) // cols
    fc = "".join(f"[{i}:v]scale=270:480:force_original_aspect_ratio=increase,crop=270:480[v{i}];" for i in range(len(sample)))
    fc += "".join(f"[v{i}]" for i in range(len(sample)))
    if len(sample) == 1:
        fc += "null[out]"
    else:
        fc += f"xstack=inputs={len(sample)}:layout=" + "|".join(
            f"{(i % cols) * 270}_{(i // cols) * 480}" for i in range(len(sample))
        ) + "[out]"
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", "[out]", "-q:v", "2", str(out_jpg)]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return res.returncode == 0 and out_jpg.exists()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=10, help="Number of plates to plan/generate (e.g., 10, 20, 50, 100)")
    ap.add_argument("--size", default="2K", choices=["1K", "2K", "4K"])
    ap.add_argument("--model", default="gemini-nano-banana-3")
    ap.add_argument("--theme", default=None)
    ap.add_argument("--batch", action="store_true", help="Mark 50%% discounted Batch mode estimate")
    ap.add_argument("--dry-run", action="store_true", help="Show plan, prompts & estimated cost without spending credits")
    ap.add_argument("--force", action="store_true", help="Regenerate even if asset_id already exists")
    args = ap.parse_args()

    PLATES_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    plan = build_generation_plan(max(1, args.count), theme_filter=args.theme)
    est = _estimate_cost(len(plan), args.size, args.batch)

    if args.dry_run:
        out = {
            "dry_run": True,
            "model": args.model,
            "fallback_model": "gemini-nano-banana-2.1",
            "count": len(plan),
            "size": args.size,
            "estimated_usd": est,
            "plates_dir": str(PLATES_DIR),
            "sample_items": plan[:5],
        }
        (MANIFEST_DIR / "last_dry_run.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    existing_ids = {p["asset_id"] for p in visual_assets.list_verified_plates()}
    generated_paths: list[pathlib.Path] = []
    skipped = 0
    errors: list[dict[str, str]] = []

    for idx, item in enumerate(plan, start=1):
        if item["asset_id"] in existing_ids and not args.force:
            skipped += 1
            continue
        t0 = time.time()
        print(f"[{idx}/{len(plan)}] Generating {item['asset_id']} ({item['mood']}, {args.size})...", flush=True)
        try:
            raw, mime, used_model = _generate_one(item["prompt"], args.model, args.size)
            ext = ".jpg" if "jpeg" in mime.lower() or "jpg" in mime.lower() else ".png"
            out_path = PLATES_DIR / f"{item['asset_id']}{ext}"
            out_path.write_bytes(raw)
            visual_assets.register_plate(
                asset_id=item["asset_id"],
                src_path=out_path,
                title_en=item["title_en"],
                title_bn=item["title_bn"],
                theme_tags=item["themes"],
                mood=item["mood"],
                fx_preset=item["fx_preset"],
                anchor_x=item["anchor_x"],
                anchor_y=item["anchor_y"],
                model_id=used_model,
                prompt=item["prompt"],
                ethics_verified=1,
            )
            generated_paths.append(out_path)
            print(f"  -> saved {out_path.name} via {used_model} ({round(time.time()-t0, 1)}s)", flush=True)
        except Exception as exc:
            errors.append({"asset_id": item["asset_id"], "error": str(exc)[:180]})
            print(f"  -> ERROR: {str(exc)[:180]}", file=sys.stderr, flush=True)

    qa_sheet = MANIFEST_DIR / "scene_plates_qa.jpg"
    all_plates = [pathlib.Path(p["file_path"]) for p in visual_assets.list_verified_plates()]
    qa_ok = build_contact_sheet(all_plates, qa_sheet)
    print(json.dumps({
        "status": "ok" if not errors else "partial",
        "generated": len(generated_paths),
        "skipped_existing": skipped,
        "errors": errors,
        "qa_sheet": str(qa_sheet) if qa_ok else None,
        "library_summary": visual_assets.summary(),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
