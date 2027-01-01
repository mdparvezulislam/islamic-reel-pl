"""20 Animated Natural Live-Scene SVG Atmospheric Overlays (`hms`).

These are full-frame 1080×1920 subtle, translucent natural SVG overlays layered
ABOVE every photorealistic scene plate so every video feels genuinely alive,
breathing, and natural — 100% deterministic (`window.__setTime(t)`), zero API
quota, and 100% Islamic Visual Ethics safe (zero faces, zero figures, zero text).
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sqlite3
from datetime import datetime, timezone
from typing import Any

LIVE_SCENE_SVGS: list[dict[str, Any]] = [
    {"id": "live_olive_branches", "title_bn": "দোদুল্যমান অলিভ ডালপালা", "title_en": "Swaying Olive Branches", "themes": ["sadaqah", "nature_water", "forgiveness_mercy"]},
    {"id": "live_distant_birds", "title_bn": "দিগন্তে উড়ন্ত দূরবর্তী পাখি", "title_en": "Distant Dawn Birds", "themes": ["akhirah_time", "tawbah", "knowledge_path"]},
    {"id": "live_dawn_clouds", "title_bn": "ভোরের ভাসমান মেঘমালা", "title_en": "Drifting Dawn Clouds", "themes": ["fajr", "universal_sanctuary", "tawbah"]},
    {"id": "live_rain_curtain", "title_bn": "রহমতের বৃষ্টির রেখা", "title_en": "Falling Mercy Rain Curtain", "themes": ["tawbah", "nature_water"]},
    {"id": "live_falling_leaves", "title_bn": "ধীরে ঝরা অলিভ পাতা", "title_en": "Falling Olive Leaves", "themes": ["akhirah_time", "sabr", "nature_water"]},
    {"id": "live_water_caustics", "title_bn": "পানির আলোর ঢেউ ও ঝিলিক", "title_en": "Water Caustic Shimmer", "themes": ["nature_water", "forgiveness_mercy", "salah_quran"]},
    {"id": "live_lantern_chain", "title_bn": "দুলতে থাকা লণ্ঠনের আলোকরশ্মি", "title_en": "Swinging Lantern Halo", "themes": ["ramadan_night", "family_neighbor", "niyyah"]},
    {"id": "live_star_constellation", "title_bn": "নক্ষত্রমণ্ডলের মৃদু ঝিকিমিকি", "title_en": "Night Star Constellation", "themes": ["ramadan_night", "knowledge_path", "niyyah"]},
    {"id": "live_desert_wind", "title_bn": "মরুভূমির হাওয়ায় বালুকণা", "title_en": "Desert Breeze Ribbons", "themes": ["sabr", "akhirah_time", "hajj_haram"]},
    {"id": "live_horizon_flare", "title_bn": "সূর্যোদয়ের দিগন্ত আলোকচ্ছটা", "title_en": "Dawn Horizon Arcs", "themes": ["tawbah", "sabr", "universal_sanctuary"]},
    {"id": "live_mist_layers", "title_bn": "ভোরের কুয়াশার স্তর", "title_en": "Floating Morning Mist", "themes": ["sabr", "tawbah", "nature_water"]},
    {"id": "live_mashrabiya_shadow", "title_bn": "মাশরাবিয়া জালির চলমান ছায়া", "title_en": "Mashrabiya Lattice Drift", "themes": ["salah_quran", "hajj_haram", "truth_amanah"]},
    {"id": "live_golden_ribbon", "title_bn": "সোনালী নূরের প্রবাহরেখা", "title_en": "Golden Noor Current", "themes": ["niyyah", "salah_quran", "sadaqah"]},
    {"id": "live_palm_fronds", "title_bn": "বাতাসে খেজুর পাতার ছায়া", "title_en": "Swaying Palm Frond Shadow", "themes": ["sadaqah", "nature_water", "ramadan_night"]},
    {"id": "live_dew_sparkles", "title_bn": "শিশিরবিন্দুর মৃদু দীপ্তি", "title_en": "Morning Dew Sparkles", "themes": ["sadaqah", "forgiveness_mercy", "tawbah"]},
    {"id": "live_arch_vignette", "title_bn": "পবিত্র খিলানের আলোর ফ্রেম", "title_en": "Sacred Arch Light Frame", "themes": ["salah_quran", "hajj_haram", "universal_sanctuary"]},
    {"id": "live_compass_rays", "title_bn": "হেদায়েতের দিকনির্দেশক রশ্মি", "title_en": "Guiding Compass Rays", "themes": ["knowledge_path", "truth_amanah", "halal_justice"]},
    {"id": "live_sea_swell", "title_bn": "শান্ত সমুদ্রের মৃদু ঢেউ", "title_en": "Calm Sea Horizon Swell", "themes": ["sabr", "forgiveness_mercy", "nature_water"]},
    {"id": "live_candle_aura", "title_bn": "প্রদীপের উষ্ণ আলোকবৃত্ত", "title_en": "Warm Candle Aura Rings", "themes": ["niyyah", "family_neighbor", "ramadan_night"]},
    {"id": "live_mandala_halo", "title_bn": "অষ্টকোণী জ্যামিতিক আলোকমণ্ডল", "title_en": "Rotating Sacred Mandala", "themes": ["universal_sanctuary", "salah_quran", "halal_justice"]},
    # 10 New Style-Bible Natural Atmospheric Layers (v2 — total 30!)
    {"id": "live_moon_crescent_halo", "title_bn": "রাতের বাঁকা চাঁদ ও নূরের বলয়", "title_en": "Crescent Moon Lunar Halo", "themes": ["ramadan_night", "niyyah", "tawbah"]},
    {"id": "live_fireflies_grove", "title_bn": "বাগানে ভাসমান সোনালী জোনাকি", "title_en": "Drifting Sanctuary Fireflies", "themes": ["sadaqah", "family_neighbor", "forgiveness_mercy"]},
    {"id": "live_mosque_dome_silhouette", "title_bn": "দিগন্তে গম্বুজ ও মিনারের আলোকরেখা", "title_en": "Dawn Dome Horizon Outline", "themes": ["salah_quran", "hajj_haram", "universal_sanctuary"]},
    {"id": "live_floating_ash_gold", "title_bn": "উর্ধ্বমুখী সোনালী আলোককণা", "title_en": "Rising Golden Light Embers", "themes": ["niyyah", "akhirah_time", "ramadan_night"]},
    {"id": "live_sunbeam_dust_veils", "title_bn": "আঁড়াআঁড়ি ভোরের সূর্যরশ্মি স্তর", "title_en": "Diagonal Volumetric Sunbeams", "themes": ["knowledge_path", "tawbah", "universal_sanctuary"]},
    {"id": "live_ripple_concentric", "title_bn": "অজুর ফোয়ারায় প্রশান্ত পানির বৃত্ত", "title_en": "Concentric Ablution Ripples", "themes": ["nature_water", "salah_quran", "tawbah"]},
    {"id": "live_desert_dunes_parallax", "title_bn": "মরুভূমির দ্বিস্তর বালির ঢেউ", "title_en": "Parallax Sandstone Dunes", "themes": ["sabr", "hajj_haram", "akhirah_time"]},
    {"id": "live_starlight_meteor", "title_bn": "তারকারাজির মাঝে আলোর ঝলক", "title_en": "Twilight Shooting Star", "themes": ["ramadan_night", "akhirah_time", "knowledge_path"]},
    {"id": "live_hanging_beads_sway", "title_bn": "মৃদু দোদুল্যমান তাসবিহ ও পিতলের ঝিলিক", "title_en": "Swaying Dhikr Bead Arcs", "themes": ["salah_quran", "family_neighbor", "truth_amanah"]},
    {"id": "live_wheat_breeze", "title_bn": "বাতাসে দোদুল্যমান সোনালী ফসলের শিষ", "title_en": "Golden Harvest Breeze", "themes": ["sadaqah", "halal_justice", "nature_water"]},
]

# Maps fx_preset / themes -> live scene SVG overlay id (rotates across all 30!)
FX_TO_LIVE_SVG: dict[str, list[str]] = {
    "god_rays": ["live_sunbeam_dust_veils", "live_mashrabiya_shadow", "live_horizon_flare", "live_golden_ribbon", "live_arch_vignette", "live_mosque_dome_silhouette"],
    "water_ripple": ["live_ripple_concentric", "live_water_caustics", "live_dew_sparkles", "live_sea_swell"],
    "rain_drops": ["live_rain_curtain", "live_ripple_concentric", "live_water_caustics", "live_mist_layers"],
    "flame_flicker": ["live_candle_aura", "live_floating_ash_gold", "live_lantern_chain", "live_hanging_beads_sway", "live_golden_ribbon"],
    "sand_drift": ["live_desert_dunes_parallax", "live_desert_wind", "live_falling_leaves", "live_horizon_flare"],
    "mist_dawn": ["live_mist_layers", "live_dawn_clouds", "live_distant_birds", "live_mosque_dome_silhouette", "live_sunbeam_dust_veils"],
    "star_twinkle": ["live_moon_crescent_halo", "live_star_constellation", "live_starlight_meteor", "live_lantern_chain", "live_compass_rays"],
    "leaf_breeze": ["live_olive_branches", "live_fireflies_grove", "live_wheat_breeze", "live_falling_leaves", "live_palm_fronds", "live_dew_sparkles"],
    "sanctuary_glow": ["live_mandala_halo", "live_mosque_dome_silhouette", "live_arch_vignette", "live_hanging_beads_sway", "live_golden_ribbon"],
}


def pick_live_svg(fx_preset: str, index: int = 0) -> str:
    pool = FX_TO_LIVE_SVG.get(fx_preset) or FX_TO_LIVE_SVG["god_rays"]
    return pool[index % len(pool)]


def _static_preview_svg(svg_id: str) -> str:
    """Exports a clean standalone 1080×1920 preview SVG for each of the 20 atmospheric layers."""
    defs = """<defs>
      <linearGradient id="lv-gold" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#FFEBB4" stop-opacity="0.45"/>
        <stop offset="100%" stop-color="#C89136" stop-opacity="0.06"/>
      </linearGradient>
      <linearGradient id="lv-mist" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#F6E9CE" stop-opacity="0.22"/>
        <stop offset="100%" stop-color="#F6E9CE" stop-opacity="0"/>
      </linearGradient>
    </defs>"""
    shapes = {
        "live_olive_branches": '<path d="M-20 180 Q140 240 260 190 Q180 280 80 340" stroke="url(#lv-gold)" stroke-width="4" fill="none"/><ellipse cx="140" cy="215" rx="28" ry="10" transform="rotate(-18 140 215)" fill="rgba(168,216,184,0.28)"/><ellipse cx="215" cy="196" rx="24" ry="9" transform="rotate(-24 215 196)" fill="rgba(168,216,184,0.22)"/>',
        "live_distant_birds": '<path d="M220 340 Q245 322 268 338 Q290 322 315 340" stroke="rgba(255,244,216,0.45)" stroke-width="3" fill="none"/><path d="M310 290 Q328 278 345 290 Q362 278 380 290" stroke="rgba(255,244,216,0.34)" stroke-width="2.4" fill="none"/>',
        "live_dawn_clouds": '<ellipse cx="280" cy="310" rx="260" ry="62" fill="url(#lv-mist)"/><ellipse cx="780" cy="390" rx="310" ry="70" fill="url(#lv-mist)"/>',
        "live_rain_curtain": '<g stroke="rgba(220,236,248,0.28)" stroke-width="1.8" stroke-linecap="round"><line x1="160" y1="80" x2="145" y2="170"/><line x1="420" y1="220" x2="405" y2="320"/><line x1="760" y1="120" x2="745" y2="230"/><line x1="920" y1="300" x2="905" y2="410"/></g>',
        "live_falling_leaves": '<ellipse cx="280" cy="420" rx="18" ry="7" transform="rotate(28 280 420)" fill="rgba(232,196,120,0.42)"/><ellipse cx="760" cy="680" rx="14" ry="5" transform="rotate(-35 760 680)" fill="rgba(168,216,184,0.38)"/>',
        "live_water_caustics": '<g fill="none" stroke="rgba(255,238,194,0.24)" stroke-width="2"><path d="M120 1120 Q340 1090 540 1120 T960 1120"/><path d="M80 1200 Q340 1168 580 1200 T1000 1200"/></g>',
        "live_lantern_chain": '<line x1="540" y1="0" x2="540" y2="240" stroke="url(#lv-gold)" stroke-width="2"/><circle cx="540" cy="340" r="180" fill="url(#lv-gold)" opacity="0.35"/>',
        "live_star_constellation": '<g fill="rgba(255,244,210,0.55)"><circle cx="190" cy="210" r="3"/><circle cx="340" cy="140" r="2.2"/><circle cx="540" cy="180" r="3.4"/><circle cx="760" cy="150" r="2.6"/><circle cx="890" cy="250" r="3"/></g><path d="M190 210 L340 140 L540 180 L760 150 L890 250" stroke="rgba(255,238,192,0.12)" stroke-width="1.2" fill="none"/>',
        "live_desert_wind": '<g fill="none" stroke="rgba(252,216,144,0.22)" stroke-width="2.5"><path d="M-40 940 Q280 860 600 940 T1120 920"/><path d="M-40 1040 Q320 970 680 1040 T1120 1010"/></g>',
        "live_horizon_flare": '<path d="M60 880 A480 480 0 0 1 1020 880" stroke="url(#lv-gold)" stroke-width="3" fill="none"/><path d="M180 880 A360 360 0 0 1 900 880" stroke="rgba(255,236,184,0.22)" stroke-width="2" fill="none"/>',
        "live_mist_layers": '<ellipse cx="540" cy="1080" rx="520" ry="120" fill="url(#lv-mist)"/><ellipse cx="420" cy="1210" rx="460" ry="100" fill="url(#lv-mist)"/>',
        "live_mashrabiya_shadow": '<g stroke="rgba(255,226,158,0.16)" stroke-width="1.6" fill="none"><rect x="40" y="40" width="1000" height="1840" rx="60"/><path d="M220 340 L540 80 L860 340"/></g>',
        "live_golden_ribbon": '<path d="M-20 1200 C240 900 480 1020 760 660 C920 460 1020 420 1120 340" stroke="url(#lv-gold)" stroke-width="6" fill="none"/>',
        "live_palm_fronds": '<path d="M1100 120 Q880 180 740 310 M1100 120 Q920 260 830 420" stroke="rgba(168,216,184,0.26)" stroke-width="5" fill="none"/>',
        "live_dew_sparkles": '<g fill="rgba(255,248,220,0.48)"><circle cx="260" cy="640" r="4"/><circle cx="720" cy="520" r="5"/><circle cx="520" cy="790" r="3.2"/></g>',
        "live_arch_vignette": '<path d="M70 1920 V420 Q540 40 1010 420 V1920" stroke="rgba(240,204,126,0.22)" stroke-width="3" fill="none"/>',
        "live_compass_rays": '<g transform="translate(540 420)" stroke="rgba(255,234,178,0.22)" stroke-width="1.8"><line y1="-260" y2="260"/><line x1="-260" x2="260"/><line x1="-180" y1="-180" x2="180" y2="180"/><line x1="-180" y1="180" x2="180" y2="-180"/></g>',
        "live_sea_swell": '<g fill="none" stroke="rgba(160,224,208,0.20)" stroke-width="2.4"><path d="M0 1140 Q270 1100 540 1140 T1080 1140"/><path d="M0 1220 Q270 1180 540 1220 T1080 1220"/></g>',
        "live_candle_aura": '<g transform="translate(540 720)" fill="none" stroke="rgba(255,212,126,0.22)" stroke-width="2"><circle r="110"/><circle r="190"/><circle r="280"/></g>',
        "live_mandala_halo": '<g transform="translate(540 440)" fill="none" stroke="rgba(244,206,126,0.18)" stroke-width="1.6"><rect x="-180" y="-180" width="360" height="360"/><rect x="-180" y="-180" width="360" height="360" transform="rotate(45)"/><circle r="240"/></g>',
        "live_moon_crescent_halo": '<g transform="translate(540 320)"><circle r="130" fill="none" stroke="rgba(255,238,188,0.16)" stroke-width="1.5"/><path d="M22 -58 A62 62 0 1 0 22 58 A48 48 0 1 1 22 -58 Z" fill="rgba(255,238,186,0.42)"/></g>',
        "live_fireflies_grove": '<g fill="rgba(255,234,158,0.52)"><circle cx="220" cy="760" r="5"/><circle cx="780" cy="640" r="4"/><circle cx="480" cy="880" r="3.6"/><circle cx="840" cy="960" r="4.8"/></g>',
        "live_mosque_dome_silhouette": '<g fill="none" stroke="rgba(246,214,136,0.24)" stroke-width="2.2"><path d="M120 1240 H960"/><path d="M360 1240 Q540 940 720 1240"/><line x1="250" y1="1240" x2="250" y2="960"/><line x1="830" y1="1240" x2="830" y2="960"/></g>',
        "live_floating_ash_gold": '<g fill="rgba(255,214,120,0.46)"><circle cx="320" cy="980" r="3.2"/><circle cx="560" cy="840" r="4.2"/><circle cx="720" cy="700" r="2.8"/><circle cx="430" cy="610" r="3.5"/></g>',
        "live_sunbeam_dust_veils": '<g fill="url(#lv-gold)" opacity="0.26"><polygon points="80,0 260,0 640,1480 420,1480"/><polygon points="520,0 710,0 1040,1480 860,1480"/></g>',
        "live_ripple_concentric": '<g transform="translate(540 1120)" fill="none" stroke="rgba(182,232,216,0.26)" stroke-width="2"><ellipse rx="140" ry="34"/><ellipse rx="250" ry="60"/><ellipse rx="360" ry="86"/></g>',
        "live_desert_dunes_parallax": '<g fill="none" stroke="rgba(246,204,132,0.22)" stroke-width="2.4"><path d="M0 1120 Q280 1020 580 1120 T1080 1090"/><path d="M0 1220 Q360 1140 720 1220 T1080 1190"/></g>',
        "live_starlight_meteor": '<line x1="220" y1="180" x2="540" y2="380" stroke="url(#lv-gold)" stroke-width="2.6" stroke-linecap="round"/><circle cx="540" cy="380" r="4" fill="rgba(255,248,218,0.85)"/>',
        "live_hanging_beads_sway": '<g fill="none" stroke="rgba(246,214,136,0.24)" stroke-width="1.8"><path d="M360 0 Q540 240 720 0"/><path d="M220 0 Q540 310 860 0" stroke-dasharray="5 9"/></g>',
        "live_wheat_breeze": '<g stroke="rgba(238,200,118,0.28)" stroke-width="2.4" fill="none" stroke-linecap="round"><path d="M90 1920 Q120 1680 180 1520"/><path d="M160 1920 Q180 1720 240 1580"/><path d="M990 1920 Q950 1680 890 1520"/></g>',
    }
    body = shapes.get(svg_id, shapes["live_mandala_halo"])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1920" width="1080" height="1920">{defs}{body}</svg>\n'


def export_and_register(
    repo_dir: pathlib.Path | None = None,
    vault_dir: pathlib.Path | None = None,
    db_path: pathlib.Path | None = None,
) -> int:
    root = pathlib.Path(__file__).resolve().parents[2]
    data_dir = pathlib.Path.home() / "Library/Application Support/com.projuktilabs.islamic-reel-pl"
    rdir = repo_dir or (root / "assets-core/live_svgs")
    vdir = vault_dir or (data_dir / "library/live_svgs")
    db = db_path or (data_dir / "vault/hadith_studio.db")
    rdir.mkdir(parents=True, exist_ok=True)
    vdir.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(str(db))
    for item in LIVE_SCENE_SVGS:
        svg_txt = _static_preview_svg(item["id"])
        fn = f"{item['id']}.svg"
        rp = rdir / fn
        vp = vdir / fn
        rp.write_text(svg_txt, encoding="utf-8")
        vp.write_text(svg_txt, encoding="utf-8")
        sha = hashlib.sha256(svg_txt.encode("utf-8")).hexdigest()
        conn.execute(
            """
            INSERT INTO visual_assets (
                asset_id, asset_type, title_en, title_bn, file_name, file_path, sha256,
                theme_tags_json, mood, fx_preset, anchor_x, anchor_y, model_id, prompt,
                ethics_verified, created_at
            ) VALUES (?, 'ornament', ?, ?, ?, ?, ?, ?, 'universal', 'live_svg', 0.5, 0.5, 'svg-natural-v1', '', 1, ?)
            ON CONFLICT(asset_id) DO UPDATE SET
                file_path=excluded.file_path, sha256=excluded.sha256,
                theme_tags_json=excluded.theme_tags_json, title_bn=excluded.title_bn, title_en=excluded.title_en
            """,
            (item["id"], item["title_en"], item["title_bn"], fn, str(vp), sha, json.dumps(item["themes"], ensure_ascii=False), now),
        )
    conn.commit()
    conn.close()
    manifest = {"schema_version": "1.0.0", "count": len(LIVE_SCENE_SVGS), "layers": LIVE_SCENE_SVGS}
    (rdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (vdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(LIVE_SCENE_SVGS)


def js_live_scene_overlay_source() -> str:
    """Returns JS rendering all 20 animated natural live-scene SVGs deterministically from time `t`."""
    return """
function renderLiveSceneSvg(kind, t, ax, ay) {
  const gx = (ax || 0.5) * 1080;
  const gy = (ay || 0.42) * 1920;
  const s1 = Math.sin(t * 0.45);
  const c1 = Math.cos(t * 0.38);
  const driftX = (speed, span) => ((t * speed) % span);
  switch (kind) {
    case 'live_olive_branches':
      return `<g transform="rotate(${(s1 * 3.5).toFixed(2)} -20 180)">
        <path d="M-20 180 Q150 235 280 185 M40 205 Q110 295 190 325" stroke="rgba(214,226,186,0.26)" stroke-width="3.6" fill="none" stroke-linecap="round"/>
        <ellipse cx="145" cy="212" rx="26" ry="9" transform="rotate(-18 145 212)" fill="rgba(164,218,184,0.22)"/>
        <ellipse cx="222" cy="192" rx="22" ry="8" transform="rotate(-24 222 192)" fill="rgba(164,218,184,0.18)"/>
        <ellipse cx="132" cy="272" rx="20" ry="7" transform="rotate(28 132 272)" fill="rgba(220,206,154,0.18)"/>
      </g><g transform="translate(1080 0) scale(-1 1) rotate(${(-c1 * 3.0).toFixed(2)} -20 150)">
        <path d="M-20 150 Q120 205 240 160" stroke="rgba(214,226,186,0.20)" stroke-width="3" fill="none"/>
        <ellipse cx="130" cy="182" rx="22" ry="8" transform="rotate(-16 130 182)" fill="rgba(164,218,184,0.18)"/>
      </g>`;
    case 'live_distant_birds': {
      const bx = -120 + driftX(26, 1320);
      const wing = Math.sin(t * 5.2) * 8;
      return `<g fill="none" stroke="rgba(255,244,216,0.34)" stroke-width="2.4" stroke-linecap="round">
        <path d="M${bx.toFixed(1)} 360 Q${(bx+20).toFixed(1)} ${(346+wing).toFixed(1)} ${(bx+38).toFixed(1)} 360 Q${(bx+56).toFixed(1)} ${(346+wing).toFixed(1)} ${(bx+76).toFixed(1)} 360"/>
        <path d="M${(bx+95).toFixed(1)} 305 Q${(bx+110).toFixed(1)} ${(294-wing*0.7).toFixed(1)} ${(bx+124).toFixed(1)} 305 Q${(bx+138).toFixed(1)} ${(294-wing*0.7).toFixed(1)} ${(bx+152).toFixed(1)} 305"/>
        <path d="M${(bx-85).toFixed(1)} 420 Q${(bx-70).toFixed(1)} ${(410+wing*0.6).toFixed(1)} ${(bx-55).toFixed(1)} 420 Q${(bx-40).toFixed(1)} ${(410+wing*0.6).toFixed(1)} ${(bx-25).toFixed(1)} 420" opacity="0.7"/>
      </g>`;
    }
    case 'live_dawn_clouds': {
      const cx1 = -260 + driftX(14, 1600);
      const cx2 = 900 - driftX(9, 1400);
      return `<ellipse cx="${cx1.toFixed(1)}" cy="290" rx="280" ry="68" fill="rgba(255,238,202,0.08)"/>
              <ellipse cx="${cx2.toFixed(1)}" cy="420" rx="330" ry="74" fill="rgba(255,232,190,0.06)"/>`;
    }
    case 'live_rain_curtain': {
      let s = '';
      for (let i = 0; i < 18; i++) {
        const x = (i * 68 + 20) % 1080;
        const y = ((t * (380 + (i % 5) * 70) + i * 190) % 2100) - 100;
        s += `<line x1="${x}" y1="${y.toFixed(1)}" x2="${x - 8}" y2="${(y + 62).toFixed(1)}" stroke="rgba(220,238,250,0.16)" stroke-width="1.5"/>`;
      }
      return s;
    }
    case 'live_falling_leaves': {
      let s = '';
      for (let i = 0; i < 8; i++) {
        const y = ((t * (42 + i * 9) + i * 240) % 2040) - 60;
        const x = (120 + i * 122 + Math.sin(t * 0.9 + i) * 60) % 1080;
        const rot = t * 28 + i * 44;
        s += `<ellipse cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" rx="13" ry="5" transform="rotate(${rot.toFixed(1)} ${x.toFixed(1)} ${y.toFixed(1)})" fill="${i % 2 ? 'rgba(244,206,126,0.28)' : 'rgba(156,214,178,0.24)'}"/>`;
      }
      return s;
    }
    case 'live_water_caustics': {
      let s = '';
      for (let k = 0; k < 5; k++) {
        const y = 1040 + k * 66 + Math.sin(t * 1.1 + k) * 8;
        const dx = Math.sin(t * 0.7 + k * 1.4) * 40;
        s += `<path d="M${(40+dx).toFixed(1)} ${y.toFixed(1)} Q320 ${(y-16).toFixed(1)} 540 ${y.toFixed(1)} T${(1040+dx).toFixed(1)} ${y.toFixed(1)}" fill="none" stroke="rgba(255,238,194,0.13)" stroke-width="2"/>`;
      }
      return s;
    }
    case 'live_lantern_chain': {
      const ang = Math.sin(t * 0.95) * 4.2;
      return `<g transform="rotate(${ang.toFixed(2)} ${gx.toFixed(1)} 0)">
        <line x1="${gx.toFixed(1)}" y1="0" x2="${gx.toFixed(1)}" y2="${(gy*0.42).toFixed(1)}" stroke="rgba(242,204,126,0.20)" stroke-width="1.6" stroke-dasharray="4 6"/>
        <circle cx="${gx.toFixed(1)}" cy="${(gy*0.58).toFixed(1)}" r="${(155 + s1 * 18).toFixed(1)}" fill="none" stroke="rgba(255,216,126,0.14)" stroke-width="1.5"/>
      </g>`;
    }
    case 'live_star_constellation': {
      const pts = [[180,220],[320,145],[510,195],[720,140],[880,255],[640,310]];
      const lines = pts.slice(0, -1).map((p, i) => `<line x1="${p[0]}" y1="${p[1]}" x2="${pts[i+1][0]}" y2="${pts[i+1][1]}" stroke="rgba(255,238,192,0.08)" stroke-width="1.2"/>`).join('');
      const stars = pts.map((p, i) => `<circle cx="${p[0]}" cy="${p[1]}" r="${(2.0 + Math.abs(Math.sin(t * 1.3 + i)) * 2.4).toFixed(2)}" fill="rgba(255,244,210,${(0.30 + Math.abs(Math.sin(t * 1.3 + i)) * 0.45).toFixed(2)})"/>`).join('');
      return lines + stars;
    }
    case 'live_desert_wind': {
      const off = driftX(38, 1200);
      return `<g fill="none" stroke="rgba(252,216,144,0.14)" stroke-width="2.2">
        <path d="M${(-200+off).toFixed(1)} 920 Q${(200+off).toFixed(1)} 860 ${(600+off).toFixed(1)} 920"/>
        <path d="M${(-400+off*1.2).toFixed(1)} 1040 Q${(80+off*1.2).toFixed(1)} 990 ${(480+off*1.2).toFixed(1)} 1040"/>
      </g>`;
    }
    case 'live_horizon_flare':
      return `<g fill="none" stroke="rgba(255,232,174,${(0.11 + 0.05 * s1).toFixed(3)})" stroke-width="2">
        <path d="M80 920 A460 460 0 0 1 1000 920"/>
        <path d="M220 920 A320 320 0 0 1 860 920" opacity="0.65"/>
      </g>`;
    case 'live_mist_layers':
      return `<ellipse cx="${(540 + s1 * 140).toFixed(1)}" cy="1080" rx="520" ry="110" fill="rgba(246,236,214,0.06)"/>
              <ellipse cx="${(480 - c1 * 120).toFixed(1)}" cy="1220" rx="460" ry="96" fill="rgba(246,236,214,0.05)"/>`;
    case 'live_mashrabiya_shadow':
      return `<g transform="translate(${(s1*18).toFixed(1)} ${(c1*12).toFixed(1)})" stroke="rgba(255,228,162,0.10)" stroke-width="1.6" fill="none">
        <path d="M160 1920 V380 Q540 60 920 380 V1920"/>
        <path d="M220 1920 V420 Q540 130 860 420 V1920" stroke-dasharray="10 14"/>
      </g>`;
    case 'live_golden_ribbon':
      return `<path d="M-20 1180 C240 ${(910+s1*36).toFixed(1)} 500 ${(1010-c1*28).toFixed(1)} 780 ${(650+s1*22).toFixed(1)} C920 480 1020 420 1120 340" stroke="rgba(255,222,142,0.16)" stroke-width="4" fill="none" stroke-linecap="round"/>`;
    case 'live_palm_fronds':
      return `<g transform="rotate(${(s1*3.8).toFixed(2)} 1100 120)" stroke="rgba(164,218,184,0.18)" stroke-width="4.2" fill="none" stroke-linecap="round">
        <path d="M1100 120 Q880 190 730 330"/><path d="M1100 120 Q920 270 830 430"/>
      </g>`;
    case 'live_dew_sparkles': {
      let s = '';
      for (let i = 0; i < 10; i++) {
        const x = 140 + (i * 93) % 820;
        const y = 340 + (i * 117) % 620;
        const r = 1.6 + Math.abs(Math.sin(t * 1.9 + i * 1.1)) * 4.2;
        s += `<circle cx="${x}" cy="${y}" r="${r.toFixed(1)}" fill="rgba(255,248,220,${(0.14 + Math.abs(Math.sin(t*1.9+i))*0.28).toFixed(2)})"/>`;
      }
      return s;
    }
    case 'live_arch_vignette':
      return `<path d="M64 1920 V420 Q540 36 1016 420 V1920" stroke="rgba(238,200,118,${(0.14 + 0.04 * s1).toFixed(3)})" stroke-width="2.4" fill="none"/>`;
    case 'live_compass_rays':
      return `<g transform="translate(${gx.toFixed(1)} ${gy.toFixed(1)}) rotate(${(t * 5).toFixed(1)})" stroke="rgba(255,234,178,0.12)" stroke-width="1.5">
        <line y1="-260" y2="260"/><line x1="-260" x2="260"/><line x1="-180" y1="-180" x2="180" y2="180"/><line x1="-180" y1="180" x2="180" y2="-180"/>
      </g>`;
    case 'live_sea_swell':
      return `<g fill="none" stroke="rgba(160,224,208,0.14)" stroke-width="2.2">
        <path d="M0 ${(1120+s1*10).toFixed(1)} Q270 ${(1085-s1*10).toFixed(1)} 540 ${(1120+s1*10).toFixed(1)} T1080 ${(1120+s1*10).toFixed(1)}"/>
        <path d="M0 ${(1210-c1*10).toFixed(1)} Q270 ${(1175+c1*10).toFixed(1)} 540 ${(1210-c1*10).toFixed(1)} T1080 ${(1210-c1*10).toFixed(1)}"/>
      </g>`;
    case 'live_candle_aura':
      return `<g transform="translate(${gx.toFixed(1)} ${gy.toFixed(1)})" fill="none" stroke="rgba(255,212,126,0.15)" stroke-width="1.6">
        <circle r="${(100 + Math.sin(t*3.1)*12).toFixed(1)}"/><circle r="${(185 + Math.cos(t*2.4)*18).toFixed(1)}" opacity="0.65"/><circle r="${(270 + s1*20).toFixed(1)}" opacity="0.35"/>
      </g>`;
    case 'live_moon_crescent_halo': {
      const pulse = 1 + 0.08 * s1;
      return `<g transform="translate(540 310)">
        <circle r="${(124 * pulse).toFixed(1)}" fill="none" stroke="rgba(255,238,188,0.14)" stroke-width="1.5"/>
        <circle r="${(178 * (2 - pulse)).toFixed(1)}" fill="none" stroke="rgba(255,238,188,0.08)" stroke-width="1.2" stroke-dasharray="6 10"/>
        <path d="M22 -58 A62 62 0 1 0 22 58 A48 48 0 1 1 22 -58 Z" fill="rgba(255,240,192,0.34)"/>
      </g>`;
    }
    case 'live_fireflies_grove': {
      let s = '';
      for (let i = 0; i < 12; i++) {
        const fx = 120 + ((i * 89) % 840) + Math.sin(t * (0.45 + (i % 4) * 0.12) + i) * 62;
        const fy = 460 + ((i * 113) % 760) + Math.cos(t * (0.38 + (i % 3) * 0.14) + i * 1.3) * 44;
        const op = 0.16 + 0.36 * Math.abs(Math.sin(t * 1.15 + i * 0.9));
        s += `<circle cx="${fx.toFixed(1)}" cy="${fy.toFixed(1)}" r="${(2.6 + (i % 3) * 1.1).toFixed(1)}" fill="rgba(255,234,158,${op.toFixed(2)})"/>`;
      }
      return s;
    }
    case 'live_mosque_dome_silhouette': {
      const sheen = 0.14 + 0.05 * s1;
      return `<g fill="none" stroke="rgba(246,214,136,${sheen.toFixed(3)})" stroke-width="2">
        <path d="M80 1240 H1000"/>
        <path d="M350 1240 Q540 ${(940 + s1 * 4).toFixed(1)} 730 1240"/>
        <line x1="230" y1="1240" x2="230" y2="950"/><line x1="850" y1="1240" x2="850" y2="950"/>
        <circle cx="540" cy="924" r="7" fill="rgba(255,238,184,${(sheen + 0.08).toFixed(3)})"/>
      </g>`;
    }
    case 'live_floating_ash_gold': {
      let s = '';
      for (let i = 0; i < 14; i++) {
        const y = 1480 - ((t * (28 + (i % 5) * 8) + i * 120) % 1280);
        const x = 140 + ((i * 77) % 800) + Math.sin(t * 0.8 + i) * 34;
        const op = Math.max(0.05, Math.min(0.42, (y - 200) / 1000 * 0.4));
        s += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(1.8 + (i % 3) * 0.9).toFixed(1)}" fill="rgba(255,214,120,${op.toFixed(2)})"/>`;
      }
      return s;
    }
    case 'live_sunbeam_dust_veils': {
      const sway = s1 * 28;
      return `<g fill="rgba(255,234,178,0.065)">
        <polygon points="${(80 + sway).toFixed(1)},0 ${(270 + sway).toFixed(1)},0 ${(660 + sway * 1.4).toFixed(1)},1520 ${(420 + sway * 1.4).toFixed(1)},1520"/>
        <polygon points="${(500 - sway * 0.8).toFixed(1)},0 ${(700 - sway * 0.8).toFixed(1)},0 ${(1020 - sway).toFixed(1)},1520 ${(820 - sway).toFixed(1)},1520"/>
      </g>`;
    }
    case 'live_ripple_concentric': {
      let s = '';
      for (let i = 0; i < 4; i++) {
        const ph = (t * 0.28 + i * 0.25) % 1;
        const rx = 50 + ph * 340;
        const ry = rx * 0.24;
        const op = (1 - ph) * 0.26;
        s += `<ellipse cx="${gx.toFixed(1)}" cy="${(Math.max(980, gy)).toFixed(1)}" rx="${rx.toFixed(1)}" ry="${ry.toFixed(1)}" fill="none" stroke="rgba(182,232,216,${op.toFixed(3)})" stroke-width="2"/>`;
      }
      return s;
    }
    case 'live_desert_dunes_parallax':
      return `<g fill="none" stroke="rgba(246,204,132,0.16)" stroke-width="2.2">
        <path d="M-40 ${(1110 + s1 * 8).toFixed(1)} Q${(260 + s1 * 24).toFixed(1)} 1015 ${(580 + s1 * 18).toFixed(1)} 1110 T1120 1085"/>
        <path d="M-40 ${(1210 - c1 * 6).toFixed(1)} Q${(360 - c1 * 22).toFixed(1)} 1135 ${(720 - c1 * 16).toFixed(1)} 1210 T1120 1190"/>
      </g>`;
    case 'live_starlight_meteor': {
      const ph = (t * 0.14) % 1;
      if (ph > 0.35) return '';
      const p = ph / 0.35;
      const x2 = 160 + p * 680;
      const y2 = 120 + p * 310;
      const x1 = x2 - 140;
      const y1 = y2 - 64;
      const op = Math.sin(p * Math.PI) * 0.55;
      return `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="rgba(255,244,202,${op.toFixed(2)})" stroke-width="2.4" stroke-linecap="round"/>
              <circle cx="${x2.toFixed(1)}" cy="${y2.toFixed(1)}" r="3.4" fill="rgba(255,250,226,${op.toFixed(2)})"/>`;
    }
    case 'live_hanging_beads_sway': {
      const sw = s1 * 12;
      return `<g fill="none" stroke="rgba(246,214,136,0.18)" stroke-width="1.6">
        <path d="M320 0 Q${(540 + sw).toFixed(1)} 230 760 0"/>
        <path d="M180 0 Q${(540 + sw * 1.4).toFixed(1)} 300 900 0" stroke-dasharray="5 9"/>
      </g>`;
    }
    case 'live_wheat_breeze': {
      const sw = s1 * 18;
      return `<g stroke="rgba(238,200,118,0.20)" stroke-width="2.4" fill="none" stroke-linecap="round">
        <path d="M70 1920 Q${(110 + sw).toFixed(1)} 1690 ${(175 + sw * 1.5).toFixed(1)} 1520"/>
        <path d="M140 1920 Q${(170 + sw * 0.8).toFixed(1)} 1730 ${(235 + sw * 1.2).toFixed(1)} 1580"/>
        <path d="M1010 1920 Q${(965 - sw).toFixed(1)} 1690 ${(895 - sw * 1.5).toFixed(1)} 1520"/>
      </g>`;
    }
    default:
      return `<g transform="translate(540 440) rotate(${(t * 4.5).toFixed(2)})" fill="none" stroke="rgba(244,206,126,0.12)" stroke-width="1.5">
        <rect x="-175" y="-175" width="350" height="350"/><rect x="-175" y="-175" width="350" height="350" transform="rotate(45)"/><circle r="235" stroke-dasharray="6 12"/>
      </g>`;
  }
}
"""


if __name__ == "__main__":
    n = export_and_register()
    print(f"Exported & registered {n} animated natural live-scene SVGs.")
