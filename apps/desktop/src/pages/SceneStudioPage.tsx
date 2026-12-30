import { useState } from "react";
import { Pause, Play, Shuffle } from "lucide-react";
import {
  VISUAL_DNA_MOODS,
  type CameraPreset,
  type VisualDnaMood,
} from "@islamic-reel-pl/three-vfx-engine";
import { TEN_SYMBOLIC_SCENES } from "../data/demoData";
import { useStudioStore } from "../stores/studioStore";
import { ScenePreviewCanvas } from "../components/ScenePreviewCanvas";
import { Pill, SectionTitle, StudioCard, formatSec } from "../components/StudioUi";

const CAMERA_PRESETS: Array<{ id: CameraPreset; label: string }> = [
  { id: "slow_push_in", label: "Slow Push In" },
  { id: "arch_reveal_glide", label: "Arch Reveal Glide" },
  { id: "orbital_hero_arc", label: "Orbital Hero Arc" },
  { id: "zenith_crane_down", label: "Zenith Crane Down" },
  { id: "macro_drift_right", label: "Macro Drift Right" },
  { id: "static_breathing", label: "Static Breathing" },
];

export function SceneStudioPage() {
  const {
    activeSceneId,
    visualMood,
    sceneSeed,
    cameraPreset,
    isPlaying,
    playheadSec,
    durationSec,
    hadiths,
    selectedHadithId,
    subtitles,
    setActiveSceneId,
    setVisualMood,
    setSceneSeed,
    setCameraPreset,
    togglePlaying,
    setPlayheadSec,
  } = useStudioStore();

  const [previewAspect, setPreviewAspect] = useState<"16:9" | "9:16">("16:9");

  const activeScene =
    TEN_SYMBOLIC_SCENES.find((s) => s.id === activeSceneId) ?? TEN_SYMBOLIC_SCENES[0];
  const activeHadith =
    hadiths.find((h) => h.id === selectedHadithId) ?? hadiths[0];
  const activeCue =
    subtitles.find(
      (c) => playheadSec * 1000 >= c.start_ms && playheadSec * 1000 <= c.end_ms
    ) ?? subtitles[0];

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        {/* Live Deterministic Canvas Preview */}
        <StudioCard className="xl:col-span-8 space-y-4">
          <SectionTitle
            title="Live 720p Symbolic Scene Preview"
            subtitle="Deterministic seeded dust motes & volumetric god-rays in Canvas; all Bangla/Arabic text in Chromium HTML/CSS overlay."
            action={
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setPreviewAspect("16:9")}
                  className={`px-2.5 py-1.5 rounded-control text-[11px] font-mono border ${
                    previewAspect === "16:9"
                      ? "bg-studio-accent-soft border-studio-accent text-studio-accent font-semibold"
                      : "bg-studio-elevated border-studio-border text-studio-muted"
                  }`}
                >
                  16:9
                </button>
                <button
                  type="button"
                  onClick={() => setPreviewAspect("9:16")}
                  className={`px-2.5 py-1.5 rounded-control text-[11px] font-mono border ${
                    previewAspect === "9:16"
                      ? "bg-studio-accent-soft border-studio-accent text-studio-accent font-semibold"
                      : "bg-studio-elevated border-studio-border text-studio-muted"
                  }`}
                >
                  9:16
                </button>
              </div>
            }
          />

          <ScenePreviewCanvas
            presetId={activeScene.preset_id}
            moodId={visualMood}
            seed={sceneSeed}
            cameraPreset={cameraPreset}
            isPlaying={isPlaying}
            playheadSec={playheadSec}
            durationSec={durationSec}
            onTick={setPlayheadSec}
            captionBn={activeCue.text_bn}
            arabicOverlay={activeHadith.arabic_text}
            badgeBookBn={activeHadith.book_name_bn}
            badgeNumber={activeHadith.hadith_number}
            badgeGrade={activeHadith.grade}
            badgeGradeSource={activeHadith.grade_source}
            aspect={previewAspect}
          />

          {/* Transport / Scrub Bar */}
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="button"
              onClick={togglePlaying}
              aria-label={isPlaying ? "Pause scene preview" : "Play scene preview"}
              className="inline-flex items-center justify-center gap-1.5 min-w-[96px] min-h-[40px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
            >
              {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              <span>{isPlaying ? "Pause" : "Play"}</span>
            </button>

            <input
              type="range"
              aria-label="Scene timeline scrubber"
              min={0}
              max={durationSec}
              step={0.1}
              value={playheadSec}
              onChange={(e) => setPlayheadSec(Number(e.target.value))}
              className="flex-1 min-w-[140px]"
            />

            <span className="font-mono text-xs tabular-nums text-studio-muted shrink-0">
              {formatSec(playheadSec)} / {formatSec(durationSec)}
            </span>
          </div>
        </StudioCard>

        {/* Scene Inspector Controls */}
        <StudioCard className="xl:col-span-4 space-y-4">
          <SectionTitle
            title="Visual DNA & Camera Controls"
            subtitle="Ethics lock active — zero faces or prophetic depictions."
          />

          {/* Mood Switcher */}
          <div className="space-y-2">
            <p className="text-xs font-medium text-studio-muted">Visual DNA Mood</p>
            <div className="space-y-2">
              {(Object.keys(VISUAL_DNA_MOODS) as VisualDnaMood[]).map((moodId) => {
                const mood = VISUAL_DNA_MOODS[moodId];
                const active = visualMood === moodId;
                return (
                  <button
                    key={moodId}
                    type="button"
                    onClick={() => setVisualMood(moodId)}
                    className={`w-full flex items-center justify-between gap-2 p-2.5 rounded-control border text-left transition-colors ${
                      active
                        ? "bg-studio-accent-soft border-studio-accent"
                        : "bg-studio-elevated border-studio-border hover:border-studio-border-strong"
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="font-mono text-[11px] font-semibold text-studio-text">
                        {mood.id}
                      </p>
                      <p className="text-[11px] font-bangla text-studio-muted truncate">
                        {mood.label_bn}
                      </p>
                    </div>
                    <div className="flex items-center gap-1 shrink-0" aria-hidden="true">
                      <span
                        className="w-4 h-4 rounded-full border border-studio-border"
                        style={{ backgroundColor: mood.skyZenith }}
                      />
                      <span
                        className="w-4 h-4 rounded-full border border-studio-border"
                        style={{ backgroundColor: mood.keyLight }}
                      />
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Seed Control */}
          <div className="space-y-1.5">
            <label htmlFor="scene-seed" className="block text-xs font-medium text-studio-muted">
              Deterministic Render Seed
            </label>
            <div className="flex gap-2">
              <input
                id="scene-seed"
                type="number"
                min={0}
                max={999999}
                value={sceneSeed}
                onChange={(e) => setSceneSeed(Number(e.target.value))}
                className="flex-1 min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
              />
              <button
                type="button"
                aria-label="Randomize scene seed"
                onClick={() => setSceneSeed(Math.floor(Math.random() * 9999))}
                className="min-w-[40px] min-h-[40px] flex items-center justify-center rounded-control border border-studio-border bg-studio-elevated text-studio-text hover:border-studio-accent"
              >
                <Shuffle className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Camera Preset */}
          <div className="space-y-1.5">
            <label htmlFor="camera-preset" className="block text-xs font-medium text-studio-muted">
              Camera Motion Preset
            </label>
            <select
              id="camera-preset"
              value={cameraPreset}
              onChange={(e) => setCameraPreset(e.target.value as CameraPreset)}
              className="w-full min-h-[40px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
            >
              {CAMERA_PRESETS.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>

          <div className="p-3 rounded-control border border-studio-border bg-studio-elevated text-[11px] font-mono text-studio-subtle space-y-1">
            <p>Active Preset: {activeScene.preset_id}</p>
            <p>Triangles: {(activeScene.estimated_triangles / 1000).toFixed(0)}k (≤ 120k M1 budget)</p>
            <p className="text-studio-verified">Ethics Check: PASS (Symbolic only)</p>
          </div>
        </StudioCard>
      </div>

      {/* 10-Scene Symbolic Selector */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="10-Scene Symbolic Library"
          subtitle="Select any architectural or symbolic scene preset (zero human/prophetic depictions)."
        />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
          {TEN_SYMBOLIC_SCENES.map((scene) => {
            const active = activeSceneId === scene.id;
            return (
              <button
                key={scene.id}
                type="button"
                onClick={() => setActiveSceneId(scene.id)}
                className={`p-3 rounded-card border text-left transition-colors space-y-1 ${
                  active
                    ? "bg-studio-accent-soft border-studio-accent"
                    : "bg-studio-elevated border-studio-border hover:border-studio-border-strong"
                }`}
              >
                <p className="text-xs font-semibold text-studio-text truncate">
                  {scene.title_en}
                </p>
                <p className="text-[11px] font-bangla text-studio-muted truncate">
                  {scene.title_bn}
                </p>
                <div className="flex items-center justify-between pt-1">
                  <span className="font-mono text-[10px] text-studio-subtle">
                    seed {scene.default_seed}
                  </span>
                  <Pill tone={active ? "accent" : "neutral"} className="text-[10px] px-2 py-0">
                    {(scene.estimated_triangles / 1000).toFixed(0)}k
                  </Pill>
                </div>
              </button>
            );
          })}
        </div>
      </StudioCard>
    </div>
  );
}
