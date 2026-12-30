use chrono::{Datelike, NaiveDate, Weekday};
use serde::{Deserialize, Serialize};

/// Deterministic Visual DNA mood rotation ring (never repeats yesterday's mood).
pub const VISUAL_DNA_MOODS: [&str; 3] = [
    "fajr_blue_gold",
    "maghrib_amber",
    "night_emerald",
];

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HijriDateApprox {
    pub year: i32,
    pub month: u8,
    pub day: u8,
    pub month_name: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DailyPlanItem {
    pub slot_index: usize,
    pub date: String,
    pub weekday: String,
    pub hijri_month: u8,
    pub hijri_month_name: String,
    pub topic_tags: Vec<String>,
    pub visual_dna_mood: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DailyPlan {
    pub date: String,
    pub hijri_approx: HijriDateApprox,
    pub weekday: String,
    pub previous_mood: Option<String>,
    pub items: Vec<DailyPlanItem>,
}

pub fn hijri_month_name(month: u8) -> &'static str {
    match month {
        1 => "Muharram",
        2 => "Safar",
        3 => "Rabi' al-Awwal",
        4 => "Rabi' al-Thani",
        5 => "Jumada al-Ula",
        6 => "Jumada al-Thani",
        7 => "Rajab",
        8 => "Sha'ban",
        9 => "Ramadan",
        10 => "Shawwal",
        11 => "Dhu al-Qi'dah",
        12 => "Dhu al-Hijjah",
        _ => "Unknown",
    }
}

/// Offline tabular Islamic (Kuwaiti) approximation converting Gregorian -> Hijri date.
pub fn gregorian_to_hijri_approx(date: NaiveDate) -> HijriDateApprox {
    let y = date.year() as f64;
    let m = date.month() as f64;
    let d = date.day() as f64;

    let jd = ((1461.0 * (y + 4800.0 + ((m - 14.0) / 12.0).floor())) / 4.0).floor()
        + ((367.0 * (m - 2.0 - 12.0 * ((m - 14.0) / 12.0).floor())) / 12.0).floor()
        - ((3.0 * ((y + 4900.0 + ((m - 14.0) / 12.0).floor()) / 100.0).floor()) / 4.0).floor()
        + d
        - 32075.0;

    let l = jd - 1948440.0 + 10632.0;
    let n = ((l - 1.0) / 10631.0).floor();
    let l = l - 10631.0 * n + 354.0;
    let j = (((10985.0 - l) / 5316.0).floor()) * (((50.0 * l) / 17719.0).floor())
        + ((l / 5670.0).floor()) * (((43.0 * l) / 15238.0).floor());
    let l = l - (((30.0 - j) / 15.0).floor()) * (((17719.0 * j) / 50.0).floor())
        - ((j / 16.0).floor()) * (((15238.0 * j) / 43.0).floor())
        + 29.0;
    let month = (((24.0 * l) / 709.0).floor() as u8).clamp(1, 12);
    let day = ((l - ((709.0 * month as f64) / 24.0).floor()) as u8).clamp(1, 30);
    let year = (30.0 * n + j - 30.0) as i32;

    HijriDateApprox {
        year,
        month,
        day,
        month_name: hijri_month_name(month).to_string(),
    }
}

/// Hijri-aware & Day-of-Week topic matcher:
/// - Friday -> `["jummah", "durood"]`
/// - Ramadan (month 9) -> `["ramadan", "fasting", "charity"]`
/// - Muharram (month 1) -> `["muharram", "ashura"]`
/// - Default -> `["akhlaq", "patience", "dhikr"]`
pub fn match_topics(weekday: Weekday, hijri_month: u8) -> Vec<&'static str> {
    if weekday == Weekday::Fri {
        let mut tags = vec!["jummah", "durood"];
        if hijri_month == 9 {
            tags.extend(["ramadan", "fasting", "charity"]);
        } else if hijri_month == 1 {
            tags.extend(["muharram", "ashura"]);
        }
        return tags;
    }
    match hijri_month {
        9 => vec!["ramadan", "fasting", "charity"],
        1 => vec!["muharram", "ashura"],
        _ => vec!["akhlaq", "patience", "dhikr"],
    }
}

/// Cycles deterministically through `fajr_blue_gold -> maghrib_amber -> night_emerald`,
/// strictly avoiding repeating yesterday's mood.
pub fn next_visual_dna_mood(previous_mood: Option<&str>) -> &'static str {
    let Some(prev) = previous_mood.map(str::trim) else {
        return VISUAL_DNA_MOODS[0];
    };
    if let Some(idx) = VISUAL_DNA_MOODS.iter().position(|m| *m == prev) {
        VISUAL_DNA_MOODS[(idx + 1) % VISUAL_DNA_MOODS.len()]
    } else {
        VISUAL_DNA_MOODS[0]
    }
}

/// Generates `count` consecutive non-repeating moods starting after `previous_mood`.
pub fn rotate_visual_dna_moods(previous_mood: Option<&str>, count: usize) -> Vec<&'static str> {
    let mut result = Vec::with_capacity(count);
    let mut last = previous_mood;
    for _ in 0..count {
        let next = next_visual_dna_mood(last);
        result.push(next);
        last = Some(next);
    }
    result
}

/// Builds a deterministic daily production plan for the given date and count.
pub fn build_daily_plan(
    date: NaiveDate,
    hijri_month_override: Option<u8>,
    previous_mood: Option<&str>,
    count: usize,
) -> DailyPlan {
    let mut hijri = gregorian_to_hijri_approx(date);
    if let Some(m) = hijri_month_override.filter(|m| (1..=12).contains(m)) {
        hijri.month = m;
        hijri.month_name = hijri_month_name(m).to_string();
    }

    let weekday = date.weekday();
    let topics: Vec<String> = match_topics(weekday, hijri.month)
        .into_iter()
        .map(str::to_string)
        .collect();
    let moods = rotate_visual_dna_moods(previous_mood, count.max(1));

    let items = moods
        .into_iter()
        .enumerate()
        .map(|(idx, mood)| DailyPlanItem {
            slot_index: idx + 1,
            date: date.format("%Y-%m-%d").to_string(),
            weekday: weekday.to_string(),
            hijri_month: hijri.month,
            hijri_month_name: hijri.month_name.to_string(),
            topic_tags: topics.clone(),
            visual_dna_mood: mood.to_string(),
        })
        .collect();

    DailyPlan {
        date: date.format("%Y-%m-%d").to_string(),
        hijri_approx: hijri,
        weekday: weekday.to_string(),
        previous_mood: previous_mood.map(str::to_string),
        items,
    }
}
