import React, { useState } from "react";
import {
  Mic,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Trash2,
} from "lucide-react";
import type { LexiconEntry } from "@islamic-reel-pl/audio-dictionary";
import { INITIAL_VOICE_PRESETS } from "../data/demoData";
import { useStudioStore } from "../stores/studioStore";
import { WaveformCanvas } from "../components/WaveformCanvas";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";

export function VoiceStudioPage() {
  const {
    voiceProfile,
    lexicon,
    isPlaying,
    playheadSec,
    durationSec,
    selectVoicePreset,
    updateVoiceProfile,
    addLexiconEntry,
    updateLexiconEntry,
    deleteLexiconEntry,
    togglePlaying,
    setPlayheadSec,
    setNotice,
  } = useStudioStore();

  const [newSource, setNewSource] = useState("");
  const [newSpoken, setNewSpoken] = useState("");
  const [newCategory, setNewCategory] = useState<LexiconEntry["category"]>("honorific");
  const [newPause, setNewPause] = useState(120);

  const handleAddRule = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSource.trim() || !newSpoken.trim()) return;
    addLexiconEntry({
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
      {/* Voice Profile Presets */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Voice Profile Presets (Male Alim Verified)"
          subtitle="Tier 1: gemini-3.8-flash-tts · Tier 2: ElevenLabs eleven_v3 ONLY · Tier 3: edge-tts (bn-BD-PradeepNeural)."
          action={<Pill tone="verified">Target -14.0 LUFS / -1.0 dBTP</Pill>}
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
                    : "bg-studio-elevated border-studio-border hover:border-studio-border-strong"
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
                <p className="text-xs text-studio-muted line-clamp-2">
                  {preset.style_prompt}
                </p>
              </button>
            );
          })}
        </div>
      </StudioCard>

      {/* Waveform + Timing Sliders */}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-4">
        <StudioCard className="xl:col-span-3 space-y-4">
          <SectionTitle
            title="Narration Waveform Preview"
            subtitle="0.4s dramatic silence is inserted AFTER Whisper BN alignment with +400ms timestamp shift."
            action={
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={togglePlaying}
                  className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
                >
                  {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                  <span>{isPlaying ? "Pause" : "Play"}</span>
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setNotice("Queued single-line TTS regeneration (chunk loudness matched before concat).")
                  }
                  className="inline-flex items-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-elevated text-studio-text hover:border-studio-accent"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Regenerate Line</span>
                </button>
              </div>
            }
          />
          <WaveformCanvas
            seed={voiceProfile.voice_seed ?? 42}
            progress={durationSec > 0 ? playheadSec / durationSec : 0}
            preLessonSilenceMs={voiceProfile.pre_lesson_silence_ms}
            onSeek={(ratio) => setPlayheadSec(ratio * durationSec)}
          />
        </StudioCard>

        <StudioCard className="xl:col-span-2 space-y-4">
          <SectionTitle
            title="Cadence & Pause Controls"
            subtitle="Consistent seed & style prompt enforced across chunks."
          />

          <div className="space-y-4">
            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="slider-paragraph" className="text-studio-muted font-medium">
                  Paragraph Pause
                </label>
                <span className="font-mono tabular-nums text-studio-text">
                  {voiceProfile.paragraph_pause_ms} ms
                </span>
              </div>
              <input
                id="slider-paragraph"
                type="range"
                min={200}
                max={1400}
                step={50}
                value={voiceProfile.paragraph_pause_ms}
                onChange={(e) =>
                  updateVoiceProfile({ paragraph_pause_ms: Number(e.target.value) })
                }
                className="w-full"
              />
            </div>

            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="slider-chunk" className="text-studio-muted font-medium">
                  Chunk Gap
                </label>
                <span className="font-mono tabular-nums text-studio-text">
                  {voiceProfile.chunk_pause_ms} ms
                </span>
              </div>
              <input
                id="slider-chunk"
                type="range"
                min={100}
                max={800}
                step={20}
                value={voiceProfile.chunk_pause_ms}
                onChange={(e) =>
                  updateVoiceProfile({ chunk_pause_ms: Number(e.target.value) })
                }
                className="w-full"
              />
            </div>

            <div className="space-y-1">
              <div className="flex justify-between text-xs">
                <label htmlFor="slider-silence" className="text-studio-muted font-medium">
                  Dramatic Silence (Post-Alignment)
                </label>
                <span className="font-mono tabular-nums text-studio-rose font-semibold">
                  {(voiceProfile.pre_lesson_silence_ms / 1000).toFixed(2)} s
                </span>
              </div>
              <input
                id="slider-silence"
                type="range"
                min={200}
                max={1000}
                step={50}
                value={voiceProfile.pre_lesson_silence_ms}
                onChange={(e) =>
                  updateVoiceProfile({ pre_lesson_silence_ms: Number(e.target.value) })
                }
                className="w-full"
              />
            </div>
          </div>
        </StudioCard>
      </div>

      {/* Editable Arabic-Bangla Pronunciation Lexicon */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title={`Arabic–Bangla Pronunciation Lexicon (${lexicon.length} rules)`}
          subtitle="Applied before TTS synthesis so honorifics & terms stay crisp without altering DB-locked subtitle text."
        />

        <form onSubmit={handleAddRule} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
          <input
            type="text"
            aria-label="Source Arabic or abbreviation"
            placeholder="Source (e.g. ﷺ)"
            value={newSource}
            onChange={(e) => setNewSource(e.target.value)}
            className="min-h-[40px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
          />
          <input
            type="text"
            aria-label="Spoken Bangla expansion"
            placeholder="Spoken Bangla…"
            value={newSpoken}
            onChange={(e) => setNewSpoken(e.target.value)}
            className="min-h-[40px] px-3 rounded-control text-sm font-bangla bg-studio-bg border border-studio-border text-studio-text lg:col-span-2"
          />
          <div className="flex gap-2">
            <select
              aria-label="Lexicon category"
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value as LexiconEntry["category"])}
              className="flex-1 min-h-[40px] px-2 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
            >
              <option value="honorific">honorific</option>
              <option value="book_name">book_name</option>
              <option value="grade">grade</option>
              <option value="dhikr">dhikr</option>
              <option value="custom">custom</option>
            </select>
            <input
              type="number"
              aria-label="Pause after ms"
              min={0}
              max={1000}
              value={newPause}
              onChange={(e) => setNewPause(Number(e.target.value))}
              className="w-20 min-h-[40px] px-2 rounded-control text-xs font-mono bg-studio-bg border border-studio-border text-studio-text"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 min-h-[40px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Add Rule</span>
          </button>
        </form>

        <div className="overflow-x-auto rounded-control border border-studio-border">
          <table className="w-full text-left text-xs min-w-[600px]">
            <thead className="bg-studio-elevated border-b border-studio-border text-studio-muted">
              <tr>
                <th className="px-3 py-2.5 font-medium">Source</th>
                <th className="px-3 py-2.5 font-medium">Spoken Bangla</th>
                <th className="px-3 py-2.5 font-medium">Category</th>
                <th className="px-3 py-2.5 font-medium">Pause (ms)</th>
                <th className="px-3 py-2.5 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-studio-border bg-studio-surface">
              {lexicon.map((entry, idx) => (
                <tr key={`${entry.source}-${idx}`}>
                  <td className="px-3 py-2 font-mono text-studio-text">
                    <input
                      type="text"
                      aria-label={`Source term row ${idx + 1}`}
                      value={entry.source}
                      onChange={(e) =>
                        updateLexiconEntry(idx, { ...entry, source: e.target.value })
                      }
                      className="w-full bg-transparent border border-transparent hover:border-studio-border focus:border-studio-accent rounded px-1.5 py-1"
                    />
                  </td>
                  <td className="px-3 py-2 font-bangla text-studio-text">
                    <input
                      type="text"
                      aria-label={`Spoken Bangla row ${idx + 1}`}
                      value={entry.spoken_bn}
                      onChange={(e) =>
                        updateLexiconEntry(idx, { ...entry, spoken_bn: e.target.value })
                      }
                      className="w-full bg-transparent border border-transparent hover:border-studio-border focus:border-studio-accent rounded px-1.5 py-1"
                    />
                  </td>
                  <td className="px-3 py-2">
                    <Pill tone="neutral">{entry.category}</Pill>
                  </td>
                  <td className="px-3 py-2 font-mono tabular-nums text-studio-muted">
                    {entry.pause_after_ms}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <button
                      type="button"
                      aria-label={`Delete lexicon rule ${entry.source}`}
                      onClick={() => deleteLexiconEntry(idx)}
                      className="inline-flex items-center justify-center p-1.5 rounded-control text-studio-muted hover:text-studio-danger hover:bg-studio-danger-soft transition-colors"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </StudioCard>
    </div>
  );
}
