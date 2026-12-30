import React, { useEffect, useMemo, useRef } from "react";
import {
  VISUAL_DNA_MOODS,
  createSeededRng,
  solveCameraPreset,
  type CameraPreset,
  type VisualDnaMood,
} from "@islamic-reel-pl/three-vfx-engine";
import type { ScenePresetId } from "@islamic-reel-pl/scene-library";
import { ReferenceBadge } from "./ReferenceBadge";

interface ScenePreviewCanvasProps {
  presetId: ScenePresetId;
  moodId: VisualDnaMood;
  seed: number;
  cameraPreset: CameraPreset;
  isPlaying: boolean;
  playheadSec: number;
  durationSec: number;
  onTick: (nextSec: number) => void;
  captionBn: string;
  arabicOverlay: string;
  badgeBookBn: string;
  badgeNumber: string;
  badgeGrade: string;
  badgeGradeSource: string;
  aspect?: "16:9" | "9:16";
}

interface DustMote {
  x: number;
  y: number;
  r: number;
  speedY: number;
  driftX: number;
  phase: number;
  alpha: number;
}

/**
 * Deterministic 720p-aspect live preview using Canvas for symbolic geometry/particles/god-rays
 * ONLY — all Bangla & Arabic text renders strictly inside the HTML/CSS overlay (GEMINI.md §5).
 */
export function ScenePreviewCanvas({
  presetId,
  moodId,
  seed,
  cameraPreset,
  isPlaying,
  playheadSec,
  durationSec,
  onTick,
  captionBn,
  arabicOverlay,
  badgeBookBn,
  badgeNumber,
  badgeGrade,
  badgeGradeSource,
  aspect = "16:9",
}: ScenePreviewCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const timeRef = useRef(playheadSec);
  timeRef.current = playheadSec;

  const dustMotes = useMemo<DustMote[]>(() => {
    const rng = createSeededRng(seed);
    return Array.from({ length: 110 }, () => ({
      x: rng(),
      y: rng(),
      r: 0.9 + rng() * 2.6,
      speedY: 0.008 + rng() * 0.022,
      driftX: (rng() - 0.5) * 0.015,
      phase: rng() * Math.PI * 2,
      alpha: 0.25 + rng() * 0.65,
    }));
  }, [seed]);

  useEffect(() => {
    if (!isPlaying) return;
    let rafId = 0;
    let lastTs = performance.now();
    let emitAccum = 0;

    const loop = (now: number) => {
      const dt = Math.min(0.05, (now - lastTs) / 1000);
      lastTs = now;
      emitAccum += dt;
      const next = (timeRef.current + dt) % durationSec;
      timeRef.current = next;
      if (emitAccum >= 0.12) {
        emitAccum = 0;
        onTick(next);
      }
      rafId = requestAnimationFrame(loop);
    };

    rafId = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(rafId);
  }, [isPlaying, durationSec, onTick]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const mood = VISUAL_DNA_MOODS[moodId];
    const w = canvas.width;
    const h = canvas.height;
    const progress = durationSec > 0 ? playheadSec / durationSec : 0;
    const cam = solveCameraPreset(cameraPreset, progress);
    const camOffsetX = cam.position[0] * 18;
    const camScale = 1 + (4.8 - cam.position[2]) * 0.05;

    // 1. Sky Zenith → Horizon Wash gradient
    const skyGrad = ctx.createLinearGradient(0, 0, 0, h);
    skyGrad.addColorStop(0, mood.skyZenith);
    skyGrad.addColorStop(0.62, mood.horizonWash);
    skyGrad.addColorStop(1, mood.shadowGround);
    ctx.fillStyle = skyGrad;
    ctx.fillRect(0, 0, w, h);

    // 2. Soft horizon radial light bloom
    const glowX = w * 0.5 - camOffsetX * 0.4;
    const glowY = h * 0.48;
    const glowGrad = ctx.createRadialGradient(glowX, glowY, 10, glowX, glowY, w * 0.55);
    glowGrad.addColorStop(0, `${mood.warmAccent}55`);
    glowGrad.addColorStop(0.35, `${mood.keyLight}24`);
    glowGrad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = glowGrad;
    ctx.fillRect(0, 0, w, h);

    // 3. Volumetric diagonal god-rays
    ctx.save();
    for (let i = 0; i < 5; i++) {
      const sway = Math.sin(playheadSec * 0.35 + i * 1.1) * 18;
      const baseX = w * (0.24 + i * 0.13) + sway - camOffsetX * 0.3;
      const rayGrad = ctx.createLinearGradient(baseX, 0, baseX + 120, h * 0.85);
      rayGrad.addColorStop(0, `${mood.warmAccent}28`);
      rayGrad.addColorStop(0.65, `${mood.keyLight}0e`);
      rayGrad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = rayGrad;
      ctx.beginPath();
      ctx.moveTo(baseX - 28, 0);
      ctx.lineTo(baseX + 34, 0);
      ctx.lineTo(baseX + 190, h * 0.9);
      ctx.lineTo(baseX + 55, h * 0.9);
      ctx.closePath();
      ctx.fill();
    }
    ctx.restore();

    // 4. Symbolic Islamic silhouette (zero human/prophetic figures)
    ctx.save();
    ctx.translate(w * 0.5 - camOffsetX, h * 0.62);
    ctx.scale(camScale, camScale);

    // Subtle floor plane
    ctx.fillStyle = mood.shadowGround;
    ctx.globalAlpha = 0.72;
    ctx.fillRect(-w, h * 0.08, w * 2, h);
    ctx.globalAlpha = 1;

    // Outer pointed Islamic arch silhouette (always frames scenes gently)
    ctx.strokeStyle = `${mood.keyLight}78`;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(-210, 90);
    ctx.lineTo(-210, -85);
    ctx.quadraticCurveTo(-210, -210, 0, -255);
    ctx.quadraticCurveTo(210, -210, 210, -85);
    ctx.lineTo(210, 90);
    ctx.stroke();

    // Preset-specific central symbolic object
    ctx.fillStyle = `${mood.shadowGround}f0`;
    ctx.strokeStyle = mood.keyLight;
    ctx.lineWidth = 2.2;

    if (presetId === "rehal_book" || presetId === "mashrabiya_arch") {
      // Wooden Rehal & open pages glow
      ctx.beginPath();
      ctx.moveTo(-92, 46);
      ctx.lineTo(-10, -10);
      ctx.lineTo(10, -10);
      ctx.lineTo(92, 46);
      ctx.lineTo(66, 56);
      ctx.lineTo(0, 12);
      ctx.lineTo(-66, 56);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Open sacred book V-wings
      ctx.fillStyle = `${mood.warmAccent}d9`;
      ctx.beginPath();
      ctx.moveTo(0, -14);
      ctx.quadraticCurveTo(-48, -42, -96, -24);
      ctx.lineTo(-82, 12);
      ctx.quadraticCurveTo(-42, -2, 0, 10);
      ctx.closePath();
      ctx.fill();

      ctx.beginPath();
      ctx.moveTo(0, -14);
      ctx.quadraticCurveTo(48, -42, 96, -24);
      ctx.lineTo(82, 12);
      ctx.quadraticCurveTo(42, -2, 0, 10);
      ctx.closePath();
      ctx.fill();
    } else if (presetId === "hourglass") {
      // Brass hourglass silhouette
      ctx.beginPath();
      ctx.moveTo(-54, -95);
      ctx.lineTo(54, -95);
      ctx.lineTo(10, -4);
      ctx.lineTo(54, 86);
      ctx.lineTo(-54, 86);
      ctx.lineTo(-10, -4);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      // Falling golden stream
      ctx.fillStyle = mood.warmAccent;
      ctx.fillRect(-1.5, -2, 3, 68);
    } else if (presetId === "scale_of_deeds") {
      // Balance pillar and gently tilting beam
      const tilt = Math.sin(playheadSec * 0.9) * 0.08;
      ctx.fillRect(-5, -110, 10, 185);
      ctx.strokeRect(-40, 72, 80, 10);
      ctx.save();
      ctx.translate(0, -90);
      ctx.rotate(tilt);
      ctx.strokeRect(-118, -3, 236, 6);
      for (const sx of [-102, 102]) {
        ctx.beginPath();
        ctx.moveTo(sx, 3);
        ctx.lineTo(sx - 26, 56);
        ctx.lineTo(sx + 26, 56);
        ctx.closePath();
        ctx.stroke();
      }
      ctx.restore();
    } else if (presetId === "oasis") {
      // Quiet reflective crescent pool & gentle ripples
      ctx.fillStyle = `${mood.warmAccent}44`;
      ctx.beginPath();
      ctx.ellipse(0, 42, 180, 26, 0, 0, Math.PI * 2);
      ctx.fill();
      for (let r = 0; r < 3; r++) {
        const rad = 40 + ((playheadSec * 24 + r * 46) % 130);
        ctx.strokeStyle = `${mood.warmAccent}60`;
        ctx.beginPath();
        ctx.ellipse(0, 42, rad, rad * 0.14, 0, 0, Math.PI * 2);
        ctx.stroke();
      }
    } else {
      // Dawn sky rising sun disc
      const sunGrad = ctx.createRadialGradient(0, -45, 6, 0, -45, 110);
      sunGrad.addColorStop(0, mood.warmAccent);
      sunGrad.addColorStop(0.5, `${mood.keyLight}77`);
      sunGrad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = sunGrad;
      ctx.beginPath();
      ctx.arc(0, -45, 110, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();

    // 5. Deterministic golden dust motes
    for (const mote of dustMotes) {
      const x = ((mote.x + mote.driftX * playheadSec + Math.sin(playheadSec + mote.phase) * 0.01 + 1) % 1) * w;
      const y = ((mote.y - mote.speedY * playheadSec + 2) % 1) * h;
      const twinkle = 0.65 + 0.35 * Math.sin(playheadSec * 1.8 + mote.phase);
      ctx.fillStyle = mood.warmAccent;
      ctx.globalAlpha = mote.alpha * twinkle;
      ctx.beginPath();
      ctx.arc(x, y, mote.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }, [presetId, moodId, dustMotes, cameraPreset, playheadSec, durationSec]);

  return (
    <div
      className={`relative w-full overflow-hidden rounded-card border border-studio-border bg-black ${
        aspect === "9:16" ? "aspect-[9/16] max-w-[320px] mx-auto" : "aspect-video"
      }`}
    >
      <canvas
        ref={canvasRef}
        width={aspect === "9:16" ? 540 : 1280}
        height={aspect === "9:16" ? 960 : 720}
        className="w-full h-full block object-cover"
      />

      {/* HTML/CSS HUD Overlay — ALL Bangla & Arabic rendered strictly in Chromium DOM */}
      <div className="pointer-events-none absolute inset-0 flex flex-col justify-between p-3 sm:p-5 bg-gradient-to-t from-black/75 via-transparent to-black/35">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="px-2 py-0.5 rounded bg-black/55 border border-white/15 text-[10px] font-mono text-white/90 uppercase tracking-wide">
            {aspect} · 720p Preview · Seed {seed}
          </span>
          <span className="px-2 py-0.5 rounded bg-black/55 border border-white/15 text-[10px] font-mono text-[#f3d18d]">
            {moodId}
          </span>
        </div>

        <div className="flex flex-col items-center text-center gap-2 sm:gap-3 px-1">
          <p
            dir="rtl"
            lang="ar"
            className="font-arabic text-base sm:text-2xl text-[#f9e9c4] drop-shadow-[0_2px_6px_rgba(0,0,0,0.85)] leading-relaxed max-w-[92%]"
          >
            {arabicOverlay}
          </p>
          <p
            lang="bn"
            className="font-bangla text-sm sm:text-lg font-semibold text-white drop-shadow-[0_2px_8px_rgba(0,0,0,0.9)] leading-snug max-w-[88%]"
          >
            {captionBn}
          </p>
          <div className="pt-1">
            <ReferenceBadge
              overlay
              bookNameBn={badgeBookBn}
              hadithNumber={badgeNumber}
              grade={badgeGrade}
              gradeSource={badgeGradeSource}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
