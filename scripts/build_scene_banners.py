#!/usr/bin/env python3
"""Build 4 cohesive animated 1200x400 WebP observatory banners from source art.

Synthesizes a seamless 48-frame periodic loop (75ms/frame = 3.6s) with:
  - Smart 3:1 crop & Lanczos resize to 1200x400
  - Clean rounded corners (radius=16) + antique-gold inner hairline & corner key-fret ticks
  - Soft breathing lantern/window warm amber-cinnabar glow
  - Subtle horizontal water shimmer micro-ripple along the water band
  - Phase-specific drifting particles (plum petals for dawn/day; stars & warm embers for dusk/night)

Usage:
  python3 scripts/build_scene_banners.py \
    --dawn /path/to/dawn.jpg \
    --day /path/to/day.jpg \
    --dusk /path/to/dusk.jpg \
    --night /path/to/night.jpg \
    --out-dir assets/scenes
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1200, 400
N_FRAMES = 48
DURATION_MS = 75
RADIUS = 16
MAX_BYTES = 400 * 1024

# Subtle antique-gold border colors matching 「往生堂 · 朱金卷轴」
GOLD_RGBA = (230, 201, 143, 128)
GOLD_SOFT_RGBA = (230, 201, 143, 72)
CINNABAR_RGBA = (216, 74, 62, 185)


PHASE_CFG = {
    "dawn": {
        "glow_pos": (0.67, 0.72),
        "glow_color": (255, 198, 130),
        "glow_strength": 0.24,
        "glow_radius": 135,
        "shimmer_strength": 0.045,
        "shimmer_color": (255, 224, 186),
        "water_y": (0.64, 0.96),
        "crop_bias_y": 0.60,
        "particles": "petals",
        "quality": 72,
    },
    "day": {
        "glow_pos": (0.75, 0.76),
        "glow_color": (255, 225, 175),
        "glow_strength": 0.14,
        "glow_radius": 115,
        "shimmer_strength": 0.055,
        "shimmer_color": (255, 248, 226),
        "water_y": (0.64, 0.96),
        "crop_bias_y": 0.72,
        "particles": "petals",
        "quality": 72,
    },
    "dusk": {
        "glow_pos": (0.71, 0.73),
        "glow_color": (255, 152, 88),
        "glow_strength": 0.34,
        "glow_radius": 155,
        "shimmer_strength": 0.065,
        "shimmer_color": (255, 188, 118),
        "water_y": (0.62, 0.96),
        "crop_bias_y": 0.62,
        "particles": "embers",
        "quality": 72,
    },
    "night": {
        "glow_pos": (0.55, 0.68),
        "glow_color": (255, 148, 76),
        "glow_strength": 0.42,
        "glow_radius": 160,
        "shimmer_strength": 0.05,
        "shimmer_color": (235, 198, 146),
        "water_y": (0.63, 0.96),
        "crop_bias_y": 0.56,
        "particles": "night",
        "quality": 72,
    },
}


def smart_crop_resize(img: Image.Image, target_w: int, target_h: int, bias_y: float = 0.55) -> Image.Image:
    """Crop image cleanly to target 3:1 aspect ratio, biasing slightly toward veranda/horizon."""
    img = img.convert("RGB")
    sw, sh = img.size
    target_ratio = target_w / target_h
    src_ratio = sw / sh

    if src_ratio > target_ratio:
        new_w = int(round(sh * target_ratio))
        # Favor keeping right-side pavilion veranda intact
        left = sw - new_w if (sw - new_w) > 0 else 0
        left = int(round(left * 0.65))
        box = (left, 0, left + new_w, sh)
    else:
        new_h = int(round(sw / target_ratio))
        max_top = max(0, sh - new_h)
        top = int(round(max_top * bias_y))
        box = (0, top, sw, top + new_h)

    return img.crop(box).resize((target_w, target_h), Image.Resampling.LANCZOS)


def make_frame_overlay() -> tuple[Image.Image, Image.Image]:
    """Return (rounded_alpha_mask, antique_gold_lacquer_border_overlay) as RGBA/L."""
    # Supersample 2x for crisp anti-aliased corner arcs and hairlines
    scale = 2
    mw, mh = W * scale, H * scale
    mask = Image.new("L", (mw, mh), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, mw - 1, mh - 1), radius=RADIUS * scale, fill=255)
    mask = mask.resize((W, H), Image.Resampling.LANCZOS)

    overlay = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Outer subtle gold rim
    od.rounded_rectangle(
        (1, 1, mw - 2, mh - 2),
        radius=RADIUS * scale,
        outline=(230, 201, 143, 120),
        width=2,
    )
    # Inner delicate hairline
    inset = 6 * scale
    od.rounded_rectangle(
        (inset, inset, mw - 1 - inset, mh - 1 - inset),
        radius=(RADIUS - 4) * scale,
        outline=(230, 201, 143, 62),
        width=2,
    )

    # Tiny four-corner antique-gold key-fret ticks + cinnabar diamonds
    tl_x, tl_y = 6 * scale, 6 * scale
    tr_x, tr_y = mw - 1 - 6 * scale, 6 * scale
    bl_x, bl_y = 6 * scale, mh - 1 - 6 * scale
    br_x, br_y = mw - 1 - 6 * scale, mh - 1 - 6 * scale
    tick = 24 * scale
    c_gold = (230, 201, 143, 175)
    c_red = (216, 74, 62, 200)
    lw = 3

    # TL
    od.line([(tl_x, tl_y + tick), (tl_x, tl_y + 10), (tl_x + 10, tl_y), (tl_x + tick, tl_y)], fill=c_gold, width=lw)
    # TR
    od.line([(tr_x, tr_y + tick), (tr_x, tr_y + 10), (tr_x - 10, tr_y), (tr_x - tick, tr_y)], fill=c_gold, width=lw)
    # BL
    od.line([(bl_x, bl_y - tick), (bl_x, bl_y - 10), (bl_x + 10, bl_y), (bl_x + tick, bl_y)], fill=c_gold, width=lw)
    # BR
    od.line([(br_x, br_y - tick), (br_x, br_y - 10), (br_x - 10, br_y), (br_x - tick, br_y)], fill=c_gold, width=lw)

    d = 4 * scale
    for cx, cy in (
        (tl_x + 9 * scale, tl_y + 9 * scale),
        (tr_x - 9 * scale, tr_y + 9 * scale),
        (bl_x + 9 * scale, bl_y - 9 * scale),
        (br_x - 9 * scale, br_y - 9 * scale),
    ):
        od.polygon([(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)], fill=c_red)

    overlay = overlay.resize((W, H), Image.Resampling.LANCZOS)
    return mask, overlay


def detect_lantern_hotspot(arr: np.ndarray, default_pos: tuple[float, float]) -> tuple[float, float]:
    """Refine lantern glow center to the brightest warm pixel in the right-veranda region."""
    # Keep lantern glow anchored near the configured lantern center (gentle local snap)
    cx0, cy0 = int(default_pos[0] * W), int(default_pos[1] * H)
    rad = 70
    x0, x1 = max(0, cx0 - rad), min(W, cx0 + rad)
    y0, y1 = max(0, cy0 - rad), min(H, cy0 + rad)
    roi = arr[y0:y1, x0:x1]
    warmth = roi[:, :, 0] * 0.58 + roi[:, :, 1] * 0.34 - roi[:, :, 2] * 0.30
    idx = np.argmax(warmth)
    peak_val = float(warmth.flat[idx])
    if peak_val < 110:
        return float(cx0), float(cy0)
    py, px = divmod(int(idx), roi.shape[1])
    return 0.7 * (x0 + px) + 0.3 * cx0, 0.7 * (y0 + py) + 0.3 * cy0


def make_radial_glow(cx: float, cy: float, radius: float) -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist2 = (xx - cx) ** 2 + (yy - cy) ** 2
    g = np.exp(-dist2 / (2.0 * (radius * 0.42) ** 2))
    g_soft = np.exp(-dist2 / (2.0 * (radius * 0.88) ** 2))
    return (0.65 * g + 0.35 * g_soft).astype(np.float32)


def seed_particles(phase: str, mode: str) -> list[dict]:
    rng = np.random.default_rng(abs(hash(phase)) % (2**32 - 1))
    particles = []
    if mode == "petals":
        for _ in range(18):
            particles.append({
                "kind": "petal",
                "x0": float(rng.uniform(0.08 * W, 0.96 * W)),
                "y0": float(rng.uniform(0.05 * H, 0.88 * H)),
                "amp_x": float(rng.uniform(18, 44)),
                "amp_y": float(rng.uniform(10, 26)),
                "cycles": int(rng.choice([1, 1, 2])),
                "phase": float(rng.uniform(0, 2 * math.pi)),
                "size": float(rng.uniform(2.2, 4.4)),
                "alpha": float(rng.uniform(0.45, 0.82)),
                "rot0": float(rng.uniform(0, 360)),
            })
    elif mode == "embers":
        for _ in range(26):
            particles.append({
                "kind": "ember",
                "x0": float(rng.uniform(0.06 * W, 0.92 * W)),
                "y0": float(rng.uniform(0.32 * H, 0.92 * H)),
                "drift_y": float(rng.uniform(22, 54)),
                "sway_x": float(rng.uniform(8, 22)),
                "cycles": int(rng.choice([1, 2])),
                "phase": float(rng.uniform(0, 2 * math.pi)),
                "size": float(rng.uniform(1.4, 3.0)),
                "warm": float(rng.uniform(0.0, 1.0)),
            })
    else:  # night: twinkling stars + floating red-gold embers
        for _ in range(34):
            particles.append({
                "kind": "star",
                "x0": float(rng.uniform(0.03 * W, 0.72 * W)),
                "y0": float(rng.uniform(0.04 * H, 0.50 * H)),
                "cycles": int(rng.choice([1, 2])),
                "phase": float(rng.uniform(0, 2 * math.pi)),
                "size": float(rng.uniform(1.5, 3.6)),
            })
        for _ in range(24):
            particles.append({
                "kind": "ember",
                "x0": float(rng.uniform(0.18 * W, 0.94 * W)),
                "y0": float(rng.uniform(0.36 * H, 0.94 * H)),
                "drift_y": float(rng.uniform(20, 50)),
                "sway_x": float(rng.uniform(8, 22)),
                "cycles": int(rng.choice([1, 2])),
                "phase": float(rng.uniform(0, 2 * math.pi)),
                "size": float(rng.uniform(1.4, 3.2)),
                "warm": float(rng.uniform(0.0, 1.0)),
            })
    return particles


def render_banner(src_path: Path, out_path: Path, phase: str, mask: Image.Image, border_overlay: Image.Image) -> None:
    cfg = PHASE_CFG[phase]
    base_img = smart_crop_resize(Image.open(src_path), W, H, bias_y=cfg["crop_bias_y"])
    base_arr = np.asarray(base_img, dtype=np.float32)

    gx, gy = detect_lantern_hotspot(base_arr, cfg["glow_pos"])
    glow_field = make_radial_glow(gx, gy, cfg["glow_radius"])
    glow_col = np.array(cfg["glow_color"], dtype=np.float32)
    shimmer_col = np.array(cfg["shimmer_color"], dtype=np.float32)

    # Precompute water band mask (left two-thirds mostly, fading smoothly toward pavilion)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    wy0, wy1 = cfg["water_y"][0] * H, cfg["water_y"][1] * H
    water_y_mask = np.clip((yy - wy0) / 18.0, 0, 1) * np.clip((wy1 - yy) / 18.0, 0, 1)
    water_x_mask = np.clip((0.76 * W - xx) / (0.16 * W), 0, 1)
    water_mask = (water_y_mask * water_x_mask).astype(np.float32)

    particles = seed_particles(phase, cfg["particles"])
    frames: list[Image.Image] = []

    for fi in range(N_FRAMES):
        t = 2.0 * math.pi * fi / N_FRAMES
        arr = base_arr.copy()

        # 1. Breathing warm lantern glow (quantized softly for clean WebP inter-frame compression)
        breath = 0.55 + 0.45 * math.sin(t)
        pulse = 0.88 + 0.12 * math.sin(2.0 * t + 0.7)
        g_amp = round(cfg["glow_strength"] * breath * pulse, 2)
        glow_delta = glow_field[:, :, None] * glow_col[None, None, :] * g_amp
        glow_delta[glow_field < 0.04] = 0.0
        arr += glow_delta

        # 2. Gentle periodic water shimmer ribbons (localized peaks only so background compresses cleanly)
        wave = (
            np.sin(yy * 0.30 + t * 2.0 + xx * 0.014)
            * np.sin(xx * 0.024 - t)
        )
        shimmer = np.where(wave > 0.55, (wave - 0.55) / 0.45, 0.0) * water_mask * cfg["shimmer_strength"] * 1.45
        arr += shimmer[:, :, None] * shimmer_col[None, None, :]

        frame_rgb = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")

        # 3. Phase-specific drifting overlay layer
        fx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fx)
        for p in particles:
            ang = t * p["cycles"] + p["phase"]
            if p["kind"] == "petal":
                px = p["x0"] + p["amp_x"] * math.sin(ang)
                py = p["y0"] + p["amp_y"] * (0.5 - 0.5 * math.cos(ang))
                alpha = int(255 * p["alpha"] * (0.65 + 0.35 * math.sin(ang)))
                rx = p["size"] * 1.35
                ry = p["size"] * 0.75
                fd.ellipse((px - rx, py - ry, px + rx, py + ry), fill=(216, 74, 62, alpha))
                fd.ellipse((px - rx * 0.5, py - ry * 0.5, px + rx * 0.5, py + ry * 0.5), fill=(246, 152, 134, int(alpha * 0.7)))
            elif p["kind"] == "star":
                twinkle = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(ang)) ** 2
                s = p["size"] * (0.7 + 0.5 * twinkle)
                a = int(225 * twinkle)
                cx, cy = p["x0"], p["y0"]
                fd.line([(cx - s * 1.8, cy), (cx + s * 1.8, cy)], fill=(252, 232, 182, a), width=1)
                fd.line([(cx, cy - s * 1.8), (cx, cy + s * 1.8)], fill=(252, 232, 182, a), width=1)
                fd.ellipse((cx - 1.2, cy - 1.2, cx + 1.2, cy + 1.2), fill=(255, 248, 224, a))
            else:  # ember
                u = (fi / N_FRAMES + p["phase"] / (2.0 * math.pi)) % 1.0
                fade = math.sin(u * math.pi) ** 1.4
                px = p["x0"] + p["sway_x"] * math.sin(ang)
                py = p["y0"] - p["drift_y"] * u
                r = p["size"]
                if p["warm"] > 0.45:
                    col_core = (255, 222, 156, int(235 * fade))
                    col_halo = (240, 109, 90, int(110 * fade))
                else:
                    col_core = (255, 138, 102, int(220 * fade))
                    col_halo = (216, 74, 62, int(105 * fade))
                hr = r * 2.6
                fd.ellipse((px - hr, py - hr, px + hr, py + hr), fill=col_halo)
                fd.ellipse((px - r, py - r, px + r, py + r), fill=col_core)

        fx_soft = fx.filter(ImageFilter.GaussianBlur(radius=0.55))
        composed = Image.alpha_composite(frame_rgb, fx_soft)
        composed = Image.alpha_composite(composed, border_overlay)
        composed.putalpha(mask)
        frames.append(composed)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Try quality levels down to 48 to stay cleanly under MAX_BYTES (400 KB)
    quality = cfg["quality"]
    while quality >= 48:
        # Save with explicit WebP animation optimization (keep static watercolor pixels unchanged)
        frames[0].save(
            out_path,
            format="WEBP",
            save_all=True,
            append_images=frames[1:],
            duration=DURATION_MS,
            loop=0,
            quality=quality,
            method=2,
            minimize_size=True,
            lossless=False,
        )
        size = out_path.stat().st_size
        if size <= MAX_BYTES:
            print(f"[{phase}] saved {out_path} ({W}x{H}, {N_FRAMES} frames, q={quality}, {size // 1024} KB)")
            return
        quality -= 6

    size = out_path.stat().st_size
    print(f"[{phase}] WARNING {out_path} ({size // 1024} KB) exceeded target {MAX_BYTES // 1024} KB")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 4 animated observatory WebP banners")
    parser.add_argument("--dawn", type=Path, required=True)
    parser.add_argument("--day", type=Path, required=True)
    parser.add_argument("--dusk", type=Path, required=True)
    parser.add_argument("--night", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=Path("assets/scenes"))
    args = parser.parse_args()

    mask, border_overlay = make_frame_overlay()
    for phase, src in (
        ("dawn", args.dawn),
        ("day", args.day),
        ("dusk", args.dusk),
        ("night", args.night),
    ):
        render_banner(src, args.out_dir / f"banner-{phase}.webp", phase, mask, border_overlay)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
