import { useState } from "react";
import { Shuffle, ShieldCheck } from "lucide-react";
import {
  VISUAL_DNA_MOODS,
  type CameraPreset,
  type VisualDnaMood,
} from "@islamic-reel-pl/three-vfx-engine";
import { TEN_SYMBOLIC_SCENES } from "../data/demoData";
import { useStudioStore } from "../stores/studioStore";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";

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
    hadiths,
    selectedHadithId,
    scenePlates,
    setActiveSceneId,
    setVisualMood,
    setSceneSeed,
    setCameraPreset,
  } = useStudioStore();

  const [selectedPlateIdx, setSelectedPlateIdx] = useState(0);
  const [previewAspect, setPreviewAspect] = useState<"9:16" | "16:9">("9:16");

  const activeScene =
    TEN_SYMBOLIC_SCENES.find((s) => s.id === activeSceneId) ?? TEN_SYMBOLIC_SCENES[0];
  const activeHadith = hadiths.find((h) => h.id === selectedHadithId) ?? hadiths[0];
  const activePlate = scenePlates[selectedPlateIdx % Math.max(1, scenePlates.length)];
  const mood = VISUAL_DNA_MOODS[visualMood];

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Real Photorealistic Plate + HTML/CSS HUD Overlay Preview */}
        <StudioCard className="xl:col-span-7 space-y-4">
          <SectionTitle
            title="Live Cinema Plate & HUD Preview"
            subtitle={`Permanent Vault: ${scenePlates.length} photorealistic 9:16 plates (library/scene_plates/) + 20 live natural SVG overlays + 36 animated icons.`}
            action={
              <div className="flex items-center gap-1.5">
                {(["9:16", "16:9"] as const).map((ratio) => (
                  <button
                    key={ratio}
                    type="button"
                    onClick={() => setPreviewAspect(ratio)}
                    className={`px-2.5 py-1 rounded-control text-[11px] font-mono border ${
                      previewAspect === ratio
                        ? "bg-studio-accent-soft border-studio-accent text-studio-accent font-semibold"
                        : "bg-studio-surface border-studio-border text-studio-muted"
                    }`}
                  >
                    {ratio}
                  </button>
                ))}
              </div>
            }
          />

          <div
            className={`relative mx-auto overflow-hidden rounded-card border border-studio-border bg-[#07090d] ${
              previewAspect === "9:16" ? "aspect-[9/16] max-w-[340px]" : "aspect-video w-full"
            }`}
          >
            {activePlate ? (
              <img
                src={activePlate.url}
                alt={activePlate.file}
                className="w-full h-full object-cover"
              />
            ) : (
              <div
                className="w-full h-full"
                style={{
                  background: `linear-gradient(180deg, ${mood.skyZenith}, ${mood.horizonWash}, ${mood.shadowGround})`,
                }}
              />
            )}

            {/* Mood scrim */}
            <div
              className="absolute inset-0 pointer-events-none"
              style={{
                background:
                  "linear-gradient(180deg, rgba(6,9,15,0.5) 0%, rgba(6,9,15,0.08) 32%, rgba(6,9,15,0.22) 62%, rgba(4,6,10,0.88) 100%)",
              }}
            />

            {/* HTML/CSS HUD Overlay (real DB Hadith!) */}
            {activeHadith && (
              <div className="absolute inset-0 flex flex-col justify-between p-4 text-center">
                <div className="flex justify-center">
                  <ReferenceBadge
                    overlay
                    bookNameBn={activeHadith.book_name_bn}
                    hadithNumber={activeHadith.hadith_number}
                    grade={activeHadith.grade}
                    gradeSource={activeHadith.grade_source}
                  />
                </div>
                <div className="space-y-2 pb-2">
                  <p
                    dir="rtl"
                    lang="ar"
                    className="font-arabic text-base sm:text-lg leading-relaxed text-[#f9e9c4] line-clamp-2"
                    style={{ textShadow: "0 2px 10px rgba(0,0,0,0.9)" }}
                  >
                    {activeHadith.arabic_text}
                  </p>
                  <p
                    lang="bn"
                    className="font-bangla text-xs sm:text-sm font-semibold text-white line-clamp-2 leading-snug"
                    style={{ textShadow: "0 2px 10px rgba(0,0,0,0.95)" }}
                  >
                    {activeHadith.bangla_translation}
                  </p>
                  <p className="font-mono text-[10px] text-white/75">
                    {activePlate?.file ?? activeScene.preset_id} · seed {sceneSeed} · {cameraPreset}
                  </p>
                </div>
              </div>
            )}
          </div>

          {/* Scene Plate Strip */}
          {scenePlates.length > 0 && (
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 pt-1 max-h-[300px] overflow-y-auto pr-1">
              {scenePlates.map((plate, i) => (
                <button
                  key={plate.file}
                  type="button"
                  onClick={() => setSelectedPlateIdx(i)}
                  className={`rounded-control overflow-hidden border-2 transition-colors text-left ${
                    i === selectedPlateIdx % scenePlates.length
                      ? "border-studio-accent"
                      : "border-transparent opacity-85 hover:opacity-100"
                  }`}
                >
                  <img
                    src={plate.url}
                    alt={plate.title_en || plate.file}
                    className="w-full aspect-[4/3] object-cover block"
                  />
                  <span className="block px-1.5 py-1 text-[9px] font-mono text-studio-muted truncate bg-studio-elevated">
                    {plate.fx_preset ? `${plate.fx_preset} · ×${plate.use_count ?? 0}` : plate.file}
                  </span>
                </button>
              ))}
            </div>
          )}
        </StudioCard>

        {/* Visual DNA & Controls */}
        <StudioCard className="xl:col-span-5 space-y-4">
          <SectionTitle
            title="Visual DNA & Camera"
            subtitle="Symbolic environments only — zero depictions of Prophets (AS) or Companions (RA)."
            action={
              <Pill tone="verified">
                <ShieldCheck className="w-3 h-3" />
                <span>Ethics OK</span>
              </Pill>
            }
          />

          <div className="space-y-2">
            <p className="text-xs font-medium text-studio-muted">Color Mood</p>
            <div className="space-y-1.5">
              {(Object.keys(VISUAL_DNA_MOODS) as VisualDnaMood[]).map((moodId) => {
                const m = VISUAL_DNA_MOODS[moodId];
                const active = visualMood === moodId;
                return (
                  <button
                    key={moodId}
                    type="button"
                    onClick={() => setVisualMood(moodId)}
                    className={`w-full flex items-center justify-between gap-2 px-3 py-2.5 rounded-control border text-left transition-colors ${
                      active
                        ? "bg-studio-accent-soft border-studio-accent"
                        : "bg-studio-elevated border-transparent hover:border-studio-border-strong"
                    }`}
                  >
                    <div className="min-w-0">
                      <p className="font-mono text-[11px] font-semibold text-studio-text">{m.id}</p>
                      <p className="text-[11px] font-bangla text-studio-muted truncate">{m.label_bn}</p>
                    </div>
                    <span className="flex items-center gap-1 shrink-0" aria-hidden="true">
                      <span className="w-4 h-4 rounded-full border border-studio-border" style={{ backgroundColor: m.skyZenith }} />
                      <span className="w-4 h-4 rounded-full border border-studio-border" style={{ backgroundColor: m.keyLight }} />
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label htmlFor="scene-seed" className="block text-xs font-medium text-studio-muted">
                Deterministic Seed
              </label>
              <div className="flex gap-1.5">
                <input
                  id="scene-seed"
                  type="number"
                  min={0}
                  max={999999}
                  value={sceneSeed}
                  onChange={(e) => setSceneSeed(Number(e.target.value))}
                  className="flex-1 min-w-0 min-h-[38px] px-2.5 rounded-control text-xs font-mono bg-studio-bg border border-studio-border text-studio-text"
                />
                <button
                  type="button"
                  aria-label="Randomize seed"
                  onClick={() => setSceneSeed(Math.floor(Math.random() * 9999))}
                  className="min-w-[38px] min-h-[38px] flex items-center justify-center rounded-control border border-studio-border bg-studio-elevated hover:border-studio-accent"
                >
                  <Shuffle className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
            <div className="space-y-1">
              <label htmlFor="cam-preset" className="block text-xs font-medium text-studio-muted">
                Camera Preset
              </label>
              <select
                id="cam-preset"
                value={cameraPreset}
                onChange={(e) => setCameraPreset(e.target.value as CameraPreset)}
                className="w-full min-h-[38px] px-2.5 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
              >
                {CAMERA_PRESETS.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="pt-2 border-t border-studio-border text-[11px] font-mono text-studio-subtle space-y-1">
            <p>Preset: {activeScene.preset_id}</p>
            <p>Budget: {(activeScene.estimated_triangles / 1000).toFixed(0)}k tris (≤ 120k M1 limit)</p>
          </div>
        </StudioCard>
      </div>

      {/* 10-Scene Symbolic Library */}
      <StudioCard className="space-y-3">
        <SectionTitle
          title="10-Scene Symbolic Library"
          subtitle="Reusable presets matched to your M1 8GB geometry budget."
        />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
          {TEN_SYMBOLIC_SCENES.map((scene) => {
            const active = activeSceneId === scene.id;
            return (
              <button
                key={scene.id}
                type="button"
                onClick={() => setActiveSceneId(scene.id)}
                className={`p-3 rounded-control border text-left transition-colors space-y-1 ${
                  active
                    ? "bg-studio-accent-soft border-studio-accent"
                    : "bg-studio-elevated border-transparent hover:border-studio-border-strong"
                }`}
              >
                <p className="text-xs font-semibold text-studio-text truncate">{scene.title_en}</p>
                <p className="text-[11px] font-bangla text-studio-muted truncate">{scene.title_bn}</p>
                <p className="text-[10px] font-mono text-studio-subtle">
                  seed {scene.default_seed} · {(scene.estimated_triangles / 1000).toFixed(0)}k
                </p>
              </button>
            );
          })}
        </div>
      </StudioCard>
    </div>
  );
}
