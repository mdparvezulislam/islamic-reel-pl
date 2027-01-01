import React, { useEffect, useRef, useState } from "react";
import { CheckCircle2, Loader2, Mic, Play, Plus, Save, Trash2, Upload, Wand2 } from "lucide-react";
import type { LexiconEntry } from "@islamic-reel-pl/audio-dictionary";
import { apiUrl } from "../lib/apiBase";
import { INITIAL_VOICE_PRESETS } from "../data/demoData";
import { useStudioStore } from "../stores/studioStore";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";

interface LocalVoiceItem {
  id: string;
  file: string;
  source: "custom" | "builtin";
  label: string;
  tag: string;
  desc: string;
  preview_url: string | null;
}

interface LocalVoicesResponse {
  ok: boolean;
  ready: boolean;
  engine_preference: "auto" | "indicf5" | "gemini";
  local_voice_id: string;
  voices: LocalVoiceItem[];
}

export function VoiceStudioPage() {
  const {
    voiceProfile,
    lexicon,
    vaultExports,
    hadiths,
    isBusyAction,
    selectVoicePreset,
    updateVoiceProfile,
    saveVoiceProfileLive,
    addLexiconEntry,
    updateLexiconEntryLocal,
    commitLexiconEntry,
    deleteLexiconEntry,
    runOneClickReel,
    setNotice,
  } = useStudioStore();

  const [localVoices, setLocalVoices] = useState<LocalVoicesResponse | null>(null);
  const [previewingVoice, setPreviewingVoice] = useState<string | null>(null);
  const [previewAudioUrl, setPreviewAudioUrl] = useState<string | null>(null);
  const [previewLabel, setPreviewLabel] = useState<string>("");
  const [uploadingRef, setUploadingRef] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadLocalVoices = async () => {
    try {
      const res = await fetch(apiUrl("/api/voices/local"), { cache: "no-store" });
      if (res.ok) setLocalVoices(await res.json());
    } catch {
      // ignore offline
    }
  };

  useEffect(() => {
    void loadLocalVoices();
  }, []);

  const selectLocalEngineOrVoice = async (
    engine: "auto" | "indicf5" | "gemini",
    voiceId?: string
  ) => {
    const res = await fetch(apiUrl("/api/voices/select"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ engine, voiceId: voiceId ?? localVoices?.local_voice_id ?? "" }),
    });
    if (res.ok) {
      const j = await res.json();
      setLocalVoices((prev) =>
        prev
          ? { ...prev, engine_preference: j.engine_preference, local_voice_id: j.local_voice_id }
          : prev
      );
      setNotice(
        `Saved preferred voice: ${j.engine_preference.toUpperCase()}${j.local_voice_id ? ` · ${j.local_voice_id.split(":")[1]}` : ""}`,
        "success"
      );
    }
  };

  const handlePreviewVoice = async (v: LocalVoiceItem) => {
    if (v.preview_url) {
      setPreviewAudioUrl(apiUrl(v.preview_url));
      setPreviewLabel(v.label);
      return;
    }
    setPreviewingVoice(v.id);
    try {
      const res = await fetch(apiUrl("/api/voices/preview"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ voiceId: v.id }),
      });
      const j = await res.json();
      if (j.ok && j.preview_url) {
        setPreviewAudioUrl(apiUrl(j.preview_url));
        setPreviewLabel(v.label);
        await loadLocalVoices();
      } else {
        setNotice(j.error || "Preview synthesis failed.", "error");
      }
    } finally {
      setPreviewingVoice(null);
    }
  };

  const handleUploadCustomVoice = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingRef(true);
    try {
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let binary = "";
      for (let i = 0; i < bytes.byteLength; i++) binary += String.fromCharCode(bytes[i]);
      const dataB64 = btoa(binary);
      const res = await fetch(apiUrl("/api/voices/upload"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename: file.name, dataB64 }),
      });
      const j = await res.json();
      if (j.ok) {
        setNotice(`Uploaded custom voice reference: ${j.file}`, "success");
        await loadLocalVoices();
        if (j.voice_id) await selectLocalEngineOrVoice("indicf5", j.voice_id);
      } else {
        setNotice(j.error || "Upload failed.", "error");
      }
    } finally {
      setUploadingRef(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const audioExports = vaultExports.filter((e) => Boolean(e.audio_url));
  const [selectedJobId, setSelectedJobId] = useState(audioExports[0]?.job_id ?? "");
  const [newSource, setNewSource] = useState("");
  const [newSpoken, setNewSpoken] = useState("");
  const [newCategory, setNewCategory] = useState<LexiconEntry["category"]>("honorific");
  const [newPause, setNewPause] = useState(120);
  const [lexQuery, setLexQuery] = useState("");
  const [lexCatFilter, setLexCatFilter] = useState("ALL");
  const [lexLimit, setLexLimit] = useState(60);

  const filteredLexicon = lexicon
    .map((entry, originalIndex) => ({ entry, originalIndex }))
    .filter(({ entry }) => {
      if (lexCatFilter !== "ALL" && entry.category !== lexCatFilter) return false;
      const q = lexQuery.trim().toLowerCase();
      if (!q) return true;
      return (
        entry.source.toLowerCase().includes(q) ||
        entry.spoken_bn.toLowerCase().includes(q) ||
        entry.category.toLowerCase().includes(q)
      );
    });
  const visibleLexicon = filteredLexicon.slice(0, lexLimit);

  useEffect(() => {
    if (!selectedJobId && audioExports[0]) setSelectedJobId(audioExports[0].job_id);
  }, [audioExports, selectedJobId]);

  const activeExport = audioExports.find((e) => e.job_id === selectedJobId) ?? audioExports[0];
  const targetHadith = hadiths.find((h) => h.id === activeExport?.hadith_id) ?? hadiths[0];

  const handleAddRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSource.trim() || !newSpoken.trim()) return;
    await addLexiconEntry({
      source: newSource.trim(),
      spoken_bn: newSpoken.trim(),
      category: newCategory,
      pause_after_ms: Math.max(0, Number(newPause) || 0),
    });
    setNewSource("");
    setNewSpoken("");
  };

  return (
    <div className="space-y-5">
      {/* LOCAL BANGLABOX MULTI-VOICE STUDIO */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Local Bangla Voice Cloning (IndicF5 · Offline & ref_text Aligned)"
          subtitle="Pick your preferred voice engine and single speaker — zero voice mixing, zero API limit, 0 MB idle RAM."
          action={
            <div className="flex flex-wrap items-center gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept=".wav,.mp3,.m4a,.ogg,.flac"
                className="hidden"
                onChange={(e) => void handleUploadCustomVoice(e)}
              />
              <button
                type="button"
                disabled={uploadingRef}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated text-studio-text"
              >
                {uploadingRef ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5 text-studio-accent" />}
                <span>Upload Voice (10–15s)</span>
              </button>
              <Pill tone={localVoices?.ready ? "verified" : "warning"}>
                {localVoices?.ready ? "IndicF5 Ready" : "Checking…"}
              </Pill>
            </div>
          }
        />

        {/* Engine Preference Selector */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          {[
            { id: "auto" as const, title: "Auto Hybrid (Fastest)", sub: "~20s Gemini Charon → IndicF5 offline fallback" },
            { id: "indicf5" as const, title: "IndicF5 Local Only", sub: "100% offline · ref_text aligned · MPS GPU" },
            { id: "gemini" as const, title: "Gemini Cloud Only", sub: "Charon (requires daily quota)" },
          ].map((eng) => {
            const active = (localVoices?.engine_preference ?? "auto") === eng.id;
            return (
              <button
                key={eng.id}
                type="button"
                onClick={() => void selectLocalEngineOrVoice(eng.id)}
                className={`p-3 rounded-control border text-left transition-colors ${
                  active
                    ? "bg-studio-accent-soft border-studio-accent"
                    : "bg-studio-elevated border-studio-border hover:border-studio-border-strong"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-studio-text">{eng.title}</span>
                  {active && <CheckCircle2 className="w-3.5 h-3.5 text-studio-accent shrink-0" />}
                </div>
                <p className="text-[11px] text-studio-muted mt-0.5">{eng.sub}</p>
              </button>
            );
          })}
        </div>

        {/* Multiple Local Voices Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3">
          {(localVoices?.voices ?? []).map((v) => {
            const selected = localVoices?.local_voice_id === v.id;
            const busy = previewingVoice === v.id;
            return (
              <div
                key={v.id}
                className={`p-3.5 rounded-card border flex flex-col justify-between gap-3 transition-colors ${
                  selected
                    ? "bg-studio-accent-soft border-studio-accent"
                    : "bg-studio-elevated border-studio-border hover:border-studio-border-strong"
                }`}
              >
                <div className="space-y-1">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-semibold text-studio-text leading-snug">{v.label}</span>
                    {selected && <Pill tone="accent">Active</Pill>}
                  </div>
                  <p className="text-[11px] font-mono text-studio-subtle">{v.tag}</p>
                  <p className="text-[11px] text-studio-muted leading-relaxed">{v.desc}</p>
                </div>
                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => void selectLocalEngineOrVoice("indicf5", v.id)}
                    className={`flex-1 min-h-[32px] px-2.5 rounded-control text-xs font-semibold border transition-colors ${
                      selected
                        ? "bg-studio-accent text-studio-accent-ink border-studio-accent"
                        : "bg-studio-surface text-studio-text border-studio-border-strong hover:border-studio-accent"
                    }`}
                  >
                    {selected ? "Selected" : "Use Voice"}
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handlePreviewVoice(v)}
                    aria-label={`Preview ${v.label}`}
                    className="inline-flex items-center justify-center gap-1 min-h-[32px] px-2.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-bg text-studio-text disabled:opacity-50"
                  >
                    {busy ? <Loader2 className="w-3 h-3 animate-spin" /> : <Play className="w-3 h-3 text-studio-accent" />}
                    <span>Play</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {previewAudioUrl && (
          <div className="p-3 rounded-control bg-studio-bg border border-studio-border space-y-1.5">
            <p className="text-[11px] font-semibold text-studio-text">Voice Sample · {previewLabel}</p>
            <audio key={previewAudioUrl} controls autoPlay src={previewAudioUrl} className="w-full h-10" />
          </div>
        )}
      </StudioCard>

      {/* Voice Profile Presets */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Male Alim Voice Profiles"
          subtitle="Tier 1: gemini-3.8-flash-tts · Tier 2: ElevenLabs eleven_v3 only · Tier 3: edge-tts (bn-BD-PradeepNeural)."
          action={
            <button
              type="button"
              onClick={() => void saveVoiceProfileLive(voiceProfile)}
              className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
            >
              <Save className="w-3.5 h-3.5" />
              <span>Save Profile to SQLite</span>
            </button>
          }
        />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {INITIAL_VOICE_PRESETS.map((preset) => {
            const active = voiceProfile.profile_id === preset.profile_id;
            return (
              <button
                key={preset.profile_id}
                type="button"
                onClick={() => selectVoicePreset(preset.profile_id)}
                className={`p-4 rounded-card border text-left transition-colors space-y-1.5 ${
                  active
                    ? "bg-studio-accent-soft border-studio-accent"
                    : "bg-studio-elevated border-transparent hover:border-studio-border-strong"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-studio-text flex items-center gap-1.5">
                    <Mic className="w-3.5 h-3.5 text-studio-accent" />
                    {preset.display_name}
                  </span>
                  {active && <Pill tone="accent">Active</Pill>}
                </div>
                <p className="text-[11px] font-mono text-studio-subtle">{preset.model_id}</p>
                <p className="text-xs text-studio-muted line-clamp-2">{preset.style_prompt}</p>
              </button>
            );
          })}
        </div>
      </StudioCard>

      {/* Real Audio Player + Cadence Controls */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-stretch">
        <StudioCard className="xl:col-span-7 space-y-4 flex flex-col justify-between">
          <SectionTitle
            title="Mastered Narration Preview"
            subtitle="Target -14.0 LUFS · True peak ≤ -1.0 dBTP · 48 kHz stereo · Halal dawn breeze only."
            action={
              audioExports.length > 0 ? (
                <select
                  aria-label="Select export narration audio"
                  value={activeExport?.job_id ?? ""}
                  onChange={(e) => setSelectedJobId(e.target.value)}
                  className="min-h-[32px] px-2 rounded-control text-xs font-mono bg-studio-bg border border-studio-border text-studio-text"
                >
                  {audioExports.map((ex) => (
                    <option key={ex.job_id} value={ex.job_id}>
                      {ex.job_id}
                    </option>
                  ))}
                </select>
              ) : undefined
            }
          />

          {activeExport?.audio_url ? (
            <div className="p-4 rounded-control bg-studio-elevated space-y-3">
              <audio controls preload="metadata" src={activeExport.audio_url} className="w-full h-11" />
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-studio-subtle">
                <span>
                  {activeExport.duration_sec ? `${activeExport.duration_sec}s · ` : ""}HTTP 206 streaming
                </span>
                {targetHadith && (
                  <button
                    type="button"
                    disabled={isBusyAction}
                    onClick={() => void runOneClickReel(targetHadith.id, true)}
                    className="inline-flex items-center gap-1 text-studio-accent font-sans font-semibold hover:underline disabled:opacity-50"
                  >
                    {isBusyAction ? <Loader2 className="w-3 h-3 animate-spin" /> : <Wand2 className="w-3 h-3" />}
                    <span>Re-synthesize Voice</span>
                  </button>
                )}
              </div>
            </div>
          ) : (
            <p className="text-xs text-studio-muted py-4">
              Render a Hadith first to stream its mastered `narration.wav` here.
            </p>
          )}
        </StudioCard>

        <StudioCard className="xl:col-span-5 space-y-4">
          <SectionTitle
            title="Cadence & Pause Settings"
            subtitle="Changes apply next render after saving profile."
          />
          <div className="space-y-4">
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="slider-paragraph" className="text-studio-muted">
                  Paragraph Pause
                </label>
                <span className="font-mono tabular-nums text-studio-text">
                  {voiceProfile.paragraph_pause_ms ?? 600} ms
                </span>
              </div>
              <input
                id="slider-paragraph"
                type="range"
                min={200}
                max={1400}
                step={50}
                value={voiceProfile.paragraph_pause_ms ?? 600}
                onChange={(e) => updateVoiceProfile({ paragraph_pause_ms: Number(e.target.value) })}
                className="w-full"
              />
            </div>

            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="slider-chunk" className="text-studio-muted">
                  Chunk Gap
                </label>
                <span className="font-mono tabular-nums text-studio-text">
                  {voiceProfile.chunk_pause_ms ?? 280} ms
                </span>
              </div>
              <input
                id="slider-chunk"
                type="range"
                min={100}
                max={800}
                step={20}
                value={voiceProfile.chunk_pause_ms ?? 280}
                onChange={(e) => updateVoiceProfile({ chunk_pause_ms: Number(e.target.value) })}
                className="w-full"
              />
            </div>

            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="slider-silence" className="text-studio-muted">
                  Dramatic Silence (Post-Alignment)
                </label>
                <span className="font-mono tabular-nums text-studio-rose font-semibold">
                  {((voiceProfile.pre_lesson_silence_ms ?? 400) / 1000).toFixed(2)} s
                </span>
              </div>
              <input
                id="slider-silence"
                type="range"
                min={200}
                max={1000}
                step={50}
                value={voiceProfile.pre_lesson_silence_ms ?? 400}
                onChange={(e) => updateVoiceProfile({ pre_lesson_silence_ms: Number(e.target.value) })}
                className="w-full"
              />
            </div>
          </div>
        </StudioCard>
      </div>

      {/* Pronunciation Lexicon Table (commits on blur/Enter — zero per-keystroke Python spawn!) */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title={`Pronunciation Lexicon (${lexicon.length} rules)`}
          subtitle="Applied longest-match-first before TTS so honorifics, Sahaba, Prophets, books & Islamic terms pronounce naturally. DB-locked captions stay verbatim."
        />

        {/* Fast Search & Category Filter for 400+ Rules */}
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            aria-label="Search pronunciation lexicon"
            placeholder={`Search ${lexicon.length} rules (e.g. বুখারী, সা., ইব্রাহিম)…`}
            value={lexQuery}
            onChange={(e) => {
              setLexQuery(e.target.value);
              setLexLimit(60);
            }}
            className="flex-1 min-w-[200px] min-h-[36px] px-3 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
          />
          <select
            aria-label="Filter lexicon category"
            value={lexCatFilter}
            onChange={(e) => {
              setLexCatFilter(e.target.value);
              setLexLimit(60);
            }}
            className="min-h-[36px] px-2.5 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
          >
            <option value="ALL">All Categories ({lexicon.length})</option>
            <option value="honorific">honorific</option>
            <option value="book_name">book_name</option>
            <option value="grade">grade</option>
            <option value="dhikr">dhikr</option>
            <option value="prophet">prophet</option>
            <option value="sahaba">sahaba</option>
            <option value="islamic_term">islamic_term</option>
            <option value="custom">custom</option>
          </select>
          <span className="text-[11px] font-mono text-studio-subtle tabular-nums">
            Showing {visibleLexicon.length}/{filteredLexicon.length}
          </span>
        </div>

        <form onSubmit={(e) => void handleAddRule(e)} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
          <input
            type="text"
            aria-label="Source term"
            placeholder="Source (e.g. ﷺ)"
            value={newSource}
            onChange={(e) => setNewSource(e.target.value)}
            className="min-h-[38px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
          />
          <input
            type="text"
            aria-label="Spoken Bangla expansion"
            placeholder="Spoken Bangla…"
            value={newSpoken}
            onChange={(e) => setNewSpoken(e.target.value)}
            className="min-h-[38px] px-3 rounded-control text-sm font-bangla bg-studio-bg border border-studio-border text-studio-text lg:col-span-2"
          />
          <div className="flex gap-2">
            <select
              aria-label="Lexicon category"
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value as LexiconEntry["category"])}
              className="flex-1 min-h-[38px] px-2 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
            >
              <option value="honorific">honorific</option>
              <option value="book_name">book_name</option>
              <option value="grade">grade</option>
              <option value="dhikr">dhikr</option>
              <option value="prophet">prophet</option>
              <option value="sahaba">sahaba</option>
              <option value="islamic_term">islamic_term</option>
              <option value="custom">custom</option>
            </select>
            <input
              type="number"
              aria-label="Pause after milliseconds"
              min={0}
              max={1000}
              value={newPause}
              onChange={(e) => setNewPause(Number(e.target.value))}
              className="w-20 min-h-[38px] px-2 rounded-control text-xs font-mono bg-studio-bg border border-studio-border text-studio-text"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Rule</span>
          </button>
        </form>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs min-w-[580px]">
            <thead className="border-b border-studio-border text-studio-subtle">
              <tr>
                <th className="py-2 pr-3 font-medium">Source</th>
                <th className="py-2 px-3 font-medium">Spoken Bangla</th>
                <th className="py-2 px-3 font-medium">Category</th>
                <th className="py-2 px-3 font-medium text-right">Pause</th>
                <th className="py-2 pl-3 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-studio-border">
              {visibleLexicon.map(({ entry, originalIndex }) => (
                <tr key={`${entry.source}-${originalIndex}`}>
                  <td className="py-1.5 pr-3 font-mono text-studio-text">
                    <input
                      type="text"
                      aria-label={`Source term row ${originalIndex + 1}`}
                      value={entry.source}
                      onChange={(e) => updateLexiconEntryLocal(originalIndex, { ...entry, source: e.target.value })}
                      onBlur={() => void commitLexiconEntry(entry)}
                      className="w-full bg-transparent border border-transparent hover:border-studio-border focus:border-studio-accent rounded px-1.5 py-1"
                    />
                  </td>
                  <td className="py-1.5 px-3 font-bangla text-studio-text">
                    <input
                      type="text"
                      aria-label={`Spoken Bangla row ${originalIndex + 1}`}
                      value={entry.spoken_bn}
                      onChange={(e) => updateLexiconEntryLocal(originalIndex, { ...entry, spoken_bn: e.target.value })}
                      onBlur={() => void commitLexiconEntry(entry)}
                      className="w-full bg-transparent border border-transparent hover:border-studio-border focus:border-studio-accent rounded px-1.5 py-1"
                    />
                  </td>
                  <td className="py-1.5 px-3">
                    <Pill tone="neutral">{entry.category}</Pill>
                  </td>
                  <td className="py-1.5 px-3 font-mono tabular-nums text-right text-studio-muted">
                    {entry.pause_after_ms} ms
                  </td>
                  <td className="py-1.5 pl-3 text-right">
                    <button
                      type="button"
                      aria-label={`Delete lexicon rule ${entry.source}`}
                      onClick={() => void deleteLexiconEntry(originalIndex)}
                      className="inline-flex items-center justify-center p-1.5 rounded-control text-studio-muted hover:text-studio-danger hover:bg-studio-danger-soft"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {filteredLexicon.length > visibleLexicon.length && (
          <div className="flex justify-center pt-1">
            <button
              type="button"
              onClick={() => setLexLimit((l) => l + 80)}
              className="min-h-[36px] px-4 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated text-studio-text"
            >
              Show more ({filteredLexicon.length - visibleLexicon.length} remaining)
            </button>
          </div>
        )}
      </StudioCard>
    </div>
  );
}
