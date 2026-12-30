import {
  createSeededRng,
  VISUAL_DNA_MOODS,
  type MoodPalette,
  type VisualDnaMood,
} from "@islamic-reel-pl/three-vfx-engine";
import type { ScenePresetId } from "./types";

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16) || 0;
  const g = parseInt(clean.slice(2, 4), 16) || 0;
  const b = parseInt(clean.slice(4, 6), 16) || 0;
  return `rgba(${r}, ${g}, ${b}, ${Math.max(0, Math.min(1, alpha)).toFixed(3)})`;
}

function drawBackdrop(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const bg = ctx.createLinearGradient(0, 0, 0, height);
  bg.addColorStop(0, palette.skyZenith);
  bg.addColorStop(0.62, palette.horizonWash);
  bg.addColorStop(1, palette.shadowGround);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);

  const glowX = width * (0.5 + Math.sin(timeSec * 0.18) * 0.04);
  const glowY = height * 0.36;
  const glowRadius = Math.max(width, height) * 0.56;
  const halo = ctx.createRadialGradient(glowX, glowY, 0, glowX, glowY, glowRadius);
  halo.addColorStop(0, hexToRgba(palette.warmAccent, 0.28));
  halo.addColorStop(0.35, hexToRgba(palette.keyLight, 0.16));
  halo.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = halo;
  ctx.fillRect(0, 0, width, height);
}

function drawVolumetricRays(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number,
  seed: number,
  rayCount = 5
): void {
  const rng = createSeededRng(seed ^ 0x51a7b3);
  ctx.save();
  ctx.globalCompositeOperation = "screen";

  for (let i = 0; i < rayCount; i++) {
    const spread = (i / Math.max(1, rayCount - 1)) - 0.5;
    const baseAngle = spread * 0.6 + (rng() - 0.5) * 0.06 + Math.sin(timeSec * 0.4 + i) * 0.025;
    const originX = width * (0.5 + spread * 0.22);
    const originY = -height * 0.08;
    const length = height * 1.18;
    const halfWidth = width * (0.045 + rng() * 0.04);

    const endX = originX + Math.sin(baseAngle) * length;
    const endY = originY + Math.cos(baseAngle) * length;

    const grad = ctx.createLinearGradient(originX, originY, endX, endY);
    const pulse = 0.08 + 0.06 * Math.sin(timeSec * 0.9 + i * 1.3);
    grad.addColorStop(0, hexToRgba(palette.warmAccent, pulse * 1.7));
    grad.addColorStop(0.55, hexToRgba(palette.keyLight, pulse));
    grad.addColorStop(1, "rgba(0,0,0,0)");

    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(originX - halfWidth * 0.3, originY);
    ctx.lineTo(originX + halfWidth * 0.3, originY);
    ctx.lineTo(endX + halfWidth * 1.9, endY);
    ctx.lineTo(endX - halfWidth * 1.9, endY);
    ctx.closePath();
    ctx.fill();
  }

  ctx.restore();
}

function drawGoldenDust(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number,
  seed: number,
  count = 64
): void {
  const rng = createSeededRng(seed ^ 0x2f6e2b1);
  ctx.save();
  for (let i = 0; i < count; i++) {
    const bx = rng();
    const by = rng();
    const speed = 0.02 + rng() * 0.045;
    const drift = 0.015 + rng() * 0.025;
    const phase = rng() * Math.PI * 2;
    const radius = (0.8 + rng() * 2.1) * (Math.min(width, height) / 720);

    const x = ((bx + Math.sin(timeSec * 0.8 + phase) * drift) % 1 + 1) % 1;
    const y = ((by - timeSec * speed) % 1 + 1) % 1;
    const alpha = 0.16 + 0.38 * (0.5 + 0.5 * Math.sin(timeSec * 1.7 + phase));

    ctx.fillStyle = hexToRgba(i % 3 === 0 ? palette.warmAccent : palette.keyLight, alpha);
    ctx.beginPath();
    ctx.arc(x * width, y * height, Math.max(0.7, radius), 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

function drawVignette(ctx: CanvasRenderingContext2D, palette: MoodPalette, width: number, height: number): void {
  const r = Math.max(width, height) * 0.68;
  const v = ctx.createRadialGradient(width / 2, height * 0.48, r * 0.36, width / 2, height / 2, r);
  v.addColorStop(0, "rgba(0,0,0,0)");
  v.addColorStop(1, hexToRgba(palette.shadowGround, 0.72));
  ctx.fillStyle = v;
  ctx.fillRect(0, 0, width, height);
}

function drawEightPointStar(
  ctx: CanvasRenderingContext2D,
  cx: number,
  cy: number,
  outerR: number,
  innerR: number,
  rotation: number
): void {
  ctx.beginPath();
  for (let i = 0; i < 16; i++) {
    const a = rotation + (i * Math.PI) / 8;
    const rad = i % 2 === 0 ? outerR : innerR;
    const x = cx + Math.cos(a) * rad;
    const y = cy + Math.sin(a) * rad;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.closePath();
}

function drawRehalBook(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const cx = width * 0.5;
  const cy = height * 0.62;
  const s = Math.min(width, height);
  const breathe = Math.sin(timeSec * 0.9) * s * 0.008;

  // Floor horizon platform
  ctx.fillStyle = hexToRgba(palette.shadowGround, 0.65);
  ctx.fillRect(0, cy + s * 0.14, width, height - cy);

  // Soft golden aura rising from open book
  const aura = ctx.createRadialGradient(cx, cy - s * 0.08 + breathe, s * 0.02, cx, cy - s * 0.08, s * 0.36);
  aura.addColorStop(0, hexToRgba(palette.warmAccent, 0.52));
  aura.addColorStop(0.5, hexToRgba(palette.keyLight, 0.16));
  aura.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = aura;
  ctx.beginPath();
  ctx.arc(cx, cy - s * 0.08, s * 0.36, 0, Math.PI * 2);
  ctx.fill();

  // Carved walnut X-stand (Rehal)
  ctx.save();
  ctx.translate(cx, cy + s * 0.06);
  ctx.strokeStyle = "#3E2618";
  ctx.lineWidth = s * 0.028;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(-s * 0.22, s * 0.1);
  ctx.lineTo(s * 0.18, -s * 0.12);
  ctx.moveTo(s * 0.22, s * 0.1);
  ctx.lineTo(-s * 0.18, -s * 0.12);
  ctx.stroke();

  // Brass inlay lines
  ctx.strokeStyle = hexToRgba(palette.keyLight, 0.72);
  ctx.lineWidth = Math.max(1.5, s * 0.004);
  ctx.beginPath();
  ctx.moveTo(-s * 0.2, s * 0.09);
  ctx.lineTo(s * 0.16, -s * 0.11);
  ctx.moveTo(s * 0.2, s * 0.09);
  ctx.lineTo(-s * 0.16, -s * 0.11);
  ctx.stroke();
  ctx.restore();

  // Open parchment pages (zero text — geometric illumination only)
  ctx.save();
  ctx.translate(cx, cy - s * 0.03 + breathe);
  const pageTilt = 0.03 + Math.sin(timeSec * 0.7) * 0.012;

  for (const dir of [-1, 1] as const) {
    ctx.save();
    ctx.scale(dir, 1);
    ctx.rotate(-0.34 - pageTilt);
    ctx.fillStyle = "#F4E6C8";
    ctx.strokeStyle = palette.keyLight;
    ctx.lineWidth = Math.max(1.5, s * 0.004);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.quadraticCurveTo(s * 0.12, -s * 0.028, s * 0.24, -s * 0.005);
    ctx.lineTo(s * 0.23, s * 0.018);
    ctx.quadraticCurveTo(s * 0.12, s * 0.0, 0, s * 0.024);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

    // Subtle geometric border bar on parchment
    ctx.fillStyle = hexToRgba(palette.keyLight, 0.42);
    ctx.fillRect(s * 0.04, -s * 0.006, s * 0.14, s * 0.004);
    ctx.restore();
  }
  ctx.restore();
}

function drawMashrabiyaArch(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const cx = width * 0.5;
  const s = Math.min(width, height);
  const archW = s * 0.52;
  const archBottom = height * 0.88;
  const archSpringY = height * 0.44;

  // Background geometric lattice glow inside arch
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(cx - archW / 2, archBottom);
  ctx.lineTo(cx - archW / 2, archSpringY);
  ctx.quadraticCurveTo(cx - archW * 0.48, height * 0.22, cx, height * 0.14);
  ctx.quadraticCurveTo(cx + archW * 0.48, height * 0.22, cx + archW / 2, archSpringY);
  ctx.lineTo(cx + archW / 2, archBottom);
  ctx.closePath();

  const innerGrad = ctx.createLinearGradient(0, height * 0.12, 0, archBottom);
  innerGrad.addColorStop(0, hexToRgba(palette.warmAccent, 0.72));
  innerGrad.addColorStop(0.5, hexToRgba(palette.keyLight, 0.28));
  innerGrad.addColorStop(1, hexToRgba(palette.horizonWash, 0.18));
  ctx.fillStyle = innerGrad;
  ctx.fill();
  ctx.clip();

  // Carved lattice diamonds (mashrabiya screen)
  ctx.strokeStyle = hexToRgba(palette.shadowGround, 0.68);
  ctx.lineWidth = Math.max(2, s * 0.007);
  const step = s * 0.068;
  const shift = Math.sin(timeSec * 0.25) * s * 0.004;
  for (let x = cx - archW; x <= cx + archW; x += step) {
    for (let y = height * 0.1; y <= archBottom; y += step) {
      drawEightPointStar(ctx, x + shift, y, step * 0.42, step * 0.22, Math.PI / 8);
      ctx.stroke();
    }
  }
  ctx.restore();

  // Dark carved arch frame around opening
  ctx.save();
  ctx.fillStyle = hexToRgba(palette.shadowGround, 0.88);
  ctx.beginPath();
  ctx.rect(0, 0, width, height);
  ctx.moveTo(cx - archW / 2, archBottom);
  ctx.lineTo(cx - archW / 2, archSpringY);
  ctx.quadraticCurveTo(cx - archW * 0.48, height * 0.22, cx, height * 0.14);
  ctx.quadraticCurveTo(cx + archW * 0.48, height * 0.22, cx + archW / 2, archSpringY);
  ctx.lineTo(cx + archW / 2, archBottom);
  ctx.closePath();
  ctx.fill("evenodd");

  // Brass trim outline
  ctx.strokeStyle = hexToRgba(palette.keyLight, 0.78);
  ctx.lineWidth = Math.max(2, s * 0.006);
  ctx.beginPath();
  ctx.moveTo(cx - archW / 2, archBottom);
  ctx.lineTo(cx - archW / 2, archSpringY);
  ctx.quadraticCurveTo(cx - archW * 0.48, height * 0.22, cx, height * 0.14);
  ctx.quadraticCurveTo(cx + archW * 0.48, height * 0.22, cx + archW / 2, archSpringY);
  ctx.lineTo(cx + archW / 2, archBottom);
  ctx.stroke();
  ctx.restore();
}

function drawHourglass(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const cx = width * 0.5;
  const cy = height * 0.5;
  const s = Math.min(width, height);
  const progress = 0.2 + ((timeSec * 0.08) % 0.65);

  // Brass frame plates & pillars
  const halfH = s * 0.28;
  const halfW = s * 0.14;
  ctx.fillStyle = hexToRgba(palette.keyLight, 0.9);
  ctx.fillRect(cx - halfW * 1.25, cy - halfH - s * 0.028, halfW * 2.5, s * 0.028);
  ctx.fillRect(cx - halfW * 1.25, cy + halfH, halfW * 2.5, s * 0.028);

  ctx.strokeStyle = hexToRgba(palette.keyLight, 0.78);
  ctx.lineWidth = Math.max(3, s * 0.011);
  ctx.beginPath();
  ctx.moveTo(cx - halfW * 1.05, cy - halfH);
  ctx.lineTo(cx - halfW * 1.05, cy + halfH);
  ctx.moveTo(cx + halfW * 1.05, cy - halfH);
  ctx.lineTo(cx + halfW * 1.05, cy + halfH);
  ctx.stroke();

  // Glass outline
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(cx - halfW * 0.85, cy - halfH);
  ctx.quadraticCurveTo(cx - halfW * 0.82, cy - halfH * 0.25, cx - s * 0.012, cy);
  ctx.quadraticCurveTo(cx - halfW * 0.82, cy + halfH * 0.25, cx - halfW * 0.85, cy + halfH);
  ctx.lineTo(cx + halfW * 0.85, cy + halfH);
  ctx.quadraticCurveTo(cx + halfW * 0.82, cy + halfH * 0.25, cx + s * 0.012, cy);
  ctx.quadraticCurveTo(cx + halfW * 0.82, cy - halfH * 0.25, cx + halfW * 0.85, cy - halfH);
  ctx.closePath();

  ctx.fillStyle = hexToRgba(palette.warmAccent, 0.14);
  ctx.fill();
  ctx.strokeStyle = hexToRgba(palette.warmAccent, 0.72);
  ctx.lineWidth = Math.max(1.5, s * 0.005);
  ctx.stroke();
  ctx.clip();

  // Upper sand receding
  const topSandLevel = cy - halfH * (1 - progress * 0.9);
  ctx.fillStyle = palette.warmAccent;
  ctx.beginPath();
  ctx.moveTo(cx - halfW, topSandLevel);
  ctx.quadraticCurveTo(cx, topSandLevel + s * 0.03, cx + halfW, topSandLevel);
  ctx.lineTo(cx + halfW * 0.2, cy);
  ctx.lineTo(cx - halfW * 0.2, cy);
  ctx.closePath();
  ctx.fill();

  // Lower sand cone growing
  const botSandHeight = halfH * progress * 0.72;
  ctx.fillStyle = palette.keyLight;
  ctx.beginPath();
  ctx.moveTo(cx - halfW, cy + halfH);
  ctx.lineTo(cx, cy + halfH - botSandHeight);
  ctx.lineTo(cx + halfW, cy + halfH);
  ctx.closePath();
  ctx.fill();

  // Falling golden sand stream
  ctx.strokeStyle = hexToRgba(palette.warmAccent, 0.92);
  ctx.lineWidth = Math.max(1.5, s * 0.0045);
  ctx.beginPath();
  ctx.moveTo(cx, cy);
  ctx.lineTo(cx, cy + halfH - botSandHeight);
  ctx.stroke();
  ctx.restore();
}

function drawScaleOfDeeds(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const cx = width * 0.5;
  const baseY = height * 0.76;
  const topY = height * 0.34;
  const s = Math.min(width, height);
  const tilt = Math.sin(timeSec * 0.85) * 0.1;
  const beamHalf = s * 0.25;

  // Pedestal base
  ctx.fillStyle = "#2E1E14";
  ctx.fillRect(cx - s * 0.14, baseY, s * 0.28, s * 0.036);
  ctx.fillStyle = palette.keyLight;
  ctx.fillRect(cx - s * 0.015, topY, s * 0.03, baseY - topY);

  // Fulcrum medallion
  drawEightPointStar(ctx, cx, topY, s * 0.034, s * 0.02, 0);
  ctx.fillStyle = palette.warmAccent;
  ctx.fill();

  // Tilting brass beam
  const lx = cx - Math.cos(tilt) * beamHalf;
  const ly = topY - Math.sin(tilt) * beamHalf;
  const rx = cx + Math.cos(tilt) * beamHalf;
  const ry = topY + Math.sin(tilt) * beamHalf;

  ctx.strokeStyle = palette.keyLight;
  ctx.lineWidth = Math.max(4, s * 0.012);
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(lx, ly);
  ctx.lineTo(rx, ry);
  ctx.stroke();

  // Hanging chains and brass pans
  for (const [px, py] of [
    [lx, ly],
    [rx, ry],
  ] as const) {
    const panY = py + s * 0.22;
    const panR = s * 0.085;
    ctx.strokeStyle = hexToRgba(palette.warmAccent, 0.78);
    ctx.lineWidth = Math.max(1.5, s * 0.004);
    ctx.beginPath();
    ctx.moveTo(px, py);
    ctx.lineTo(px - panR, panY);
    ctx.moveTo(px, py);
    ctx.lineTo(px + panR, panY);
    ctx.stroke();

    ctx.fillStyle = hexToRgba(palette.keyLight, 0.88);
    ctx.beginPath();
    ctx.arc(px, panY, panR, 0, Math.PI);
    ctx.closePath();
    ctx.fill();
  }
}

function drawDawnHorizon(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number,
  seed: number
): void {
  const rng = createSeededRng(seed ^ 0x104a8);
  const horizonY = height * 0.62;
  const sunRise = Math.sin(timeSec * 0.25) * height * 0.02;
  const sunR = Math.min(width, height) * 0.14;

  // Fading stars near zenith
  for (let i = 0; i < 28; i++) {
    const sx = rng() * width;
    const sy = rng() * horizonY * 0.72;
    const sr = 0.8 + rng() * 1.4;
    ctx.fillStyle = hexToRgba(palette.warmAccent, 0.25 + 0.25 * Math.sin(timeSec * 1.5 + i));
    ctx.beginPath();
    ctx.arc(sx, sy, sr, 0, Math.PI * 2);
    ctx.fill();
  }

  // Radiant dawn disk
  const sunGrad = ctx.createRadialGradient(width * 0.5, horizonY - sunRise, sunR * 0.1, width * 0.5, horizonY - sunRise, sunR * 2.2);
  sunGrad.addColorStop(0, hexToRgba(palette.warmAccent, 0.92));
  sunGrad.addColorStop(0.45, hexToRgba(palette.keyLight, 0.42));
  sunGrad.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = sunGrad;
  ctx.beginPath();
  ctx.arc(width * 0.5, horizonY - sunRise, sunR * 2.2, 0, Math.PI * 2);
  ctx.fill();

  // Layered tranquil dune ridges
  const layers = [
    { y: horizonY, amp: height * 0.032, color: hexToRgba(palette.horizonWash, 0.75) },
    { y: horizonY + height * 0.06, amp: height * 0.042, color: hexToRgba(palette.shadowGround, 0.68) },
    { y: horizonY + height * 0.14, amp: height * 0.036, color: hexToRgba(palette.shadowGround, 0.92) },
  ];
  layers.forEach((layer, idx) => {
    ctx.fillStyle = layer.color;
    ctx.beginPath();
    ctx.moveTo(0, height);
    for (let x = 0; x <= width; x += width / 24) {
      const wave = Math.sin((x / width) * Math.PI * (2 + idx * 0.5) + idx * 1.7) * layer.amp;
      ctx.lineTo(x, layer.y + wave);
    }
    ctx.lineTo(width, height);
    ctx.closePath();
    ctx.fill();
  });
}

function drawSeedToTree(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number,
  seed: number
): void {
  const cx = width * 0.5;
  const groundY = height * 0.78;
  const s = Math.min(width, height);
  const growth = Math.max(0.28, Math.min(1, 0.42 + (Math.sin(timeSec * 0.35 - Math.PI / 2) * 0.5 + 0.5) * 0.58));

  // Earth mound
  ctx.fillStyle = hexToRgba(palette.shadowGround, 0.92);
  ctx.beginPath();
  ctx.ellipse(cx, groundY + s * 0.03, s * 0.34, s * 0.075, 0, 0, Math.PI * 2);
  ctx.fill();

  // Glowing seed nestled at the base
  const seedGlow = ctx.createRadialGradient(cx, groundY, 2, cx, groundY, s * 0.09);
  seedGlow.addColorStop(0, hexToRgba(palette.warmAccent, 0.85));
  seedGlow.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = seedGlow;
  ctx.beginPath();
  ctx.arc(cx, groundY, s * 0.09, 0, Math.PI * 2);
  ctx.fill();

  // Symbolic branching olive tree (no figures)
  const rng = createSeededRng(seed ^ 0x77b13);
  const trunkH = s * 0.36 * growth;
  ctx.strokeStyle = "#4B3221";
  ctx.lineWidth = Math.max(3, s * 0.022 * growth);
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(cx, groundY);
  ctx.quadraticCurveTo(cx - s * 0.015, groundY - trunkH * 0.5, cx, groundY - trunkH);
  ctx.stroke();

  const branchCount = 6;
  for (let i = 0; i < branchCount; i++) {
    const t = 0.45 + (i / branchCount) * 0.55;
    const dir = i % 2 === 0 ? -1 : 1;
    const bx = cx;
    const by = groundY - trunkH * t;
    const ex = bx + dir * s * (0.09 + rng() * 0.14) * growth;
    const ey = by - s * (0.07 + rng() * 0.08) * growth;

    ctx.strokeStyle = "#5A3B26";
    ctx.lineWidth = Math.max(2, s * 0.008 * growth);
    ctx.beginPath();
    ctx.moveTo(bx, by);
    ctx.quadraticCurveTo((bx + ex) * 0.5, by - s * 0.03, ex, ey);
    ctx.stroke();

    // Canopy clusters
    const leafR = s * (0.048 + rng() * 0.03) * growth;
    ctx.fillStyle = hexToRgba(i % 2 === 0 ? palette.keyLight : "#2E8B6E", 0.52 + rng() * 0.25);
    ctx.beginPath();
    ctx.arc(ex, ey, leafR, 0, Math.PI * 2);
    ctx.fill();
  }

  // Crown canopy
  ctx.fillStyle = hexToRgba(palette.warmAccent, 0.36);
  ctx.beginPath();
  ctx.arc(cx, groundY - trunkH - s * 0.05 * growth, s * 0.085 * growth, 0, Math.PI * 2);
  ctx.fill();
}

function drawDesertOasis(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const cx = width * 0.5;
  const horizonY = height * 0.54;
  const s = Math.min(width, height);

  // Subtle crescent moon
  ctx.save();
  ctx.fillStyle = hexToRgba(palette.warmAccent, 0.85);
  ctx.beginPath();
  ctx.arc(cx + s * 0.2, height * 0.22, s * 0.048, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = palette.skyZenith;
  ctx.beginPath();
  ctx.arc(cx + s * 0.215, height * 0.212, s * 0.042, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  // Sand banks
  ctx.fillStyle = hexToRgba(palette.shadowGround, 0.8);
  ctx.fillRect(0, horizonY, width, height - horizonY);

  // Reflective oasis water ellipse
  const poolW = width * 0.72;
  const poolH = height * 0.26;
  const waterGrad = ctx.createLinearGradient(0, horizonY + height * 0.05, 0, horizonY + height * 0.32);
  waterGrad.addColorStop(0, hexToRgba(palette.horizonWash, 0.92));
  waterGrad.addColorStop(0.5, hexToRgba(palette.keyLight, 0.28));
  waterGrad.addColorStop(1, hexToRgba(palette.shadowGround, 0.9));
  ctx.fillStyle = waterGrad;
  ctx.beginPath();
  ctx.ellipse(cx, horizonY + height * 0.16, poolW * 0.5, poolH * 0.5, 0, 0, Math.PI * 2);
  ctx.fill();

  // Concentric peaceful ripples
  ctx.strokeStyle = hexToRgba(palette.warmAccent, 0.32);
  ctx.lineWidth = Math.max(1.2, s * 0.003);
  for (let i = 0; i < 4; i++) {
    const phase = ((timeSec * 0.28 + i * 0.25) % 1);
    ctx.globalAlpha = 1 - phase;
    ctx.beginPath();
    ctx.ellipse(
      cx,
      horizonY + height * 0.16,
      poolW * (0.08 + phase * 0.38),
      poolH * (0.08 + phase * 0.34),
      0,
      0,
      Math.PI * 2
    );
    ctx.stroke();
  }
  ctx.globalAlpha = 1;

  // Flanking date palm silhouettes
  for (const dir of [-1, 1] as const) {
    const baseX = cx + dir * s * 0.28;
    const baseY = horizonY + s * 0.06;
    const topX = baseX - dir * s * 0.04;
    const topY = baseY - s * 0.24;
    ctx.strokeStyle = hexToRgba(palette.shadowGround, 0.95);
    ctx.lineWidth = Math.max(4, s * 0.015);
    ctx.beginPath();
    ctx.moveTo(baseX, baseY);
    ctx.quadraticCurveTo(baseX - dir * s * 0.01, baseY - s * 0.14, topX, topY);
    ctx.stroke();

    ctx.lineWidth = Math.max(2, s * 0.007);
    for (let f = -2; f <= 2; f++) {
      ctx.beginPath();
      ctx.moveTo(topX, topY);
      ctx.quadraticCurveTo(topX + f * s * 0.045, topY - s * 0.04, topX + f * s * 0.075, topY + s * 0.025);
      ctx.stroke();
    }
  }
}

function drawStormLighthouse(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number,
  seed: number
): void {
  const cx = width * 0.5;
  const s = Math.min(width, height);
  const seaY = height * 0.72;
  const topY = height * 0.26;

  // Diagonal calm storm rain lines
  const rng = createSeededRng(seed ^ 0x412c7);
  ctx.strokeStyle = hexToRgba(palette.warmAccent, 0.16);
  ctx.lineWidth = 1;
  for (let i = 0; i < 42; i++) {
    const rx = ((rng() * width + timeSec * 140) % width);
    const ry = ((rng() * seaY + timeSec * 280) % seaY);
    ctx.beginPath();
    ctx.moveTo(rx, ry);
    ctx.lineTo(rx - 8, ry + 22);
    ctx.stroke();
  }

  // Sweeping beacon volumetric beam
  const sweep = Math.sin(timeSec * 0.9) * 0.35;
  for (const dir of [-1, 1] as const) {
    const grad = ctx.createLinearGradient(cx, topY, cx + dir * width * 0.52, topY + sweep * height * 0.3);
    grad.addColorStop(0, hexToRgba(palette.warmAccent, 0.55));
    grad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(cx, topY - s * 0.015);
    ctx.lineTo(cx + dir * width * 0.56, topY - s * 0.14 + sweep * height * 0.3);
    ctx.lineTo(cx + dir * width * 0.56, topY + s * 0.14 + sweep * height * 0.3);
    ctx.lineTo(cx, topY + s * 0.015);
    ctx.closePath();
    ctx.fill();
  }

  // Stone minaret-inspired lighthouse tower
  ctx.fillStyle = hexToRgba(palette.shadowGround, 0.96);
  ctx.beginPath();
  ctx.moveTo(cx - s * 0.075, seaY);
  ctx.lineTo(cx - s * 0.036, topY);
  ctx.lineTo(cx + s * 0.036, topY);
  ctx.lineTo(cx + s * 0.075, seaY);
  ctx.closePath();
  ctx.fill();

  // Lantern room glow
  ctx.fillStyle = palette.warmAccent;
  ctx.beginPath();
  ctx.arc(cx, topY, s * 0.032, 0, Math.PI * 2);
  ctx.fill();

  // Rolling stylized ocean waves
  ctx.fillStyle = hexToRgba(palette.horizonWash, 0.78);
  ctx.beginPath();
  ctx.moveTo(0, height);
  for (let x = 0; x <= width; x += width / 28) {
    const y = seaY + Math.sin((x / width) * Math.PI * 4 + timeSec * 1.4) * s * 0.022;
    ctx.lineTo(x, y);
  }
  ctx.lineTo(width, height);
  ctx.closePath();
  ctx.fill();
}

function drawCalligraphyPortal(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const cx = width * 0.5;
  const cy = height * 0.48;
  const s = Math.min(width, height);

  // Concentric rotating geometric Rub-el-Hizb portal rings (zero glyphs)
  const rings = 5;
  for (let i = 0; i < rings; i++) {
    const depth = (i + 1) / rings;
    const outerR = s * (0.09 + depth * 0.28);
    const innerR = outerR * 0.72;
    const rot = timeSec * (i % 2 === 0 ? 0.14 : -0.11) + i * 0.2;
    ctx.strokeStyle = hexToRgba(i === 0 ? palette.warmAccent : palette.keyLight, 0.24 + (1 - depth) * 0.58);
    ctx.lineWidth = Math.max(1.5, s * 0.005 * (1.2 - depth * 0.4));
    drawEightPointStar(ctx, cx, cy, outerR, innerR, rot);
    ctx.stroke();
  }

  // Luminous inner sanctuary disk
  const core = ctx.createRadialGradient(cx, cy, 0, cx, cy, s * 0.12);
  core.addColorStop(0, hexToRgba(palette.warmAccent, 0.85));
  core.addColorStop(0.55, hexToRgba(palette.keyLight, 0.26));
  core.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = core;
  ctx.beginPath();
  ctx.arc(cx, cy, s * 0.12, 0, Math.PI * 2);
  ctx.fill();
}

function drawEducationalDiagram(
  ctx: CanvasRenderingContext2D,
  palette: MoodPalette,
  width: number,
  height: number,
  timeSec: number
): void {
  const cx = width * 0.5;
  const cy = height * 0.48;
  const s = Math.min(width, height);
  const spread = s * 0.22;

  const nodes = [
    { x: cx - spread, y: cy + s * 0.05 },
    { x: cx, y: cy - s * 0.1 },
    { x: cx + spread, y: cy + s * 0.05 },
  ];

  // Golden connecting arcs (text overlays remain strictly in HTML HUD)
  ctx.strokeStyle = hexToRgba(palette.keyLight, 0.72);
  ctx.lineWidth = Math.max(2, s * 0.005);
  ctx.beginPath();
  ctx.moveTo(nodes[0].x, nodes[0].y);
  ctx.quadraticCurveTo(cx - spread * 0.5, cy - s * 0.12, nodes[1].x, nodes[1].y);
  ctx.quadraticCurveTo(cx + spread * 0.5, cy - s * 0.12, nodes[2].x, nodes[2].y);
  ctx.stroke();

  // Animated traveling pulse orb along diagram path
  const u = (timeSec * 0.35) % 1;
  const px = (1 - u) * (1 - u) * nodes[0].x + 2 * (1 - u) * u * nodes[1].x + u * u * nodes[2].x;
  const py = (1 - u) * (1 - u) * nodes[0].y + 2 * (1 - u) * u * nodes[1].y + u * u * nodes[2].y;
  ctx.fillStyle = palette.warmAccent;
  ctx.beginPath();
  ctx.arc(px, py, s * 0.014, 0, Math.PI * 2);
  ctx.fill();

  // Three geometric node medallions
  nodes.forEach((node, idx) => {
    const r = s * (idx === 1 ? 0.072 : 0.058);
    ctx.fillStyle = hexToRgba(palette.shadowGround, 0.85);
    ctx.beginPath();
    ctx.arc(node.x, node.y, r, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = hexToRgba(idx === 1 ? palette.warmAccent : palette.keyLight, 0.9);
    ctx.lineWidth = Math.max(2, s * 0.0045);
    ctx.stroke();

    drawEightPointStar(ctx, node.x, node.y, r * 0.62, r * 0.34, timeSec * 0.25 * (idx === 1 ? -1 : 1));
    ctx.strokeStyle = hexToRgba(palette.warmAccent, 0.65);
    ctx.lineWidth = Math.max(1.2, s * 0.003);
    ctx.stroke();
  });
}

/**
 * Pure procedural Canvas 2D renderer for instantaneous, deterministic 720p live
 * previews in the Desktop Studio UI before loading heavy HDRIs or WebGL assets.
 * Zero Bengali/Arabic text is rendered inside canvas frames.
 */
export function renderSymbolicSceneFrame2D(
  ctx: CanvasRenderingContext2D,
  sceneId: ScenePresetId,
  mood: VisualDnaMood,
  timeSec: number,
  seed: number,
  width: number,
  height: number
): void {
  if (width <= 0 || height <= 0) return;

  const palette = VISUAL_DNA_MOODS[mood] ?? VISUAL_DNA_MOODS.fajr_blue_gold;
  const safeTime = Number.isFinite(timeSec) && timeSec >= 0 ? timeSec : 0;

  ctx.save();
  ctx.clearRect(0, 0, width, height);

  drawBackdrop(ctx, palette, width, height, safeTime);
  drawVolumetricRays(ctx, palette, width, height, safeTime, seed, 5);

  switch (sceneId) {
    case "rehal_book":
      drawRehalBook(ctx, palette, width, height, safeTime);
      break;
    case "mashrabiya_arch":
      drawMashrabiyaArch(ctx, palette, width, height, safeTime);
      break;
    case "hourglass":
      drawHourglass(ctx, palette, width, height, safeTime);
      break;
    case "scale_of_deeds":
      drawScaleOfDeeds(ctx, palette, width, height, safeTime);
      break;
    case "dawn_sky":
      drawDawnHorizon(ctx, palette, width, height, safeTime, seed);
      break;
    case "seed_to_tree":
      drawSeedToTree(ctx, palette, width, height, safeTime, seed);
      break;
    case "oasis":
      drawDesertOasis(ctx, palette, width, height, safeTime);
      break;
    case "storm_lighthouse":
      drawStormLighthouse(ctx, palette, width, height, safeTime, seed);
      break;
    case "calligraphy_portal":
      drawCalligraphyPortal(ctx, palette, width, height, safeTime);
      break;
    case "educational_diagram":
      drawEducationalDiagram(ctx, palette, width, height, safeTime);
      break;
    default: {
      const _exhaustive: never = sceneId;
      void _exhaustive;
      break;
    }
  }

  drawGoldenDust(ctx, palette, width, height, safeTime, seed, 56);
  drawVignette(ctx, palette, width, height);
  ctx.restore();
}
