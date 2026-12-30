import React, { useEffect, useRef } from "react";
import { createSeededRng } from "@islamic-reel-pl/three-vfx-engine";
import { useStudioStore } from "../stores/studioStore";

interface WaveformCanvasProps {
  seed?: number;
  progress: number;
  preLessonSilenceMs: number;
  onSeek: (ratio: number) => void;
}

export function WaveformCanvas({
  seed = 42,
  progress,
  preLessonSilenceMs,
  onSeek,
}: WaveformCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const theme = useStudioStore((s) => s.theme);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);

    const styles = getComputedStyle(document.documentElement);
    const accent = styles.getPropertyValue("--studio-accent").trim() || "#b07b27";
    const muted = styles.getPropertyValue("--studio-border-strong").trim() || "#d2c5b3";
    const rose = styles.getPropertyValue("--studio-sweet-rose").trim() || "#a55663";
    const bg = styles.getPropertyValue("--studio-surface-elevated").trim() || "#f4efe7";

    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, width, height);

    // Silence marker window (~58% through narration)
    const gapStart = 0.56;
    const gapWidth = Math.min(0.11, Math.max(0.03, preLessonSilenceMs / 6000));
    ctx.fillStyle = theme === "light" ? "rgba(165, 86, 99, 0.14)" : "rgba(217, 143, 154, 0.16)";
    ctx.fillRect(width * gapStart, 0, width * gapWidth, height);

    const rng = createSeededRng(seed);
    const barCount = 96;
    const step = width / barCount;
    const barW = Math.max(2, step * 0.56);
    const midY = height / 2;

    for (let i = 0; i < barCount; i++) {
      const ratio = i / barCount;
      const inGap = ratio >= gapStart && ratio <= gapStart + gapWidth;
      const amp = inGap
        ? 0.05
        : 0.18 + Math.abs(Math.sin(i * 0.29)) * 0.42 + rng() * 0.34;
      const barH = Math.max(4, amp * (height * 0.8));
      ctx.fillStyle = ratio <= progress ? accent : muted;
      const x = i * step + (step - barW) / 2;
      ctx.beginPath();
      ctx.roundRect(x, midY - barH / 2, barW, barH, 2);
      ctx.fill();
    }

    // Playhead line
    const playX = Math.max(1, Math.min(width - 1, progress * width));
    ctx.fillStyle = rose;
    ctx.fillRect(playX - 1, 0, 2, height);
  }, [seed, progress, preLessonSilenceMs, theme]);

  return (
    <div className="space-y-1.5">
      <canvas
        ref={canvasRef}
        width={760}
        height={116}
        role="img"
        aria-label="Narration audio waveform preview showing dramatic silence gap"
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const ratio = (e.clientX - rect.left) / rect.width;
          onSeek(Math.max(0, Math.min(1, ratio)));
        }}
        className="w-full h-[108px] rounded-control border border-studio-border cursor-pointer block"
      />
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-studio-subtle font-mono">
        <span>Click waveform to scrub playhead</span>
        <span className="text-studio-rose">
          Highlighted band = +{preLessonSilenceMs}ms post-alignment dramatic silence
        </span>
      </div>
    </div>
  );
}
