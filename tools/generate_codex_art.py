#!/usr/bin/env python3
"""Procedural Ancient Hieroglyphic Codex & Dark-Roguelike UI Icon Generator.

Produces 21 deterministic, museum-grade PNG assets:
  - assets/codex/ (4 pages, 1280x720 RGB, zero baked text):
      page_1_caida.png, page_2_hombre_vacio.png,
      page_3_errantes.png, page_4_pacto.png
  - assets/ui/ (17 icons, 256x256 RGBA transparent):
      portrait_{nilo,sera,bram}.png
      ult_{nilo,sera,bram}.png
      wpn_{pistola_chispa,escopeta_cobre,rifle_runico,baculo_brasas,
           ballesta_doble,canon_eco,revolver_vacio}.png
      icon_{hp,shield,coin,shard}.png

Uses PyCairo for sub-pixel anti-aliased Bezier vector illustration, tapered
calligraphic ink strokes, carved woodcut cross-hatching, and beveled metallic
shading, fused with NumPy/SciPy/PIL organic aged vellum, foxing, linen fibers,
water-tide rings, burnt deckle edges, paper-tooth ink bleed, and soft bloom.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Callable, Sequence

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parent.parent
CODEX_DIR = ROOT / "assets" / "codex"
UI_DIR = ROOT / "assets" / "ui"

CODEX_W, CODEX_H = 1280, 720
ICON_S = 256

# ---------------------------------------------------------------------------
# Color Palette (historical manuscript + dark-roguelike bronze/obsidian)
# ---------------------------------------------------------------------------
INK_DARK = (0.095, 0.06, 0.04)         # #180F0A deep iron-gall obsidian ink
INK_SEPIA = (0.20, 0.125, 0.072)       # #332012 aged sepia ink
INK_UMBER = (0.33, 0.21, 0.12)         # #54361F secondary hatching / wash
INK_IVORY = (0.94, 0.88, 0.75)         # #F0E0BF incised highlight / ivory

PIG_INDIGO = (0.13, 0.16, 0.24)        # #21293D slate-indigo cavern wash
PIG_INDIGO_DEEP = (0.065, 0.075, 0.13) # #101321 deep shadow
PIG_TEAL = (0.18, 0.36, 0.35)          # #2E5C59 oxidized verdigris
PIG_TEAL_BRIGHT = (0.34, 0.78, 0.76)   # #57C7C2 arcane rune cyan-teal
PIG_CRIMSON = (0.48, 0.11, 0.11)       # #7A1C1C cinnabar-crimson
PIG_CRIMSON_GLOW = (0.88, 0.22, 0.20)  # #E03833 vivid blood highlight
PIG_OCHRE = (0.66, 0.46, 0.18)         # #A8752E weathered raincoat ochre
PIG_OCHRE_LIGHT = (0.88, 0.67, 0.30)   # #E0AB4D sunlit ochre
PIG_VIOLET = (0.47, 0.31, 0.66)        # #784FA8 deep memory-violet
PIG_VIOLET_PALE = (0.80, 0.67, 0.98)   # #CCABFA pale void-core violet
PIG_COPPER = (0.72, 0.38, 0.20)        # #B86133 hammered copper
PIG_COPPER_LIGHT = (0.93, 0.61, 0.35)  # #ED9C59 burnished copper

GOLD_DARK = (0.44, 0.30, 0.10)         # #704D1A antique bronze shadow
GOLD_MID = (0.82, 0.64, 0.26)          # #D1A342 gilded gold leaf
GOLD_LIGHT = (0.98, 0.88, 0.57)        # #FAE091 bright specular gold


# ---------------------------------------------------------------------------
# Cairo <-> NumPy conversions
# ---------------------------------------------------------------------------
def new_cairo_surface(w: int, h: int) -> tuple[cairo.ImageSurface, cairo.Context]:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    return surf, ctx


def surface_to_rgba(surf: cairo.ImageSurface) -> np.ndarray:
    """Convert Cairo pre-multiplied BGRA ARGB32 surface to float32 RGBA [0..1]."""
    w, h = surf.get_width(), surf.get_height()
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((h, w, 4)).copy()
    b = buf[:, :, 0].astype(np.float32) / 255.0
    g = buf[:, :, 1].astype(np.float32) / 255.0
    r = buf[:, :, 2].astype(np.float32) / 255.0
    a = buf[:, :, 3].astype(np.float32) / 255.0
    mask = a > 1e-5
    r[mask] = np.clip(r[mask] / a[mask], 0.0, 1.0)
    g[mask] = np.clip(g[mask] / a[mask], 0.0, 1.0)
    b[mask] = np.clip(b[mask] / a[mask], 0.0, 1.0)
    return np.stack([r, g, b, a], axis=-1)


def alpha_over(dst_rgba: np.ndarray, src_rgba: np.ndarray) -> np.ndarray:
    """Standard Porter-Duff SrcOver compositing on float32 RGBA [0..1]."""
    sa = src_rgba[:, :, 3:4]
    da = dst_rgba[:, :, 3:4]
    out_a = sa + da * (1.0 - sa)
    out_rgb = src_rgba[:, :, :3] * sa + dst_rgba[:, :, :3] * da * (1.0 - sa)
    safe_a = np.where(out_a > 1e-5, out_a, 1.0)
    out_rgb = np.where(out_a > 1e-5, out_rgb / safe_a, 0.0)
    return np.concatenate([np.clip(out_rgb, 0.0, 1.0), np.clip(out_a, 0.0, 1.0)], axis=-1)


def rgba_to_pil(arr: np.ndarray, mode: str = "RGBA") -> Image.Image:
    u8 = np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8)
    if mode == "RGB":
        return Image.fromarray(u8[:, :, :3], mode="RGB")
    return Image.fromarray(u8, mode="RGBA")


def add_layer_bloom(
    layer_rgba: np.ndarray, sigma: float = 8.0, strength: float = 0.65,
    tint: tuple[float, float, float] | None = None,
) -> np.ndarray:
    """Soft bloom halo around a glowing layer."""
    rgb = layer_rgba[:, :, :3] * layer_rgba[:, :, 3:4]
    a = layer_rgba[:, :, 3]
    out_r = gaussian_filter(rgb[:, :, 0], sigma=sigma)
    out_g = gaussian_filter(rgb[:, :, 1], sigma=sigma)
    out_b = gaussian_filter(rgb[:, :, 2], sigma=sigma)
    out_a = gaussian_filter(a, sigma=sigma)
    if tint is not None:
        out_r = out_a * tint[0]
        out_g = out_a * tint[1]
        out_b = out_a * tint[2]
    halo = np.stack([out_r, out_g, out_b, out_a], axis=-1)
    if tint is None:
        ha = halo[:, :, 3:4]
        safe = np.where(ha > 1e-5, ha, 1.0)
        halo[:, :, :3] = np.clip(halo[:, :, :3] / safe, 0.0, 1.0)
    halo[:, :, 3] = np.clip(out_a * strength, 0.0, 1.0)
    return halo


# ---------------------------------------------------------------------------
# Multi-octave organic noise (NumPy + SciPy)
# ---------------------------------------------------------------------------
def fbm_noise(h: int, w: int, seed: int, sigmas: Sequence[tuple[float, float]]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    total = 0.0
    for sigma, weight in sigmas:
        raw = rng.standard_normal((h, w)).astype(np.float32)
        layer = gaussian_filter(raw, sigma=sigma, mode="reflect")
        std = float(layer.std()) + 1e-6
        acc += (layer / std) * weight
        total += weight
    acc /= max(total, 1e-6)
    return (acc - acc.min()) / (acc.max() - acc.min() + 1e-6)


def build_parchment_canvas(
    w: int, h: int, seed: int,
    base_rgb: tuple[float, float, float] = (0.85, 0.77, 0.61),
    edge_rgb: tuple[float, float, float] = (0.19, 0.12, 0.08),
    darkness: float = 0.0,
    spine_shadow: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    macro = fbm_noise(h, w, seed + 1, [(95.0, 1.0), (42.0, 0.65), (18.0, 0.40)])
    mid = fbm_noise(h, w, seed + 11, [(7.5, 0.7), (2.8, 0.5)])
    fine = fbm_noise(h, w, seed + 23, [(0.9, 0.6), (0.35, 0.4)])

    raw_h = rng.standard_normal((h, w)).astype(np.float32)
    raw_v = rng.standard_normal((h, w)).astype(np.float32)
    fibers_h = gaussian_filter(raw_h, sigma=(0.45, 9.5), mode="reflect")
    fibers_v = gaussian_filter(raw_v, sigma=(7.5, 0.5), mode="reflect")
    fibers = np.clip(
        0.5 + 0.085 * (fibers_h / (fibers_h.std() + 1e-6)) + 0.05 * (fibers_v / (fibers_v.std() + 1e-6)),
        0.0, 1.0,
    )

    b = np.array(base_rgb, dtype=np.float32) * (1.0 - darkness)
    mottle = 0.87 + 0.19 * macro + 0.06 * (mid - 0.5) + 0.045 * (fibers - 0.5) + 0.03 * (fine - 0.5)
    rgb = np.clip(b[None, None, :] * mottle[:, :, None], 0.0, 1.0)

    sepia_patch = np.clip((macro - 0.50) * 1.9, 0.0, 1.0) ** 1.4
    sepia_col = np.array([0.52, 0.36, 0.21], dtype=np.float32) * (1.0 - 0.6 * darkness)
    rgb = rgb * (1.0 - sepia_patch[:, :, None] * 0.28) + sepia_col[None, None, :] * (sepia_patch[:, :, None] * 0.28)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for _ in range(3):
        cx = rng.uniform(0.08 * w, 0.92 * w)
        cy = rng.uniform(0.08 * h, 0.92 * h)
        rad = rng.uniform(85.0, 230.0)
        warp = (fbm_noise(h, w, int(rng.integers(0, 99999)), [(28.0, 1.0)]) - 0.5) * 48.0
        dist = np.hypot(xx - cx, yy - cy) + warp
        ring = np.exp(-((dist - rad) / 4.5) ** 2) * rng.uniform(0.06, 0.13)
        fill = (dist < rad).astype(np.float32) * 0.025
        tide = np.clip(ring + fill, 0.0, 0.22)
        tide_col = np.array([0.38, 0.25, 0.13], dtype=np.float32)
        rgb = rgb * (1.0 - tide[:, :, None]) + tide_col[None, None, :] * tide[:, :, None]

    fox = np.zeros((h, w), dtype=np.float32)
    for _ in range(200):
        if rng.random() < 0.64:
            edge = rng.integers(0, 4)
            if edge == 0:
                fx, fy = rng.uniform(0, w), rng.uniform(0, 0.20 * h)
            elif edge == 1:
                fx, fy = rng.uniform(0, w), rng.uniform(0.80 * h, h)
            elif edge == 2:
                fx, fy = rng.uniform(0, 0.16 * w), rng.uniform(0, h)
            else:
                fx, fy = rng.uniform(0.84 * w, w), rng.uniform(0, h)
        else:
            fx, fy = rng.uniform(0, w), rng.uniform(0, h)
        fr = rng.uniform(1.0, 6.2)
        amp = rng.uniform(0.06, 0.28)
        x0, x1 = max(0, int(fx - 3 * fr)), min(w, int(fx + 3 * fr) + 1)
        y0, y1 = max(0, int(fy - 3 * fr)), min(h, int(fy + 3 * fr) + 1)
        sub_y, sub_x = np.mgrid[y0:y1, x0:x1]
        d2 = (sub_x - fx) ** 2 + (sub_y - fy) ** 2
        fox[y0:y1, x0:x1] = np.maximum(fox[y0:y1, x0:x1], amp * np.exp(-d2 / (2.0 * fr * fr)))
    fox_col = np.array([0.36, 0.20, 0.09], dtype=np.float32)
    rgb = rgb * (1.0 - fox[:, :, None] * 0.65) + fox_col[None, None, :] * (fox[:, :, None] * 0.65)

    fold_h = np.exp(-((yy - h * 0.50 + 6.0 * (macro - 0.5)) / 5.5) ** 2) * 0.045
    fold_hi = np.exp(-((yy - h * 0.50 - 4.0 + 6.0 * (macro - 0.5)) / 3.0) ** 2) * 0.025
    rgb = np.clip(rgb * (1.0 - fold_h[:, :, None]) + fold_hi[:, :, None], 0.0, 1.0)

    nx = (xx / w - 0.5) * 2.0
    ny = (yy / h - 0.5) * 2.0
    edge_warp = (fbm_noise(h, w, seed + 77, [(22.0, 1.0), (8.0, 0.45)]) - 0.5) * 0.14
    d_edge = np.maximum(np.abs(nx), np.abs(ny)) + edge_warp
    rad_vig = np.hypot(nx * 0.85, ny * 0.92) + edge_warp * 0.7
    vig = np.clip((np.maximum(d_edge * 0.92, rad_vig) - 0.54) / 0.58, 0.0, 1.0) ** 1.55
    burn = np.clip((d_edge - 0.86) / 0.17, 0.0, 1.0) ** 1.8

    ec = np.array(edge_rgb, dtype=np.float32)
    burn_col = np.array([0.075, 0.042, 0.025], dtype=np.float32)
    rgb = rgb * (1.0 - vig[:, :, None] * 0.74) + ec[None, None, :] * (vig[:, :, None] * 0.74)
    rgb = rgb * (1.0 - burn[:, :, None] * 0.80) + burn_col[None, None, :] * (burn[:, :, None] * 0.80)

    if spine_shadow:
        gutter = np.exp(-((xx / 52.0) ** 1.8)) * 0.42
        gutter_ridge = np.exp(-(((xx - 16.0) / 7.0) ** 2)) * 0.12
        rgb = rgb * (1.0 - gutter[:, :, None]) + gutter_ridge[:, :, None] * np.array([0.28, 0.20, 0.12])

    tooth = np.clip(0.84 + 0.24 * fine + 0.06 * (fibers - 0.5), 0.72, 1.06)
    return np.clip(rgb, 0.0, 1.0), tooth


# ---------------------------------------------------------------------------
# Hand-inked calligraphic drawing helpers (PyCairo)
# ---------------------------------------------------------------------------
def jitter_polyline(
    pts: Sequence[tuple[float, float]], rng: np.random.Generator,
    amp: float = 0.85, step: float = 12.0, closed: bool = False,
) -> list[tuple[float, float]]:
    if len(pts) < 2:
        return list(pts)
    out: list[tuple[float, float]] = []
    count = len(pts) if closed else len(pts) - 1
    for i in range(count):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            continue
        nx, ny = -dy / dist, dx / dist
        segs = max(1, int(dist / step))
        for s in range(segs):
            t = s / segs
            px, py = x0 + dx * t, y0 + dy * t
            off = 0.0 if ((not closed) and i == 0 and s == 0) else float(rng.uniform(-amp, amp))
            out.append((px + nx * off, py + ny * off))
    if not closed:
        out.append(pts[-1])
    return out


def stroke_ink_polyline(
    ctx: cairo.Context, pts: Sequence[tuple[float, float]],
    width: float = 2.6, color: tuple[float, float, float] = INK_DARK,
    alpha: float = 0.94, closed: bool = False, rng: np.random.Generator | None = None,
    amp: float = 0.65, incise_highlight: bool = False,
) -> None:
    if rng is not None:
        pts = jitter_polyline(pts, rng, amp=amp, closed=closed)
    if len(pts) < 2:
        return
    if incise_highlight:
        ctx.save()
        ctx.translate(1.1, 1.1)
        ctx.set_source_rgba(*INK_IVORY, alpha * 0.24)
        ctx.set_line_width(width * 0.95)
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        if closed:
            ctx.close_path()
        ctx.stroke()
        ctx.restore()

    ctx.set_source_rgba(*color, alpha)
    ctx.set_line_width(width)
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    if closed:
        ctx.close_path()
    ctx.stroke()


def stroke_tapered_curve(
    ctx: cairo.Context, pts: Sequence[tuple[float, float]],
    w_start: float, w_mid: float, w_end: float,
    color: tuple[float, float, float] = INK_DARK, alpha: float = 0.95,
) -> None:
    if len(pts) < 2:
        return
    n = len(pts)
    left, right = [], []
    for i, (px, py) in enumerate(pts):
        t = i / max(1, n - 1)
        if t < 0.5:
            hw = 0.5 * (w_start + (w_mid - w_start) * math.sin(t * math.pi))
        else:
            hw = 0.5 * (w_mid + (w_end - w_mid) * (1.0 - math.cos((t - 0.5) * math.pi)))
        if i == 0:
            tx, ty = pts[1][0] - px, pts[1][1] - py
        elif i == n - 1:
            tx, ty = px - pts[-2][0], py - pts[-2][1]
        else:
            tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        ln = math.hypot(tx, ty) + 1e-6
        nx, ny = -ty / ln, tx / ln
        left.append((px + nx * hw, py + ny * hw))
        right.append((px - nx * hw, py - ny * hw))
    ctx.set_source_rgba(*color, alpha)
    ctx.move_to(*left[0])
    for p in left[1:]:
        ctx.line_to(*p)
    for p in reversed(right):
        ctx.line_to(*p)
    ctx.close_path()
    ctx.fill()


def cubic_pts(
    p0: tuple[float, float], p1: tuple[float, float],
    p2: tuple[float, float], p3: tuple[float, float], n: int = 28,
) -> list[tuple[float, float]]:
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1.0 - t
        out.append((
            u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
        ))
    return out


def hatch_box_clipped(
    ctx: cairo.Context, bbox: tuple[float, float, float, float],
    spacing: float = 6.5, angle_deg: float = -42.0,
    width: float = 0.95, color: tuple[float, float, float] = INK_SEPIA,
    alpha: float = 0.42, cross: bool = False,
) -> None:
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    diag = math.hypot(x1 - x0, y1 - y0) * 0.68
    angles = [angle_deg, angle_deg + 84.0] if cross else [angle_deg]
    ctx.save()
    ctx.set_source_rgba(*color, alpha)
    ctx.set_line_width(width)
    for ang in angles:
        rad = math.radians(ang)
        dx, dy = math.cos(rad), math.sin(rad)
        nx, ny = -dy, dx
        d = -diag
        while d <= diag:
            ox, oy = cx + nx * d, cy + ny * d
            ctx.move_to(ox - dx * diag, oy - dy * diag)
            ctx.line_to(ox + dx * diag, oy + dy * diag)
            d += spacing
    ctx.stroke()
    ctx.restore()


def gold_linear_pattern(x0: float, y0: float, x1: float, y1: float, alpha: float = 1.0) -> cairo.LinearGradient:
    g = cairo.LinearGradient(x0, y0, x1, y1)
    g.add_color_stop_rgba(0.00, *GOLD_DARK, alpha)
    g.add_color_stop_rgba(0.28, *GOLD_MID, alpha)
    g.add_color_stop_rgba(0.50, *GOLD_LIGHT, alpha)
    g.add_color_stop_rgba(0.74, *GOLD_MID, alpha)
    g.add_color_stop_rgba(1.00, *GOLD_DARK, alpha)
    return g


def draw_star_diamond(
    ctx: cairo.Context, cx: float, cy: float, r_outer: float, r_inner: float | None = None,
    points: int = 4, angle: float = 0.0, fill_rgba=None, stroke_rgba=None, lw: float = 1.3,
) -> None:
    if r_inner is None:
        r_inner = r_outer * 0.28
    ctx.new_path()
    for i in range(points * 2):
        r = r_outer if i % 2 == 0 else r_inner
        a = angle + i * math.pi / points - math.pi * 0.5
        px, py = cx + math.cos(a) * r, cy + math.sin(a) * r
        if i == 0:
            ctx.move_to(px, py)
        else:
            ctx.line_to(px, py)
    ctx.close_path()
    if fill_rgba is not None:
        if isinstance(fill_rgba, cairo.Pattern):
            ctx.set_source(fill_rgba)
        else:
            ctx.set_source_rgba(*fill_rgba)
        ctx.fill_preserve() if stroke_rgba is not None else ctx.fill()
    if stroke_rgba is not None:
        ctx.set_source_rgba(*stroke_rgba)
        ctx.set_line_width(lw)
        ctx.stroke()


def draw_ink_splatter(
    ctx: cairo.Context, rng: np.random.Generator,
    cx: float, cy: float, radius: float, count: int = 24,
    color: tuple[float, float, float] = INK_DARK, max_r: float = 2.4, alpha: float = 0.55,
) -> None:
    for _ in range(count):
        ang = rng.uniform(0.0, math.tau)
        d = radius * (rng.random() ** 0.72)
        px, py = cx + math.cos(ang) * d, cy + math.sin(ang) * d
        rr = rng.uniform(0.45, max_r)
        ctx.set_source_rgba(*color, alpha * rng.uniform(0.35, 1.0))
        ctx.arc(px, py, rr, 0, math.tau)
        ctx.fill()


# ---------------------------------------------------------------------------
# Ancient Pictographic Hieroglyph Library (ZERO text/letters!)
# ---------------------------------------------------------------------------
def draw_glyph(
    ctx: cairo.Context, kind: int, cx: float, cy: float, s: float,
    color: tuple[float, float, float] = INK_SEPIA, alpha: float = 0.88,
    accent: tuple[float, float, float] | None = None,
) -> None:
    ctx.save()
    ctx.translate(cx, cy)
    ctx.set_line_width(max(1.1, s * 0.085))
    ctx.set_source_rgba(*color, alpha)
    r = s * 0.42
    k = kind % 12

    if k == 0:  # All-seeing eye
        ctx.move_to(-r * 1.15, 0)
        ctx.curve_to(-r * 0.55, -r * 0.78, r * 0.55, -r * 0.78, r * 1.15, 0)
        ctx.curve_to(r * 0.55, r * 0.78, -r * 0.55, r * 0.78, -r * 1.15, 0)
        ctx.stroke()
        ctx.arc(0, 0, r * 0.36, 0, math.tau)
        ctx.stroke()
        if accent:
            ctx.set_source_rgba(*accent, alpha)
        ctx.arc(0, 0, r * 0.16, 0, math.tau)
        ctx.fill()
    elif k == 1:  # Crescent & star
        ctx.arc(0, 0, r * 0.88, math.radians(-115), math.radians(115))
        ctx.arc_negative(r * 0.30, 0, r * 0.68, math.radians(102), math.radians(-102))
        ctx.close_path()
        if accent:
            ctx.set_source_rgba(*accent, alpha * 0.88)
            ctx.fill_preserve()
            ctx.set_source_rgba(*color, alpha)
        ctx.stroke()
        draw_star_diamond(ctx, r * 0.52, -r * 0.05, r * 0.25, r * 0.09, fill_rgba=(*(accent or color), alpha))
    elif k == 2:  # Stepped temple chevron
        for j, frac in enumerate((0.95, 0.56, 0.22)):
            yy = r * 0.65 - j * r * 0.52
            ctx.move_to(-r * frac, yy)
            ctx.line_to(0, yy - r * 0.38)
            ctx.line_to(r * frac, yy)
        ctx.stroke()
        ctx.move_to(-r * 0.95, r * 0.82)
        ctx.line_to(r * 0.95, r * 0.82)
        ctx.stroke()
    elif k == 3:  # Sacred diamond compass
        ctx.move_to(0, -r); ctx.line_to(r * 0.85, 0); ctx.line_to(0, r); ctx.line_to(-r * 0.85, 0); ctx.close_path(); ctx.stroke()
        ctx.move_to(0, -r * 0.52); ctx.line_to(r * 0.42, 0); ctx.line_to(0, r * 0.52); ctx.line_to(-r * 0.42, 0); ctx.close_path()
        if accent:
            ctx.set_source_rgba(*accent, alpha * 0.7)
            ctx.fill_preserve()
            ctx.set_source_rgba(*color, alpha)
        ctx.stroke()
        ctx.arc(0, 0, r * 0.11, 0, math.tau); ctx.fill()
    elif k == 4:  # Twin abyssal waves
        for wy in (-r * 0.32, r * 0.22):
            ctx.move_to(-r * 1.05, wy)
            ctx.curve_to(-r * 0.55, wy - r * 0.48, -r * 0.1, wy + r * 0.48, 0, wy)
            ctx.curve_to(r * 0.15, wy - r * 0.48, r * 0.55, wy + r * 0.48, r * 1.05, wy)
            ctx.stroke()
    elif k == 5:  # Sun disc
        ctx.arc(0, 0, r * 0.44, 0, math.tau)
        if accent:
            ctx.set_source_rgba(*accent, alpha * 0.85)
            ctx.fill_preserve()
            ctx.set_source_rgba(*color, alpha)
        ctx.stroke()
        for i in range(8):
            a = i * math.tau / 8.0
            ctx.move_to(math.cos(a) * r * 0.62, math.sin(a) * r * 0.62)
            ctx.line_to(math.cos(a) * r * 1.02, math.sin(a) * r * 1.02)
        ctx.stroke()
    elif k == 6:  # Hourglass
        ctx.move_to(-r * 0.68, -r * 0.85); ctx.line_to(r * 0.68, -r * 0.85)
        ctx.line_to(-r * 0.68, r * 0.85); ctx.line_to(r * 0.68, r * 0.85); ctx.close_path(); ctx.stroke()
        if accent:
            ctx.set_source_rgba(*accent, alpha * 0.78)
        ctx.move_to(-r * 0.32, r * 0.72); ctx.line_to(0, r * 0.25); ctx.line_to(r * 0.32, r * 0.72); ctx.close_path(); ctx.fill()
    elif k == 7:  # Pillar-ankh key
        ctx.arc(0, -r * 0.42, r * 0.36, 0, math.tau); ctx.stroke()
        ctx.move_to(0, -r * 0.06); ctx.line_to(0, r * 0.92)
        ctx.move_to(-r * 0.56, r * 0.18); ctx.line_to(r * 0.56, r * 0.18); ctx.stroke()
        if accent:
            ctx.set_source_rgba(*accent, alpha); ctx.arc(0, -r * 0.42, r * 0.13, 0, math.tau); ctx.fill()
    elif k == 8:  # Spiral cavern emblem
        pts = [(math.cos(i / 41.0 * math.tau * 2.15) * r * (0.08 + 0.86 * i / 41.0),
                math.sin(i / 41.0 * math.tau * 2.15) * r * (0.08 + 0.86 * i / 41.0)) for i in range(42)]
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()
    elif k == 9:  # Hanging lantern glyph
        ctx.move_to(0, -r * 0.95); ctx.line_to(0, -r * 0.55); ctx.stroke()
        ctx.move_to(0, -r * 0.55); ctx.line_to(r * 0.48, 0); ctx.line_to(0, r * 0.72); ctx.line_to(-r * 0.48, 0); ctx.close_path()
        if accent:
            ctx.set_source_rgba(*accent, alpha * 0.82); ctx.fill_preserve(); ctx.set_source_rgba(*color, alpha)
        ctx.stroke()
        ctx.move_to(-r * 0.62, -r * 0.55); ctx.line_to(r * 0.62, -r * 0.55); ctx.stroke()
    elif k == 10:  # Double seal-gate bars
        ctx.rectangle(-r * 0.65, -r * 0.82, r * 1.30, r * 1.64); ctx.stroke()
        ctx.move_to(0, -r * 0.82); ctx.line_to(0, r * 0.82)
        ctx.move_to(-r * 0.65, -r * 0.25); ctx.line_to(r * 0.65, -r * 0.25); ctx.stroke()
        ctx.arc(0, r * 0.28, r * 0.20, 0, math.tau); ctx.fill()
    else:  # Twin horned crown
        ctx.move_to(-r * 0.78, r * 0.55)
        ctx.curve_to(-r * 0.72, -r * 0.35, -r * 0.25, -r * 0.88, 0, -r * 0.35)
        ctx.curve_to(r * 0.25, -r * 0.88, r * 0.72, -r * 0.35, r * 0.78, r * 0.55)
        ctx.stroke()
        ctx.arc(0, -r * 0.62, r * 0.14, 0, math.tau)
        if accent:
            ctx.set_source_rgba(*accent, alpha)
        ctx.fill()
    ctx.restore()


def draw_corner_rosette(
    ctx: cairo.Context, cx: float, cy: float, r: float, accent: tuple[float, float, float] = GOLD_MID,
) -> None:
    ctx.save()
    ctx.translate(cx, cy)
    ctx.set_source_rgba(*INK_DARK, 0.92); ctx.rectangle(-r, -r, r * 2, r * 2); ctx.fill_preserve()
    ctx.set_source_rgba(*GOLD_MID, 0.90); ctx.set_line_width(2.0); ctx.stroke()
    ctx.set_source_rgba(*INK_SEPIA, 0.90); ctx.rectangle(-r * 0.80, -r * 0.80, r * 1.60, r * 1.60); ctx.set_line_width(1.2); ctx.stroke()
    ctx.arc(0, 0, r * 0.68, 0, math.tau)
    ctx.set_source_rgba(*accent, 0.22); ctx.fill_preserve()
    ctx.set_source_rgba(*GOLD_MID, 0.86); ctx.set_line_width(1.4); ctx.stroke()
    draw_star_diamond(ctx, 0, 0, r * 0.64, r * 0.19, points=8,
                      fill_rgba=gold_linear_pattern(-r * 0.6, -r * 0.6, r * 0.6, r * 0.6, 0.92),
                      stroke_rgba=(*INK_DARK, 0.85), lw=1.0)
    ctx.arc(0, 0, r * 0.13, 0, math.tau); ctx.set_source_rgba(*INK_DARK, 0.95); ctx.fill()
    ctx.restore()


def draw_codex_frame(
    ctx: cairo.Context, gold_ctx: cairo.Context, rng: np.random.Generator,
    glyph_seq: Sequence[int], accent: tuple[float, float, float] = GOLD_MID,
) -> tuple[float, float, float, float]:
    outer_x, outer_y = 32.0, 26.0
    outer_w, outer_h = CODEX_W - 64.0, CODEX_H - 52.0
    band = 48.0
    ix0, iy0 = outer_x + band, outer_y + band
    ix1, iy1 = outer_x + outer_w - band, outer_y + outer_h - band

    ctx.set_source_rgba(0.14, 0.095, 0.055, 0.20)
    ctx.rectangle(outer_x, outer_y, outer_w, outer_h)
    ctx.rectangle(ix1, iy0, -(ix1 - ix0), iy1 - iy0)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); ctx.fill(); ctx.set_fill_rule(cairo.FILL_RULE_WINDING)

    for pad, lw, col, a in [
        (0.0, 3.6, INK_DARK, 0.94),
        (5.5, 1.4, INK_SEPIA, 0.82),
        (band - 5.5, 1.4, INK_SEPIA, 0.82),
        (band, 3.2, INK_DARK, 0.95),
        (band + 6.0, 1.1, INK_UMBER, 0.65),
    ]:
        rect = [
            (outer_x + pad, outer_y + pad),
            (outer_x + outer_w - pad, outer_y + pad),
            (outer_x + outer_w - pad, outer_y + outer_h - pad),
            (outer_x + pad, outer_y + outer_h - pad),
        ]
        stroke_ink_polyline(ctx, rect, width=lw, color=col, alpha=a, closed=True,
                            rng=rng, amp=0.5, incise_highlight=(lw >= 3.0))

    n_h = int((ix1 - ix0) / 58.0)
    step_x = (ix1 - ix0) / n_h
    for i in range(n_h):
        cx = ix0 + step_x * (i + 0.5)
        g_top, g_bot = glyph_seq[i % len(glyph_seq)], glyph_seq[(i + 5) % len(glyph_seq)]
        draw_glyph(ctx, g_top, cx, outer_y + band * 0.5, 30.0, color=INK_DARK, alpha=0.86,
                   accent=(accent if i % 3 == 1 else None))
        draw_glyph(ctx, g_bot, cx, outer_y + outer_h - band * 0.5, 30.0, color=INK_DARK, alpha=0.86,
                   accent=(accent if i % 3 == 0 else None))
        if i % 3 == 1:
            draw_glyph(gold_ctx, g_top, cx, outer_y + band * 0.5, 30.0, color=GOLD_MID, alpha=0.45, accent=GOLD_LIGHT)
        if i > 0:
            dx = ix0 + step_x * i
            for yy in (outer_y + 7.5, outer_y + outer_h - band + 7.5):
                stroke_ink_polyline(ctx, [(dx, yy), (dx, yy + band - 15.0)], width=1.1, color=INK_SEPIA, alpha=0.55)
                ctx.set_source_rgba(*GOLD_MID, 0.72)
                ctx.arc(dx, yy + (band - 15.0) * 0.5, 1.9, 0, math.tau); ctx.fill()

    n_v = int((iy1 - iy0) / 58.0)
    step_y = (iy1 - iy0) / n_v
    for j in range(n_v):
        cy = iy0 + step_y * (j + 0.5)
        g_l, g_r = glyph_seq[(j + 2) % len(glyph_seq)], glyph_seq[(j + 7) % len(glyph_seq)]
        draw_glyph(ctx, g_l, outer_x + band * 0.5, cy, 29.0, color=INK_DARK, alpha=0.86,
                   accent=(accent if j % 2 == 0 else None))
        draw_glyph(ctx, g_r, outer_x + outer_w - band * 0.5, cy, 29.0, color=INK_DARK, alpha=0.86,
                   accent=(accent if j % 2 == 1 else None))
        if j > 0:
            dy = iy0 + step_y * j
            for xx in (outer_x + 7.5, outer_x + outer_w - band + 7.5):
                stroke_ink_polyline(ctx, [(xx, dy), (xx + band - 15.0, dy)], width=1.1, color=INK_SEPIA, alpha=0.55)
                ctx.set_source_rgba(*GOLD_MID, 0.72)
                ctx.arc(xx + (band - 15.0) * 0.5, dy, 1.9, 0, math.tau); ctx.fill()

    for rcx, rcy in [
        (outer_x + band * 0.5, outer_y + band * 0.5),
        (outer_x + outer_w - band * 0.5, outer_y + band * 0.5),
        (outer_x + band * 0.5, outer_y + outer_h - band * 0.5),
        (outer_x + outer_w - band * 0.5, outer_y + outer_h - band * 0.5),
    ]:
        draw_corner_rosette(gold_ctx, rcx, rcy, band * 0.52, accent=accent)

    return (ix0 + 10.0, iy0 + 10.0, ix1 - 10.0, iy1 - 10.0)


def finalize_codex_page(
    base_rgb: np.ndarray, tooth: np.ndarray,
    ink_surf: cairo.ImageSurface, wash_surf: cairo.ImageSurface,
    gold_surf: cairo.ImageSurface, glow_tint: tuple[float, float, float] | None = None,
    glow_strength: float = 0.55, seed: int = 1,
) -> Image.Image:
    h, w, _ = base_rgb.shape
    canvas = np.concatenate([base_rgb, np.ones((h, w, 1), dtype=np.float32)], axis=-1)

    wash = surface_to_rgba(wash_surf)
    wash_alpha = wash[:, :, 3] * np.clip(0.86 + 0.16 * (tooth - 0.85) * 4.0, 0.72, 1.0)
    mul_rgb = np.clip(base_rgb * (0.45 + 0.78 * wash[:, :, :3]), 0.0, 1.0)
    wash_blend = np.concatenate([0.55 * mul_rgb + 0.45 * wash[:, :, :3], wash_alpha[:, :, None] * 0.88], axis=-1)
    canvas = alpha_over(canvas, wash_blend)

    ink = surface_to_rgba(ink_surf)
    ink[:, :, 3] *= np.clip(0.88 + (tooth - 0.90) * 1.15, 0.74, 1.0)
    canvas = alpha_over(canvas, ink)

    gold = surface_to_rgba(gold_surf)
    canvas = alpha_over(canvas, add_layer_bloom(gold, sigma=10.5, strength=glow_strength, tint=glow_tint))
    canvas = alpha_over(canvas, add_layer_bloom(gold, sigma=3.0, strength=glow_strength * 0.62, tint=None))
    canvas = alpha_over(canvas, gold)

    rng = np.random.default_rng(seed + 901)
    grain = rng.normal(0.0, 0.011, (h, w, 1)).astype(np.float32)
    return Image.fromarray((np.clip(canvas[:, :, :3] + grain, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), mode="RGB")


def draw_jagged_stalactite(
    ctx: cairo.Context, rng: np.random.Generator, x_center: float, y_top: float,
    width: float, length: float, invert: bool = False,
) -> None:
    """Organic ridged rock stalactite/stalagmite with woodcut vertical hatching."""
    sign = -1.0 if invert else 1.0
    n_seg = 7
    left, right = [], []
    for i in range(n_seg):
        t = i / (n_seg - 1)
        hw = width * 0.5 * ((1.0 - t) ** 1.15)
        jag_l = float(rng.uniform(-0.18, 0.22)) * width * (1.0 - t * 0.5)
        jag_r = float(rng.uniform(-0.22, 0.18)) * width * (1.0 - t * 0.5)
        yy = y_top + sign * length * t
        left.append((x_center - hw + jag_l, yy))
        right.append((x_center + hw + jag_r, yy))
    tip = (x_center + float(rng.uniform(-4.0, 4.0)), y_top + sign * (length + 6.0))
    poly = left + [tip] + list(reversed(right))

    ctx.new_path()
    ctx.move_to(*poly[0])
    for p in poly[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgba(0.07, 0.05, 0.065, 0.96)
    ctx.fill_preserve()
    ctx.set_source_rgba(*INK_IVORY, 0.26)
    ctx.set_line_width(1.2)
    ctx.stroke()

    # Ridge highlights down center facet
    ridge = [(x_center + float(rng.uniform(-3, 3)), y_top + sign * length * t) for t in np.linspace(0.05, 0.92, 5)]
    stroke_ink_polyline(ctx, ridge, width=1.1, color=INK_IVORY, alpha=0.22)


# ---------------------------------------------------------------------------
# CODEX PAGE 1: LA CAÍDA (Crescent High Above Crooked House & Deep Cavern)
# ---------------------------------------------------------------------------
def build_page_1_caida() -> Image.Image:
    rng = np.random.default_rng(101)
    parch, tooth = build_parchment_canvas(CODEX_W, CODEX_H, seed=101)
    ink_s, ink = new_cairo_surface(CODEX_W, CODEX_H)
    wash_s, wash = new_cairo_surface(CODEX_W, CODEX_H)
    gold_s, gold = new_cairo_surface(CODEX_W, CODEX_H)

    ix0, iy0, ix1, iy1 = draw_codex_frame(ink, gold, rng, [1, 4, 2, 0, 9, 5, 8, 3, 2, 1], accent=GOLD_MID)
    cx = (ix0 + ix1) * 0.5
    horizon_y = iy0 + 258.0

    for c in (ink, wash):
        c.save(); c.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); c.clip()

    # Full-bleed sky indigo wash edge-to-edge (no awkward blank outer strips!)
    sky_g = cairo.LinearGradient(cx, iy0, cx, horizon_y + 18)
    sky_g.add_color_stop_rgba(0.0, *PIG_INDIGO_DEEP, 0.84)
    sky_g.add_color_stop_rgba(0.55, *PIG_INDIGO, 0.58)
    sky_g.add_color_stop_rgba(1.0, *PIG_INDIGO, 0.14)
    wash.set_source(sky_g); wash.rectangle(ix0, iy0, ix1 - ix0, horizon_y - iy0 + 24); wash.fill()

    # Fine engraved horizontal night-sky woodcut linework
    ink.save(); ink.rectangle(ix0, iy0, ix1 - ix0, horizon_y - iy0 + 4); ink.clip()
    my = iy0 + 70.0  # Moon sits CLEARLY above the house roof spire!
    for y in np.arange(iy0 + 8, horizon_y, 5.0):
        frac = (y - iy0) / (horizon_y - iy0)
        ink.set_source_rgba(*INK_DARK, 0.38 * (1.0 - frac * 0.62))
        ink.set_line_width(0.85)
        x = ix0
        while x < ix1:
            seg = float(rng.uniform(26.0, 108.0))
            if math.hypot(x + seg * 0.5 - cx, y - my) > 74.0:
                ink.move_to(x, y); ink.line_to(min(ix1, x + seg), y)
            x += seg + float(rng.uniform(8.0, 22.0))
        ink.stroke()
    ink.restore()

    # Subterranean strata spans FULL inner width behind obelisks
    strata_defs = [
        (0.0,   18.0, (0.30, 0.21, 0.14), 0.60, "chevron"),
        (46.0,  16.0, PIG_INDIGO,         0.52, "hatch"),
        (98.0,  22.0, PIG_TEAL,           0.46, "wave"),
        (156.0, 18.0, PIG_INDIGO_DEEP,    0.66, "columns"),
        (216.0, 20.0, PIG_INDIGO_DEEP,    0.84, "cross"),
    ]
    strata_lines = []
    for idx, (dy, amp_w, col, a, pat) in enumerate(strata_defs):
        pts = []
        for x in np.linspace(ix0, ix1, 44):
            d_mid = abs(x - cx)
            dip = max(0.0, (280.0 - d_mid) / 280.0) * (14.0 + idx * 10.0)
            wave = math.sin(x * 0.020 + idx * 1.6) * (amp_w * 0.45) + math.cos(x * 0.055 - idx) * (amp_w * 0.18)
            pts.append((float(x), float(horizon_y + dy + dip + wave)))
        strata_lines.append((pts, col, a, pat))

    for i, (pts, col, a, pat) in enumerate(strata_lines):
        wash.save(); wash.move_to(*pts[0])
        for p in pts[1:]:
            wash.line_to(*p)
        wash.line_to(ix1, iy1); wash.line_to(ix0, iy1); wash.close_path()
        wash.set_source_rgba(*col, a); wash.fill(); wash.restore()

        ink.save(); ink.move_to(*pts[0])
        for p in pts[1:]:
            ink.line_to(*p)
        if i + 1 < len(strata_lines):
            for p in reversed(strata_lines[i + 1][0]):
                ink.line_to(*p)
        else:
            ink.line_to(ix1, iy1); ink.line_to(ix0, iy1)
        ink.close_path(); ink.clip()
        if pat == "chevron":
            for zx in np.arange(ix0, ix1, 24.0):
                zy = horizon_y + 14 + (int(zx) % 48 == 0) * 6
                stroke_ink_polyline(ink, [(zx, zy + 15), (zx + 12, zy), (zx + 24, zy + 15)],
                                    width=1.4, color=INK_DARK, alpha=0.66)
        elif pat == "hatch":
            hatch_box_clipped(ink, (ix0, horizon_y + 30, ix1, iy1), spacing=6.0, angle_deg=-38,
                              color=INK_DARK, alpha=0.45)
        elif pat == "wave":
            for wy in np.arange(horizon_y + 92, horizon_y + 178, 12.0):
                wpts = [(x, wy + math.sin(x * 0.08 + wy * 0.1) * 4.8) for x in np.linspace(ix0, ix1, 68)]
                stroke_ink_polyline(ink, wpts, width=1.1, color=INK_IVORY, alpha=0.25)
        elif pat == "columns":
            for bx in np.arange(ix0, ix1, 16.0):
                stroke_ink_polyline(ink, [(bx, horizon_y + 145), (bx, horizon_y + 260)],
                                    width=1.4, color=INK_DARK, alpha=0.58)
        else:
            hatch_box_clipped(ink, (ix0, horizon_y + 195, ix1, iy1), spacing=5.0, angle_deg=-44,
                              color=INK_DARK, alpha=0.64, cross=True)
        ink.restore()
        stroke_ink_polyline(ink, pts, width=2.8 if i == 0 else 2.1, color=INK_DARK, alpha=0.94,
                            rng=rng, amp=0.65, incise_highlight=(i == 0))

    # Carved flanking stone obelisk pillars anchored on full-bleed background
    for side in (-1, 1):
        px = cx + side * 488.0
        pw = 50.0
        wash.set_source_rgba(0.18, 0.12, 0.08, 0.72)
        wash.rectangle(px - pw * 0.5, iy0 + 18, pw, iy1 - iy0 - 30); wash.fill()
        stroke_ink_polyline(ink, [
            (px - pw * 0.5, iy0 + 26), (px, iy0 + 4), (px + pw * 0.5, iy0 + 26),
            (px + pw * 0.5, iy1 - 14), (px - pw * 0.5, iy1 - 14),
        ], width=2.8, color=INK_DARK, closed=True, rng=rng, amp=0.45, incise_highlight=True)
        for k, gy in enumerate(np.linspace(iy0 + 78, iy1 - 62, 6)):
            draw_glyph(ink, [1, 5, 2, 4, 8, 9][k], px, gy, 28.0, color=INK_IVORY, alpha=0.68,
                       accent=(GOLD_LIGHT if k in (0, 3) else None))
            if k < 5:
                stroke_ink_polyline(ink, [(px - pw * 0.34, gy + 36), (px + pw * 0.34, gy + 36)],
                                    width=1.2, color=GOLD_MID, alpha=0.48)

    # Celestial astrolabe rings & radiant crescent moon CLEANLY ABOVE the house spire!
    for rad, lw, dash, col, a in [
        (178.0, 1.2, [9.0, 7.0], GOLD_MID, 0.50),
        (134.0, 1.4, [], INK_IVORY, 0.30),
        (98.0, 1.2, [4.0, 5.0], GOLD_LIGHT, 0.48),
    ]:
        ink.save(); ink.set_source_rgba(*col, a); ink.set_line_width(lw)
        if dash:
            ink.set_dash(dash)
        ink.arc(cx, my, rad, math.radians(-168), math.radians(-12)); ink.stroke()
        ink.arc(cx, my, rad, math.radians(12), math.radians(168)); ink.stroke()
        ink.restore()

    for i in range(28):
        ang = i * math.tau / 28.0
        r0, r1 = 62.0, (98.0 if i % 2 == 0 else 80.0)
        gold.set_source_rgba(*GOLD_LIGHT, 0.44 if i % 2 == 0 else 0.24)
        gold.set_line_width(1.2 if i % 2 == 0 else 0.8)
        gold.move_to(cx + math.cos(ang) * r0, my + math.sin(ang) * r0)
        gold.line_to(cx + math.cos(ang) * r1, my + math.sin(ang) * r1); gold.stroke()

    # Elegant upturned golden CRESCENT MOON cradling a dark star above the roof spire
    gold.save()
    gold.arc(cx, my - 4.0, 54.0, math.radians(14), math.radians(166))
    gold.arc_negative(cx, my - 22.0, 46.0, math.radians(145), math.radians(35))
    gold.close_path()
    gold.set_source(gold_linear_pattern(cx - 54, my - 20, cx + 54, my + 54, 0.98))
    gold.fill()
    ink.arc(cx, my - 4.0, 54.0, math.radians(14), math.radians(166))
    ink.arc_negative(cx, my - 22.0, 46.0, math.radians(145), math.radians(35))
    ink.close_path()
    ink.set_source_rgba(*INK_DARK, 0.95); ink.set_line_width(2.2); ink.stroke()
    gold.restore()
    draw_star_diamond(gold, cx, my - 12.0, 15.0, 4.4, points=4,
                      fill_rgba=(*GOLD_LIGHT, 0.98), stroke_rgba=(*INK_DARK, 0.72), lw=0.9)

    # Stylized swirling manuscript clouds flanking sky
    for side in (-1, 1):
        for cy_off, rx, rw in [(2, 165, 138), (58, 222, 160)]:
            yc = my + cy_off
            xs, xe = cx + side * rx, cx + side * (rx + rw)
            pts = cubic_pts((xs, yc), (xs + side * rw * 0.35, yc - 22),
                            (xs + side * rw * 0.7, yc + 16), (xe, yc - 6), 24)
            stroke_ink_polyline(ink, pts, width=2.2, color=INK_IVORY, alpha=0.35, rng=rng, amp=0.4)
            stroke_ink_polyline(ink, [(p[0], p[1] + 5) for p in pts], width=1.4, color=INK_DARK, alpha=0.62)

    # Winding jagged subterranean cavern chasm opening beneath the manor!
    cav_pts_l = cubic_pts((cx - 84, horizon_y + 4), (cx - 210, horizon_y + 84),
                          (cx + 12, horizon_y + 148), (cx - 148, iy1 + 4), 40)
    cav_pts_r = cubic_pts((cx + 84, horizon_y + 4), (cx - 24, horizon_y + 92),
                          (cx + 215, horizon_y + 158), (cx + 122, iy1 + 4), 40)
    # Add organic rock tooth jitter along cave borders
    cav_l_j = [(px + (rng.uniform(-11, 7) if 0 < i < len(cav_pts_l) - 1 else 0), py) for i, (px, py) in enumerate(cav_pts_l)]
    cav_r_j = [(px + (rng.uniform(-7, 11) if 0 < i < len(cav_pts_r) - 1 else 0), py) for i, (px, py) in enumerate(cav_pts_r)]
    cav_poly = cav_l_j + list(reversed(cav_r_j))
    ink.new_path(); ink.move_to(*cav_poly[0])
    for p in cav_poly[1:]:
        ink.line_to(*p)
    ink.close_path()
    cav_g = cairo.LinearGradient(cx, horizon_y, cx, iy1)
    cav_g.add_color_stop_rgba(0.0, 0.055, 0.04, 0.05, 0.96)
    cav_g.add_color_stop_rgba(0.62, 0.075, 0.068, 0.13, 0.97)
    cav_g.add_color_stop_rgba(1.0, 0.15, 0.11, 0.24, 0.99)
    ink.set_source(cav_g); ink.fill_preserve()
    ink.set_source_rgba(*GOLD_MID, 0.68); ink.set_line_width(2.0); ink.stroke()

    # Organic cavern stalactites, stalagmites & winding carved steps inside abyss
    draw_jagged_stalactite(ink, rng, cx - 54, horizon_y + 20, 26, 48)
    draw_jagged_stalactite(ink, rng, cx + 48, horizon_y + 72, 24, 42)
    draw_jagged_stalactite(ink, rng, cx - 72, horizon_y + 150, 28, 52)
    draw_jagged_stalactite(ink, rng, cx + 78, iy1 - 2, 34, 58, invert=True)
    for i in range(3, 36, 4):
        sx = cav_l_j[i][0] * 0.48 + cav_r_j[i][0] * 0.52
        sy = (cav_l_j[i][1] + cav_r_j[i][1]) * 0.5
        stroke_ink_polyline(ink, [(sx - 22, sy - 6), (sx - 6, sy - 6), (sx - 6, sy + 2), (sx + 10, sy + 2), (sx + 10, sy + 9)],
                            width=1.4, color=GOLD_MID, alpha=0.50)

    # Gnarled sweeping briar/cypress silhouettes clutching cliff crest
    def draw_gnarled_tree(tx: float, ty: float, side: int, scale: float) -> None:
        # Root claws
        for r_off in (-16, -6, 8, 18):
            rpts = cubic_pts((tx, ty - 4 * scale), (tx + r_off * 0.7 * scale, ty + 6 * scale),
                             (tx + r_off * 1.4 * scale, ty + 14 * scale), (tx + r_off * 2.0 * scale, ty + 18 * scale), 10)
            stroke_tapered_curve(ink, rpts, 4.5 * scale, 2.5 * scale, 0.7 * scale, color=INK_DARK)
        trunk = cubic_pts((tx, ty), (tx - side * 20 * scale, ty - 38 * scale),
                          (tx + side * 26 * scale, ty - 88 * scale), (tx - side * 12 * scale, ty - 140 * scale), 22)
        stroke_tapered_curve(ink, trunk, 15 * scale, 6.8 * scale, 1.5 * scale, color=INK_DARK)
        for t_pos, ang, blen in [(0.34, -0.85, 58), (0.50, 0.65, 52), (0.64, -0.60, 44), (0.78, 0.55, 36), (0.88, -0.45, 28)]:
            bx, by = trunk[int(t_pos * (len(trunk) - 1))]
            ex, ey = bx + side * math.cos(ang) * blen * scale, by - abs(math.sin(ang)) * blen * scale - 10 * scale
            bpts = cubic_pts((bx, by), (bx + side * 18 * scale, by - 22 * scale),
                             ((bx + ex) * 0.5, ey + 14 * scale), (ex, ey), 14)
            stroke_tapered_curve(ink, bpts, 5.2 * scale, 2.4 * scale, 0.6 * scale, color=INK_DARK)
            # fine twig fork
            fx, fy = bpts[8]
            stroke_tapered_curve(ink, [(fx, fy), (fx - side * 12 * scale, fy - 14 * scale)], 1.8 * scale, 1.0 * scale, 0.3 * scale, color=INK_DARK)

    draw_gnarled_tree(cx - 216, horizon_y + 10, -1, 1.06)
    draw_gnarled_tree(cx - 320, horizon_y + 12, -1, 0.78)
    draw_gnarled_tree(cx + 216, horizon_y + 10, 1, 1.06)
    draw_gnarled_tree(cx + 322, horizon_y + 14, 1, 0.78)

    # Wrought-iron graveyard/courtyard fence flanking house
    for side in (-1, 1):
        fx0, fx1 = cx + side * 122, cx + side * 195
        stroke_ink_polyline(ink, [(fx0, horizon_y - 16), (fx1, horizon_y - 14)], width=2.0, color=INK_DARK)
        for px in np.linspace(min(fx0, fx1), max(fx0, fx1), 7):
            stroke_ink_polyline(ink, [(px, horizon_y + 6), (px, horizon_y - 26)], width=1.8, color=INK_DARK)
            draw_star_diamond(ink, px, horizon_y - 27, 3.2, 1.2, fill_rgba=(*INK_DARK, 0.95))

    # CROOKED GOTHIC MANOR (sits CLEANLY BELOW the crescent moon!)
    hy = horizon_y + 6.0
    # Leaning crooked chimney + swirling smoke wisps
    ink.new_path()
    ink.move_to(cx + 38, hy - 102); ink.line_to(cx + 48, hy - 146)
    ink.line_to(cx + 68, hy - 144); ink.line_to(cx + 62, hy - 98); ink.close_path()
    ink.set_source_rgba(*INK_DARK, 0.98); ink.fill()
    for si in range(2):
        sm = cubic_pts((cx + 58 + si * 7, hy - 146), (cx + 40 + si * 24, hy - 178),
                       (cx + 112 - si * 18, hy - 196), (cx + 88 + si * 26, hy - 224), 20)
        stroke_ink_polyline(ink, sm, width=1.6 - si * 0.4, color=INK_IVORY, alpha=0.32, rng=rng, amp=0.4)

    house = [
        (cx - 122, hy + 4), (cx - 120, hy - 48), (cx - 142, hy - 42),
        (cx - 88, hy - 86), (cx - 72, hy - 72), (cx - 56, hy - 74),
        (cx - 64, hy - 96), (cx - 80, hy - 92), (cx - 10, hy - 146),
        (cx + 56, hy - 92), (cx + 42, hy - 96), (cx + 52, hy - 74),
        (cx + 76, hy - 86), (cx + 136, hy - 44), (cx + 116, hy - 48), (cx + 120, hy + 4),
    ]
    ink.new_path(); ink.move_to(*house[0])
    for p in house[1:]:
        ink.line_to(*p)
    ink.close_path()
    ink.set_source_rgba(*INK_DARK, 0.98); ink.fill_preserve()
    ink.set_source_rgba(*INK_IVORY, 0.36); ink.set_line_width(1.6); ink.stroke()

    # Crisp roof shingle lines & weathervane spire
    for ry in range(1, 5):
        f = ry / 5.0
        stroke_ink_polyline(ink, [(cx - 10 - 62 * f, hy - 145 + 52 * f), (cx - 10 + 60 * f, hy - 145 + 52 * f)],
                            width=1.0, color=INK_IVORY, alpha=0.22)
    stroke_ink_polyline(ink, [(cx - 10, hy - 146), (cx - 10, hy - 168)], width=1.8, color=INK_DARK)
    stroke_ink_polyline(ink, [(cx - 22, hy - 158), (cx + 2, hy - 158)], width=1.4, color=INK_DARK)
    draw_star_diamond(gold, cx - 10, hy - 170, 6.2, 2.0, fill_rgba=(*GOLD_LIGHT, 0.96))

    # Glowing gothic arched door + lit attic & side window
    gold.arc(cx - 2, hy - 22, 15.0, math.pi, 0)
    gold.line_to(cx + 13, hy + 2); gold.line_to(cx - 17, hy + 2); gold.close_path()
    gold.set_source(gold_linear_pattern(cx - 16, hy - 36, cx + 12, hy + 2, 0.85)); gold.fill()
    ink.arc(cx - 2, hy - 22, 16.0, math.pi, 0)
    ink.line_to(cx + 14, hy + 3); ink.line_to(cx - 18, hy + 3); ink.close_path()
    ink.set_source_rgba(*GOLD_LIGHT, 0.85); ink.set_line_width(1.4); ink.stroke()

    for wx, wy, ww, wh, lit in [
        (cx - 10, hy - 108, 12, 24, True),
        (cx - 42, hy - 60, 10, 18, False),
        (cx + 30, hy - 60, 10, 18, False),
        (cx - 88, hy - 38, 10, 18, True),
        (cx + 80, hy - 38, 10, 18, False),
    ]:
        if lit:
            gold.arc(wx, wy + ww * 0.5, ww * 0.5, math.pi, 0)
            gold.line_to(wx + ww * 0.5, wy + wh); gold.line_to(wx - ww * 0.5, wy + wh); gold.close_path()
            gold.set_source(gold_linear_pattern(wx, wy, wx, wy + wh, 0.98)); gold.fill()
        else:
            ink.arc(wx, wy + ww * 0.5, ww * 0.5, math.pi, 0)
            ink.line_to(wx + ww * 0.5, wy + wh); ink.line_to(wx - ww * 0.5, wy + wh); ink.close_path()
            ink.set_source_rgba(*INK_IVORY, 0.25); ink.set_line_width(1.2); ink.stroke()

    # Falling memory-stars cascading from sky into cavern abyss!
    stars = [
        (cx - 255, iy0 + 54, 11.0, (cx - 190, iy0 + 16)),
        (cx - 160, iy0 + 108, 8.2, (cx - 115, iy0 + 62)),
        (cx + 215, iy0 + 78, 12.0, (cx + 282, iy0 + 26)),
        (cx + 148, iy0 + 132, 7.6, (cx + 196, iy0 + 88)),
        (cx - 32, horizon_y + 72, 12.5, (cx - 4, horizon_y + 18)),
        (cx + 28, horizon_y + 136, 10.2, (cx - 12, horizon_y + 82)),
        (cx - 56, horizon_y + 194, 13.5, (cx - 18, horizon_y + 130)),
        (cx + 14, horizon_y + 242, 11.0, (cx - 32, horizon_y + 184)),
        (cx - 16, horizon_y + 286, 9.2, (cx + 18, horizon_y + 240)),
    ]
    for sx, sy, sr, (tx, ty) in stars:
        tpts = cubic_pts((tx, ty), ((tx + sx) * 0.5 + 8, (ty + sy) * 0.5 - 6),
                         ((tx + sx) * 0.5 - 4, (ty + sy) * 0.5 + 5), (sx, sy), 18)
        stroke_tapered_curve(gold, tpts, 0.6, 2.2, 4.0, color=GOLD_LIGHT, alpha=0.70)
        c_fill = (*PIG_VIOLET_PALE, 0.96) if sy > horizon_y + 150 else (*GOLD_LIGHT, 0.98)
        draw_star_diamond(gold, sx, sy, sr, sr * 0.28, points=4, fill_rgba=c_fill, stroke_rgba=(*INK_DARK, 0.55), lw=0.8)

    for _ in range(44):
        sx = rng.uniform(ix0 + 70, ix1 - 70)
        sy = rng.uniform(iy0 + 14, horizon_y - 36)
        if math.hypot(sx - cx, sy - my) < 62:
            continue
        r = rng.uniform(1.4, 3.8)
        draw_star_diamond(gold, sx, sy, r, r * 0.35, points=4, fill_rgba=(*GOLD_LIGHT, rng.uniform(0.45, 0.9)))

    draw_ink_splatter(ink, rng, cx, horizon_y + 145, 220, 50, color=INK_DARK, max_r=2.1, alpha=0.38)
    for c in (ink, wash):
        c.restore()
    return finalize_codex_page(parch, tooth, ink_s, wash_s, gold_s, glow_tint=GOLD_MID, glow_strength=0.60, seed=101)


# ---------------------------------------------------------------------------
# CODEX PAGE 2: EL HOMBRE VACÍO (Haunting Void Entity, Carved Arch & Braziers)
# ---------------------------------------------------------------------------
def build_page_2_hombre_vacio() -> Image.Image:
    rng = np.random.default_rng(202)
    parch, tooth = build_parchment_canvas(
        CODEX_W, CODEX_H, seed=202,
        base_rgb=(0.79, 0.72, 0.58), edge_rgb=(0.14, 0.09, 0.09), darkness=0.06,
    )
    ink_s, ink = new_cairo_surface(CODEX_W, CODEX_H)
    wash_s, wash = new_cairo_surface(CODEX_W, CODEX_H)
    gold_s, gold = new_cairo_surface(CODEX_W, CODEX_H)

    ix0, iy0, ix1, iy1 = draw_codex_frame(ink, gold, rng, [0, 10, 11, 3, 8, 0, 7, 11, 6, 10], accent=PIG_VIOLET)
    cx = (ix0 + ix1) * 0.5
    floor_y = iy1 - 68.0

    for c in (ink, wash):
        c.save(); c.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); c.clip()

    bg_g = cairo.RadialGradient(cx, iy0 + 235, 35, cx, iy0 + 245, 580)
    bg_g.add_color_stop_rgba(0.0, 0.25, 0.16, 0.36, 0.58)
    bg_g.add_color_stop_rgba(0.45, *PIG_INDIGO, 0.70)
    bg_g.add_color_stop_rgba(1.0, *PIG_INDIGO_DEEP, 0.88)
    wash.set_source(bg_g); wash.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); wash.fill()

    # Radiating warning engraving rays from doorway apex
    ray_cy = iy0 + 235.0
    for i in range(48):
        ang = i * math.tau / 48.0
        r0, r1 = 155.0, (580.0 if i % 2 == 0 else 440.0)
        ink.set_source_rgba(*INK_DARK, 0.34 if i % 2 == 0 else 0.18)
        ink.set_line_width(1.6 if i % 4 == 0 else 0.8)
        ink.move_to(cx + math.cos(ang) * r0, ray_cy + math.sin(ang) * r0)
        ink.line_to(cx + math.cos(ang) * r1, ray_cy + math.sin(ang) * r1); ink.stroke()

    # Colossal stepped megalithic doorway with carved stone voussoirs!
    for step_idx, (hw, top_h, col_fill, lw) in enumerate([
        (248, 42, (0.14, 0.10, 0.12), 3.4),
        (202, 84, (0.09, 0.07, 0.10), 2.8),
        (158, 122, (0.045, 0.036, 0.065), 2.4),
    ]):
        arch_pts = [(cx - hw, floor_y)]
        for t in np.linspace(0, 1, 22):
            arch_pts.append((float(cx - hw + hw * t),
                             float((floor_y - 265) - math.sin(t * math.pi * 0.5) * (floor_y - 265 - (iy0 + top_h)))))
        for t in np.linspace(0, 1, 22):
            arch_pts.append((float(cx + hw * t),
                             float((iy0 + top_h) + (1.0 - math.cos(t * math.pi * 0.5)) * (floor_y - 265 - (iy0 + top_h)))))
        arch_pts.append((cx + hw, floor_y))

        ink.new_path(); ink.move_to(*arch_pts[0])
        for p in arch_pts[1:]:
            ink.line_to(*p)
        ink.close_path()
        ink.set_source_rgba(*col_fill, 0.92); ink.fill_preserve()
        if step_idx == 0:
            ink.save(); ink.clip()
            hatch_box_clipped(ink, (cx - hw, iy0 + top_h, cx + hw, floor_y), spacing=8.0, angle_deg=-38,
                              color=INK_IVORY, alpha=0.08)
            # Carved masonry block joints down outer pillars
            for by in np.arange(iy0 + 180, floor_y, 38):
                stroke_ink_polyline(ink, [(cx - hw, by), (cx - 198, by)], width=1.2, color=INK_IVORY, alpha=0.20)
                stroke_ink_polyline(ink, [(cx + 198, by), (cx + hw, by)], width=1.2, color=INK_IVORY, alpha=0.20)
            ink.restore()
        ink.set_source_rgba(*(GOLD_MID if step_idx == 1 else INK_DARK), 0.80 if step_idx == 1 else 0.94)
        ink.set_line_width(lw); ink.stroke()

        if step_idx == 1:
            for j in range(1, len(arch_pts) - 1, 3):
                px, py = arch_pts[j]
                dx, dy = px - cx, py - (floor_y - 160)
                ln = math.hypot(dx, dy) + 1e-6
                stroke_ink_polyline(ink, [(px, py), (px + dx / ln * 18, py + dy / ln * 18)],
                                    width=1.4, color=GOLD_MID, alpha=0.64)

    # Heavy sealed diagonal chains crossing inside doorway
    for ys, ye in [(iy0 + 178, floor_y - 68), (iy0 + 298, iy0 + 192)]:
        stroke_ink_polyline(ink, [(cx - 160, ys), (cx + 160, ye)], width=3.4, color=GOLD_DARK, alpha=0.65, rng=rng, amp=0.5)
        stroke_ink_polyline(ink, [(cx + 160, ys), (cx - 160, ye)], width=3.4, color=GOLD_DARK, alpha=0.65, rng=rng, amp=0.5)

    # Organic ridged cavern stalactites framing upper corners!
    for side in (-1, 1):
        for ox, w_s, h_s in [(492, 68, 178), (424, 48, 134), (358, 36, 98), (304, 24, 68)]:
            draw_jagged_stalactite(ink, rng, cx + side * ox, iy0 - 4, w_s, h_s)
        px = cx + side * 340.0
        for gi, gy in enumerate(np.linspace(iy0 + 150, floor_y - 108, 4)):
            draw_glyph(ink, [10, 0, 11, 3][gi], px, gy, 34.0, color=INK_IVORY, alpha=0.45,
                       accent=(PIG_VIOLET_PALE if gi == 1 else None))

    # =========================================================================
    # CENTERPIECE: EL HOMBRE VACÍO (Haunting shadow-flame crown + clawed arms!)
    # =========================================================================
    hx = cx
    head_y = iy0 + 132.0
    torso_y = iy0 + 245.0

    # Faint fractured eclipse halo behind head
    for rad, lw, a in [(68, 1.8, 0.45), (96, 1.2, 0.30), (126, 1.0, 0.20)]:
        gold.set_source_rgba(*PIG_VIOLET_PALE, a)
        gold.set_line_width(lw); gold.arc(hx, head_y + 18, rad, math.pi * 0.9, math.pi * 2.1); gold.stroke()

    # Sweeping smoky shadow-crown tendrils rising above elongated head!
    for side in (-1, 1):
        for x1, x2, y1, y2, w0, wm in [
            (18, 62, -78, -108, 16.0, 8.5),
            (38, 102, -46, -72, 13.0, 6.2),
            (12, 34, -92, -124, 11.0, 4.8),
        ]:
            wpts = cubic_pts((hx + side * 12, head_y - 18), (hx + side * x1, head_y + y1 * 0.55),
                             (hx + side * x2, head_y + y1), (hx + side * x2 * 0.72, head_y + y2), 24)
            stroke_tapered_curve(ink, wpts, w0, wm, 0.8, color=(0.04, 0.03, 0.055), alpha=0.98)
            stroke_ink_polyline(gold, wpts[8:], width=1.1, color=PIG_VIOLET_PALE, alpha=0.45)

    # Asymmetric shredded tattered cloak drifting into smoke wisps (NOT sawtooth!)
    cloak_l = cubic_pts((hx - 24, head_y + 38), (hx - 78, head_y + 56),
                        (hx - 60, torso_y + 92), (hx - 118, floor_y + 4), 32)
    cloak_r = cubic_pts((hx + 24, head_y + 38), (hx + 78, head_y + 56),
                        (hx + 60, torso_y + 92), (hx + 118, floor_y + 4), 32)
    hem_pts = [
        (hx + 118, floor_y + 4), (hx + 94, floor_y - 24), (hx + 84, floor_y + 2),
        (hx + 62, floor_y - 42), (hx + 46, floor_y + 6), (hx + 26, floor_y - 28),
        (hx + 8, floor_y + 8), (hx - 18, floor_y - 48), (hx - 34, floor_y + 5),
        (hx - 58, floor_y - 26), (hx - 74, floor_y + 8), (hx - 96, floor_y - 34),
        (hx - 118, floor_y + 4),
    ]
    ink.new_path(); ink.move_to(*cloak_l[0])
    for p in cloak_l[1:]:
        ink.line_to(*p)
    for p in reversed(hem_pts):
        ink.line_to(*p)
    for p in reversed(cloak_r):
        ink.line_to(*p)
    ink.close_path()
    ink.set_source_rgba(0.045, 0.036, 0.065, 0.99); ink.fill_preserve()
    ink.set_source_rgba(*PIG_VIOLET_PALE, 0.42); ink.set_line_width(1.9); ink.stroke()

    for fx_off in (-38, -22, 24, 42):
        fpts = cubic_pts((hx + fx_off * 0.65, head_y + 72), (hx + fx_off * 0.85, torso_y + 40),
                         (hx + fx_off * 1.15, torso_y + 135), (hx + fx_off * 1.45, floor_y - 24), 18)
        stroke_ink_polyline(ink, fpts, width=1.4, color=PIG_VIOLET_PALE, alpha=0.22)

    # Sinuous elongated CLAWED ARMS clearly splayed outward with pale rim highlight!
    for side in (-1, 1):
        arm = cubic_pts((hx + side * 66, head_y + 64), (hx + side * 124, torso_y + 14),
                        (hx + side * 144, torso_y + 106), (hx + side * 120, torso_y + 184), 26)
        stroke_tapered_curve(ink, arm, 22.0, 12.0, 5.2, color=(0.045, 0.036, 0.065), alpha=0.99)
        stroke_ink_polyline(gold, arm[4:], width=1.6, color=PIG_VIOLET_PALE, alpha=0.52)
        wx, wy = arm[-1]
        for cang, clen in [(-0.55, 58), (-0.18, 66), (0.22, 54)]:
            claw = cubic_pts((wx, wy), (wx + side * math.sin(cang) * 20, wy + 22),
                             (wx + side * math.sin(cang) * 32, wy + 40),
                             (wx + side * math.sin(cang) * 22, wy + clen), 12)
            stroke_tapered_curve(ink, claw, 5.0, 2.6, 0.5, color=(0.045, 0.035, 0.065), alpha=0.99)
            stroke_ink_polyline(gold, claw, width=0.9, color=PIG_VIOLET_PALE, alpha=0.42)

    # Faceless obsidian elongated head
    ink.save(); ink.translate(hx, head_y); ink.scale(1.0, 1.44)
    ink.arc(0, 0, 27.0, 0, math.tau)
    ink.set_source_rgba(0.035, 0.025, 0.05, 1.0); ink.fill_preserve()
    ink.set_source_rgba(*PIG_VIOLET_PALE, 0.48); ink.set_line_width(1.8); ink.stroke()
    ink.restore()

    for side in (-1, 1):
        gold.new_path()
        gold.move_to(hx + side * 6.0, head_y - 2.0)
        gold.curve_to(hx + side * 12.0, head_y - 9.0, hx + side * 19.5, head_y - 7.5, hx + side * 21.0, head_y - 3.5)
        gold.curve_to(hx + side * 16.0, head_y + 1.5, hx + side * 10.0, head_y + 1.5, hx + side * 6.0, head_y - 2.0)
        gold.close_path(); gold.set_source_rgba(*GOLD_LIGHT, 0.99); gold.fill()

    # Signature EMPTY RADIANT VOID-RING in chest
    vy = torso_y + 18.0
    for i in range(20):
        a = i * math.tau / 20.0 + rng.uniform(-0.07, 0.07)
        r0, r1 = 32.0, 56.0 + (i % 3) * 16.0
        gold.set_source_rgba(*(PIG_VIOLET_PALE if i % 2 == 0 else GOLD_LIGHT), 0.56)
        gold.set_line_width(1.6 if i % 3 == 0 else 0.9)
        gold.move_to(hx + math.cos(a) * r0, vy + math.sin(a) * r0)
        gold.line_to(hx + math.cos(a) * r1, vy + math.sin(a) * r1); gold.stroke()
    ink.new_path(); ink.arc(hx, vy, 27.5, 0, math.tau)
    ink.set_source_rgba(0.015, 0.012, 0.025, 1.0); ink.fill()
    for rr, lw, col, a in [(30.5, 4.8, GOLD_LIGHT, 0.97), (36.5, 2.2, PIG_VIOLET_PALE, 0.90), (46.5, 1.4, GOLD_MID, 0.74)]:
        gold.set_source_rgba(*col, a); gold.set_line_width(lw); gold.arc(hx, vy, rr, 0, math.tau); gold.stroke()
    gold.arc(hx, vy, 3.8, 0, math.tau); gold.set_source_rgba(*PIG_VIOLET_PALE, 0.96); gold.fill()

    # Stepped altar plinth + 10 kneeling hooded shadow-glyphs
    for py, h_s in [(floor_y, 22), (floor_y + 20, 26), (floor_y + 44, 30)]:
        wash.set_source_rgba(*INK_DARK, 0.80); wash.rectangle(ix0, py, ix1 - ix0, h_s); wash.fill()
        stroke_ink_polyline(ink, [(ix0, py), (ix1, py)], width=2.4, color=INK_DARK, alpha=0.95, incise_highlight=True)

    def draw_kneeling_glyph(kx: float, ky: float, facing: int, scale: float) -> None:
        ink.save(); ink.translate(kx, ky); ink.scale(facing * scale, scale)
        body = [(-16, 0), (-19, -22), (-10, -40), (2, -48), (11, -38), (6, -24), (16, -20), (14, -8), (20, 0)]
        ink.new_path(); ink.move_to(*body[0])
        for p in body[1:]:
            ink.line_to(*p)
        ink.close_path(); ink.set_source_rgba(0.055, 0.042, 0.06, 0.97); ink.fill_preserve()
        ink.set_source_rgba(*GOLD_MID, 0.56); ink.set_line_width(1.2); ink.stroke()
        stroke_tapered_curve(ink, [(5, -34), (19, -46), (22, -60)], 5.2, 3.5, 1.8, color=(0.055, 0.042, 0.06))
        ink.arc(8, -48, 7.2, 0, math.tau); ink.fill()
        ink.restore()

    for idx, off in enumerate((176, 242, 308, 374, 440)):
        sc = 0.98 - idx * 0.05
        draw_kneeling_glyph(cx - off, floor_y + 1, 1, sc)
        draw_kneeling_glyph(cx + off, floor_y + 1, -1, sc)

    # Ornate wrought-iron clawed ritual braziers with multi-tongued licking flames!
    for side in (-1, 1):
        bx = cx + side * 498.0
        # Tripod arched iron legs
        for lx in (-22, 0, 22):
            stroke_tapered_curve(ink, [(bx + lx * 0.4, floor_y - 38), (bx + lx * 0.9, floor_y - 18), (bx + lx, floor_y)],
                                 5.0, 4.2, 3.0, color=INK_DARK)
        # Carved pedestal stem + horned bowl
        ink.rectangle(bx - 7, floor_y - 84, 14, 48); ink.set_source_rgba(*INK_DARK, 0.96); ink.fill()
        stroke_ink_polyline(ink, [(bx - 16, floor_y - 54), (bx + 16, floor_y - 54)], width=3.0, color=GOLD_DARK)
        ink.new_path()
        ink.move_to(bx - 30, floor_y - 96); ink.line_to(bx - 36, floor_y - 106)
        ink.curve_to(bx - 22, floor_y - 68, bx + 22, floor_y - 68, bx + 36, floor_y - 106)
        ink.line_to(bx + 30, floor_y - 96); ink.close_path()
        ink.set_source_rgba(*INK_DARK, 0.96); ink.fill_preserve()
        ink.set_source_rgba(*GOLD_MID, 0.72); ink.set_line_width(1.6); ink.stroke()
        # Multi-tongued licking brazier flame + floating sparks
        for fx_off, fh, fw, col in [
            (-10, 42, 12, GOLD_MID), (10, 38, 11, GOLD_MID), (0, 62, 16, GOLD_LIGHT),
        ]:
            fl = cubic_pts((bx + fx_off * 0.5, floor_y - 92), (bx + fx_off - fw, floor_y - 92 - fh * 0.38),
                           (bx + fx_off + fw * 0.4, floor_y - 92 - fh * 0.72), (bx + fx_off * 1.1, floor_y - 92 - fh), 14)
            fr = cubic_pts((bx + fx_off * 1.1, floor_y - 92 - fh), (bx + fx_off + fw, floor_y - 92 - fh * 0.55),
                           (bx + fx_off + fw * 0.8, floor_y - 92 - fh * 0.25), (bx + fx_off * 0.5 + 8, floor_y - 92), 14)
            gold.new_path(); gold.move_to(*fl[0])
            for p in fl[1:] + fr:
                gold.line_to(*p)
            gold.close_path(); gold.set_source_rgba(*col, 0.94); gold.fill()
        for sp_x, sp_y in [(bx - 6, floor_y - 168), (bx + 10, floor_y - 182), (bx + 2, floor_y - 204)]:
            draw_star_diamond(gold, sp_x, sp_y, 3.8, 1.4, fill_rgba=(*GOLD_LIGHT, 0.9))

    draw_ink_splatter(ink, rng, hx, vy, 260, 72, color=INK_DARK, max_r=2.3, alpha=0.45)
    for c in (ink, wash):
        c.restore()
    return finalize_codex_page(parch, tooth, ink_s, wash_s, gold_s, glow_tint=PIG_VIOLET_PALE, glow_strength=0.68, seed=202)


# ---------------------------------------------------------------------------
# CODEX PAGE 3: LOS ERRANTES (Sculpted Hooded Pilgrims & Jagged Cave Maw!)
# ---------------------------------------------------------------------------
def draw_errante_pilgrim(
    ink: cairo.Context, wash: cairo.Context, gold: cairo.Context,
    x: float, y: float, scale: float, facing: int, role: str,
) -> None:
    """Detailed miniature gothic pilgrim with billowing cloak, scarf, boots & lantern."""
    # Golden radial stippled lantern light pool
    lg = cairo.RadialGradient(x + facing * 24 * scale, y - 34 * scale, 4,
                              x + facing * 16 * scale, y - 28 * scale, 88 * scale)
    lg.add_color_stop_rgba(0.0, *GOLD_LIGHT, 0.48)
    lg.add_color_stop_rgba(0.55, *GOLD_MID, 0.16)
    lg.add_color_stop_rgba(1.0, *GOLD_MID, 0.0)
    gold.set_source(lg); gold.arc(x + facing * 18 * scale, y - 30 * scale, 88 * scale, 0, math.tau); gold.fill()

    for ctx in (ink, wash, gold):
        ctx.save(); ctx.translate(x, y); ctx.scale(facing * scale, scale)

    # Dynamic booted striding legs (NOT straight stick lines!)
    for leg_pts in [
        [(-5, -14), (-14, -4), (-20, 4), (-11, 5), (-7, -2), (0, -10)],
        [(3, -14), (10, -3), (17, 3), (23, 3), (19, 6), (8, 2), (0, -10)],
    ]:
        ink.new_path(); ink.move_to(*leg_pts[0])
        for p in leg_pts[1:]:
            ink.line_to(*p)
        ink.close_path(); ink.set_source_rgba(*INK_DARK, 0.98); ink.fill()

    # Billowing sculpted scarf behind shoulders
    if role == "sera":
        scarf = cubic_pts((-6, -54), (-28, -58), (-52, -46), (-74, -56), 18)
        stroke_tapered_curve(wash, scarf, 11.0, 7.5, 1.8, color=PIG_CRIMSON_GLOW, alpha=0.98)
        stroke_ink_polyline(ink, scarf, width=1.4, color=INK_DARK, alpha=0.88)
        scarf2 = cubic_pts((-8, -50), (-26, -38), (-42, -32), (-58, -36), 14)
        stroke_tapered_curve(wash, scarf2, 7.0, 4.5, 1.2, color=PIG_CRIMSON, alpha=0.95)
    elif role == "nilo":
        scarf = cubic_pts((-5, -52), (-24, -50), (-42, -40), (-56, -46), 16)
        stroke_tapered_curve(ink, scarf, 8.5, 5.2, 1.4, color=INK_DARK, alpha=0.96)

    # Bram's mechanical riveted gear backpack
    if role == "bram":
        ink.rectangle(-26, -56, 15, 30); ink.set_source_rgba(*INK_DARK, 0.98); ink.fill()
        ink.set_source_rgba(*GOLD_MID, 0.85); ink.set_line_width(1.4); ink.stroke()
        gold.arc(-19, -41, 5.5, 0, math.tau); gold.set_source_rgba(*GOLD_LIGHT, 0.94); gold.fill()
        for a in np.linspace(0, math.tau, 7)[:-1]:
            stroke_ink_polyline(ink, [(-19 + math.cos(a) * 4, -41 + math.sin(a) * 4),
                                      (-19 + math.cos(a) * 8, -41 + math.sin(a) * 8)], width=1.6, color=GOLD_MID)

    # Layered gothic cloak silhouette (sweeping hem flare + crisp pointed hood!)
    cloak_pts = [
        (-28, -10), (-22, -26), (-18, -48), (-11, -60), (-15, -74), (-2, -88),
        (11, -76), (12, -58), (18, -42), (21, -24), (20, -10),
        (11, -15), (3, -8), (-8, -16), (-18, -8),
    ]
    accent = PIG_OCHRE if role == "nilo" else (PIG_INDIGO if role == "sera" else (0.38, 0.22, 0.13))
    wash.new_path(); wash.move_to(*cloak_pts[0])
    for p in cloak_pts[1:]:
        wash.line_to(*p)
    wash.close_path(); wash.set_source_rgba(*accent, 0.92); wash.fill()

    ink.new_path(); ink.move_to(*cloak_pts[0])
    for p in cloak_pts[1:]:
        ink.line_to(*p)
    ink.close_path(); ink.set_source_rgba(*INK_DARK, 0.42 if role == "nilo" else 0.72); ink.fill_preserve()
    ink.set_source_rgba(*INK_DARK, 0.98); ink.set_line_width(2.4); ink.stroke()

    # Drapery cloak folds
    for f0, f1 in [((-8, -52), (-14, -14)), ((0, -54), (2, -12)), ((8, -48), (12, -16))]:
        stroke_ink_polyline(ink, [f0, f1], width=1.2, color=INK_DARK, alpha=0.72)

    # Face detail under hood
    if role == "sera":
        wash.new_path(); wash.move_to(2, -74); wash.curve_to(11, -72, 12, -58, 4, -56); wash.curve_to(-2, -60, -2, -70, 2, -74)
        wash.close_path(); wash.set_source_rgba(*INK_IVORY, 0.96); wash.fill()
        gold.arc(7, -65, 1.8, 0, math.tau); gold.set_source_rgba(*PIG_CRIMSON_GLOW, 0.98); gold.fill()
    elif role == "bram":
        gold.arc(8, -66, 5.2, 0, math.tau); gold.set_source_rgba(*PIG_TEAL_BRIGHT, 0.98); gold.fill()
        ink.arc(8, -66, 5.2, 0, math.tau); ink.set_source_rgba(*INK_DARK, 0.92); ink.set_line_width(1.6); ink.stroke()
    else:
        ink.arc(4, -65, 6.8, 0, math.tau); ink.set_source_rgba(0.03, 0.025, 0.02, 0.98); ink.fill()
        gold.arc(7, -66, 1.6, 0, math.tau); gold.set_source_rgba(*GOLD_LIGHT, 0.98); gold.fill()

    # Extended arm holding detailed miniature spark-pistol / blunderbuss
    stroke_tapered_curve(ink, [(6, -46), (22, -48), (30, -49)], 7.0, 5.5, 4.2, color=INK_DARK)
    stroke_ink_polyline(ink, [(28, -50), (46, -51)], width=4.8 if role == "bram" else 3.6, color=INK_DARK)
    stroke_ink_polyline(ink, [(28, -48), (27, -41)], width=3.2, color=INK_DARK)
    draw_star_diamond(gold, 50, -51, 8.0, 2.0, points=4, fill_rgba=(*GOLD_LIGHT, 0.98))

    # Extended opposite hand holding swinging CAGE LANTERN!
    lx, ly = 18, -28
    stroke_ink_polyline(ink, [(6, -40), (lx, ly - 9)], width=1.8, color=INK_DARK)
    gold.rectangle(lx - 4.8, ly - 6, 9.6, 12.5)
    gold.set_source(gold_linear_pattern(lx - 4, ly - 6, lx + 4, ly + 6, 0.98)); gold.fill()
    ink.rectangle(lx - 5.5, ly - 6.5, 11.0, 13.5)
    ink.set_source_rgba(*INK_DARK, 0.95); ink.set_line_width(1.5); ink.stroke()
    stroke_ink_polyline(ink, [(lx, ly - 6.5), (lx, ly + 7.0)], width=1.0, color=INK_DARK)

    for ctx in (ink, wash, gold):
        ctx.restore()


def build_page_3_errantes() -> Image.Image:
    rng = np.random.default_rng(303)
    parch, tooth = build_parchment_canvas(CODEX_W, CODEX_H, seed=303)
    ink_s, ink = new_cairo_surface(CODEX_W, CODEX_H)
    wash_s, wash = new_cairo_surface(CODEX_W, CODEX_H)
    gold_s, gold = new_cairo_surface(CODEX_W, CODEX_H)

    ix0, iy0, ix1, iy1 = draw_codex_frame(ink, gold, rng, [8, 2, 9, 4, 3, 8, 1, 9, 0, 2], accent=PIG_TEAL_BRIGHT)
    scx, scy = (ix0 + ix1) * 0.5 + 34.0, (iy0 + iy1) * 0.5 + 24.0

    for c in (ink, wash):
        c.save(); c.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); c.clip()

    bg_g = cairo.RadialGradient(scx, scy, 40, scx, scy, 650)
    bg_g.add_color_stop_rgba(0.0, 0.06, 0.045, 0.10, 0.95)
    bg_g.add_color_stop_rgba(0.32, *PIG_INDIGO, 0.72)
    bg_g.add_color_stop_rgba(0.72, *PIG_TEAL, 0.40)
    bg_g.add_color_stop_rgba(1.0, *INK_UMBER, 0.28)
    wash.set_source(bg_g); wash.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); wash.fill()

    ink.save(); ink.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); ink.clip()
    hatch_box_clipped(ink, (ix0, iy0, ix1, iy1), spacing=8.0, angle_deg=-36, color=INK_DARK, alpha=0.28)
    ink.restore()

    def spiral_pt(t: float, rad_offset: float = 0.0) -> tuple[float, float]:
        theta = math.radians(-192) + t * math.tau * 2.15
        rx = 528.0 * (1.0 - t * 0.85) + rad_offset
        ry = 294.0 * (1.0 - t * 0.83) + rad_offset * 0.66
        return (scx + math.cos(theta) * rx, scy + math.sin(theta) * ry)

    steps = 156
    band_outer, band_inner = [], []
    for i in range(steps + 1):
        t = i / steps
        half_w = 56.0 * (1.0 - t * 0.44)
        band_outer.append(spiral_pt(t, half_w))
        band_inner.append(spiral_pt(t, -half_w))

    # Carve terraced cliff drop shadows ON `wash` BEFORE the bright parchment walkway!
    shadow_poly = [(p[0], p[1] + 18.0) for p in band_outer] + list(reversed([(p[0], p[1] + 18.0) for p in band_inner]))
    wash.new_path(); wash.move_to(*shadow_poly[0])
    for p in shadow_poly[1:]:
        wash.line_to(*p)
    wash.close_path(); wash.set_source_rgba(0.05, 0.04, 0.06, 0.85); wash.fill()

    ribbon = band_outer + list(reversed(band_inner))
    wash.new_path(); wash.move_to(*ribbon[0])
    for p in ribbon[1:]:
        wash.line_to(*p)
    wash.close_path(); wash.set_source_rgba(0.93, 0.85, 0.68, 0.96); wash.fill()

    # Flagstone stairs + rune way-markers along spiral corridor!
    for i in range(0, steps, 4):
        t = i / steps
        po, pi = band_outer[i], band_inner[i]
        stroke_ink_polyline(ink, [po, pi], width=1.15, color=INK_SEPIA, alpha=0.52)
        if i % 12 == 4 and t < 0.84:
            mx, my = (po[0] + pi[0]) * 0.5, (po[1] + pi[1]) * 0.5
            draw_glyph(ink, [8, 2, 4, 9, 3, 1][(i // 12) % 6], mx, my, 21.0 * (1.0 - t * 0.3), color=INK_UMBER, alpha=0.58)
        if i % 16 == 8 and t < 0.86:
            mx, my = (po[0] + pi[0]) * 0.5, (po[1] + pi[1]) * 0.5
            gold.arc(mx, my, 2.3, 0, math.tau); gold.set_source_rgba(*GOLD_LIGHT, 0.82); gold.fill()
        # Subtle carved masonry step risers across alternating segments
        if i % 8 == 0 and t < 0.82:
            stroke_ink_polyline(ink, [po, pi], width=2.2, color=INK_DARK, alpha=0.35)

    stroke_ink_polyline(ink, band_outer, width=4.2, color=INK_DARK, alpha=0.96, rng=rng, amp=0.65, incise_highlight=True)
    stroke_ink_polyline(ink, band_inner, width=3.6, color=INK_DARK, alpha=0.94, rng=rng, amp=0.65)
    mid_thread = [((band_outer[i][0] + band_inner[i][0]) * 0.5, (band_outer[i][1] + band_inner[i][1]) * 0.5)
                  for i in range(0, steps, 2)]
    gold.save(); gold.set_dash([5.0, 9.0]); gold.set_source_rgba(*GOLD_MID, 0.65); gold.set_line_width(1.6)
    gold.move_to(*mid_thread[0])
    for p in mid_thread[1:]:
        gold.line_to(*p)
    gold.stroke(); gold.restore()

    # Subtle stalactites & root wisps along outer cavern corners
    for sx, sy, w_s, h_s in [(ix0 + 38, iy0 - 2, 42, 118), (ix0 + 102, iy0 - 2, 30, 82),
                             (ix1 - 46, iy0 - 2, 46, 126), (ix1 - 118, iy0 - 2, 28, 76)]:
        draw_jagged_stalactite(ink, rng, sx, sy, w_s, h_s)

    # Deep layered subterranean CAVERN MAW at spiral heart (concentric rock depth, NO flat sticker!)
    maw_rings = [
        (1.06, (0.14, 0.12, 0.16), 0.90, True),
        (0.84, (0.09, 0.075, 0.11), 0.95, False),
        (0.62, (0.055, 0.042, 0.078), 0.98, False),
        (0.42, (0.025, 0.018, 0.038), 1.00, False),
    ]
    base_maw = [
        (-86, 44), (-82, -6), (-58, -48), (-22, -68), (8, -60),
        (42, -70), (74, -36), (86, 8), (80, 46), (34, 52), (-32, 50),
    ]
    for sc, col, a, is_outer in maw_rings:
        rpts = [(scx + ox * sc, scy + oy * sc + (1.0 - sc) * 14.0) for ox, oy in base_maw]
        ink.new_path(); ink.move_to(*rpts[0])
        for p in rpts[1:]:
            ink.line_to(*p)
        ink.close_path()
        ink.set_source_rgba(*col, a); ink.fill_preserve()
        if is_outer:
            ink.save(); ink.clip()
            hatch_box_clipped(ink, (scx - 95, scy - 80, scx + 95, scy + 62),
                              spacing=5.2, angle_deg=-42, color=INK_IVORY, alpha=0.14, cross=True)
            ink.restore()
            ink.set_source_rgba(*INK_DARK, 0.96); ink.set_line_width(2.8); ink.stroke()
        else:
            ink.set_source_rgba(*INK_IVORY, 0.14 + (1.0 - sc) * 0.10); ink.set_line_width(1.2); ink.stroke()

    # Subtle radial rock strata cracks & layered stalactites framing deep cave throat
    for cx_s, cy_s, w_s, h_s, inv in [
        (-48, -56, 24, 40, False), (-12, -60, 26, 48, False), (28, -58, 22, 38, False),
        (56, -34, 18, 32, False), (-42, 46, 26, 30, True), (44, 46, 28, 32, True),
    ]:
        draw_jagged_stalactite(ink, rng, scx + cx_s, scy + cy_s, w_s, h_s, invert=inv)
    # Soft violet abyssal mist haze inside inner throat + eerie recessed eye slits
    mg_maw = cairo.RadialGradient(scx, scy + 12, 4, scx, scy + 12, 48)
    mg_maw.add_color_stop_rgba(0.0, *PIG_VIOLET, 0.34)
    mg_maw.add_color_stop_rgba(1.0, *PIG_VIOLET, 0.0)
    wash.set_source(mg_maw); wash.arc(scx, scy + 12, 48, 0, math.tau); wash.fill()
    for side in (-1, 1):
        gold.new_path()
        gold.move_to(scx + side * 4.5, scy + 10)
        gold.line_to(scx + side * 14.5, scy + 5.5)
        gold.line_to(scx + side * 11.0, scy + 12.0)
        gold.close_path(); gold.set_source_rgba(*PIG_VIOLET_PALE, 0.88); gold.fill()

    # Carved Gothic Entry Archway capping outer-left spiral start (echoing Page 1's manor door!)
    ex_o, ey_o = band_outer[0]
    ex_i, ey_i = band_inner[0]
    ex_c = (ex_o + ex_i) * 0.5
    ey_base = max(ey_o, ey_i) + 2.0
    arch_w = abs(ex_i - ex_o) * 0.56
    # Shadow ground plinth behind doorway
    ink.new_path()
    ink.move_to(ex_c - arch_w - 18, ey_base + 4)
    ink.line_to(ex_c - arch_w - 18, ey_base - 96)
    ink.line_to(ex_c, ey_base - 142)
    ink.line_to(ex_c + arch_w + 18, ey_base - 96)
    ink.line_to(ex_c + arch_w + 18, ey_base + 4)
    ink.close_path()
    ink.set_source_rgba(0.14, 0.10, 0.08, 0.96); ink.fill_preserve()
    ink.save(); ink.clip()
    for by in np.arange(ey_base - 120, ey_base, 18):
        stroke_ink_polyline(ink, [(ex_c - arch_w - 20, by), (ex_c + arch_w + 20, by)],
                            width=1.0, color=INK_IVORY, alpha=0.18)
    ink.restore()
    ink.set_source_rgba(*INK_DARK, 0.98); ink.set_line_width(2.8); ink.stroke()
    # Warm golden pointed gothic portal opening onto the spiral start
    gold.new_path()
    gold.move_to(ex_c - arch_w * 0.58, ey_base + 2)
    gold.line_to(ex_c - arch_w * 0.58, ey_base - 56)
    gold.curve_to(ex_c - arch_w * 0.52, ey_base - 92, ex_c - arch_w * 0.12, ey_base - 108, ex_c, ey_base - 114)
    gold.curve_to(ex_c + arch_w * 0.12, ey_base - 108, ex_c + arch_w * 0.52, ey_base - 92, ex_c + arch_w * 0.58, ey_base - 56)
    gold.line_to(ex_c + arch_w * 0.58, ey_base + 2); gold.close_path()
    eg = cairo.LinearGradient(ex_c, ey_base - 114, ex_c, ey_base)
    eg.add_color_stop_rgba(0.0, *GOLD_LIGHT, 0.92)
    eg.add_color_stop_rgba(0.55, *GOLD_MID, 0.45)
    eg.add_color_stop_rgba(1.0, *PIG_OCHRE, 0.15)
    gold.set_source(eg); gold.fill()
    ink.new_path()
    ink.move_to(ex_c - arch_w * 0.60, ey_base + 2)
    ink.line_to(ex_c - arch_w * 0.60, ey_base - 56)
    ink.curve_to(ex_c - arch_w * 0.54, ey_base - 94, ex_c - arch_w * 0.12, ey_base - 110, ex_c, ey_base - 116)
    ink.curve_to(ex_c + arch_w * 0.12, ey_base - 110, ex_c + arch_w * 0.54, ey_base - 94, ex_c + arch_w * 0.60, ey_base - 56)
    ink.line_to(ex_c + arch_w * 0.60, ey_base + 2)
    ink.set_source_rgba(*GOLD_MID, 0.85); ink.set_line_width(2.0); ink.stroke()
    # Keystone diamond + stepped threshold sill
    draw_star_diamond(gold, ex_c, ey_base - 122, 6.8, 2.2, fill_rgba=(*GOLD_LIGHT, 0.95))
    stroke_ink_polyline(ink, [(ex_c - arch_w - 22, ey_base + 2), (ex_c + arch_w + 22, ey_base + 2)],
                        width=3.6, color=INK_DARK, incise_highlight=True)

    # THREE ERRANTES in clear narrative descending progression with depth scaling!
    bx, by = spiral_pt(0.08, 0.0)
    sx, sy = spiral_pt(0.32, 0.0)
    nx, ny = spiral_pt(0.56, 0.0)
    draw_errante_pilgrim(ink, wash, gold, bx, by + 26, 1.15, 1, "bram")
    draw_errante_pilgrim(ink, wash, gold, sx, sy + 24, 1.02, -1, "sera")
    draw_errante_pilgrim(ink, wash, gold, nx, ny + 22, 0.92, 1, "nilo")

    draw_ink_splatter(ink, rng, scx, scy, 380, 48, color=INK_DARK, max_r=2.0, alpha=0.32)
    for c in (ink, wash):
        c.restore()
    return finalize_codex_page(parch, tooth, ink_s, wash_s, gold_s, glow_tint=GOLD_MID, glow_strength=0.58, seed=303)


# ---------------------------------------------------------------------------
# CODEX PAGE 4: EL PACTO (Horned Ouroboros, Detailed Weapons & 3/4 Chest)
# ---------------------------------------------------------------------------
def build_page_4_pacto() -> Image.Image:
    rng = np.random.default_rng(404)
    parch, tooth = build_parchment_canvas(CODEX_W, CODEX_H, seed=404)
    ink_s, ink = new_cairo_surface(CODEX_W, CODEX_H)
    wash_s, wash = new_cairo_surface(CODEX_W, CODEX_H)
    gold_s, gold = new_cairo_surface(CODEX_W, CODEX_H)

    ix0, iy0, ix1, iy1 = draw_codex_frame(ink, gold, rng, [5, 7, 3, 9, 8, 5, 1, 3, 7, 6], accent=GOLD_MID)
    cx, cy = (ix0 + ix1) * 0.5, (iy0 + iy1) * 0.5 - 8.0

    for c in (ink, wash):
        c.save(); c.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); c.clip()

    mg = cairo.RadialGradient(cx, cy, 24, cx, cy, 430)
    mg.add_color_stop_rgba(0.0, *GOLD_LIGHT, 0.48)
    mg.add_color_stop_rgba(0.42, *PIG_OCHRE, 0.25)
    mg.add_color_stop_rgba(0.76, *PIG_INDIGO, 0.30)
    mg.add_color_stop_rgba(1.0, *INK_UMBER, 0.38)
    wash.set_source(mg); wash.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); wash.fill()

    bridge_y = iy1 - 50.0
    stroke_ink_polyline(ink, [(ix0 + 18, bridge_y), (ix1 - 18, bridge_y)], width=2.8, color=INK_DARK, incise_highlight=True)
    stroke_ink_polyline(ink, [(ix0 + 18, bridge_y + 14), (ix1 - 18, bridge_y + 14)], width=1.6, color=INK_SEPIA)

    # Ornate arched niche frames left & right with subtle gothic tracery
    for nx_c in (ix0 + 148.0, ix1 - 148.0):
        wash.set_source_rgba(*PIG_INDIGO, 0.20)
        wash.rectangle(nx_c - 102, iy0 + 36, 204, bridge_y - iy0 - 52); wash.fill()
        stroke_ink_polyline(ink, [
            (nx_c - 106, iy0 + 36), (nx_c, iy0 + 10), (nx_c + 106, iy0 + 36),
            (nx_c + 106, bridge_y - 14), (nx_c - 106, bridge_y - 14),
        ], width=2.8, color=INK_DARK, closed=True, incise_highlight=True)
        stroke_ink_polyline(ink, [
            (nx_c - 98, iy0 + 42), (nx_c, iy0 + 19), (nx_c + 98, iy0 + 42),
            (nx_c + 98, bridge_y - 22), (nx_c - 98, bridge_y - 22),
        ], width=1.2, color=GOLD_MID, alpha=0.68, closed=True)
        draw_star_diamond(gold, nx_c, iy0 + 28, 7.0, 2.2, fill_rgba=(*GOLD_LIGHT, 0.92))

    # Fine 32-point astrolabe sunburst behind compass
    for i in range(32):
        a = i * math.tau / 32.0
        r0, r1 = 112.0, (206.0 if i % 4 == 0 else (172.0 if i % 2 == 0 else 148.0))
        ink.set_source_rgba(*INK_SEPIA, 0.56 if i % 4 == 0 else 0.30)
        ink.set_line_width(1.6 if i % 4 == 0 else 0.85)
        ink.move_to(cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        ink.line_to(cx + math.cos(a) * r1, cy + math.sin(a) * r1); ink.stroke()

    # Horned Ouroboros Serpent biting its tapered tail!
    ouro_r = 186.0
    wash.save(); wash.arc(cx, cy, ouro_r, 0, math.tau)
    wash.set_source_rgba(*PIG_TEAL, 0.60); wash.set_line_width(24.0); wash.stroke(); wash.restore()
    for rr_o in (ouro_r + 12.5, ouro_r - 12.5):
        ink.arc(cx, cy, rr_o, 0, math.tau); ink.set_source_rgba(*INK_DARK, 0.96); ink.set_line_width(2.4); ink.stroke()
    for i in range(44):
        a = i * math.tau / 44.0
        if abs(a - math.pi * 1.5) < 0.25:
            continue
        sx, sy = cx + math.cos(a) * ouro_r, cy + math.sin(a) * ouro_r
        draw_star_diamond(ink, sx, sy, 9.6, 5.4, points=4, angle=a,
                          fill_rgba=((*GOLD_MID, 0.78) if i % 2 == 0 else (*INK_DARK, 0.45)),
                          stroke_rgba=(*INK_DARK, 0.85), lw=1.0)
    # Sleek fierce mythic dragon-serpent profile biting its tapered tail at 12 o'clock!
    hx, hy = cx, cy - ouro_r
    # Tapered coiled tail end gripped inside jaws
    tail_pts = cubic_pts((hx + 16, hy + 2), (hx + 34, hy + 4), (hx + 52, hy + 12), (hx + 66, hy + 18), 12)
    stroke_tapered_curve(ink, tail_pts, 4.8, 7.6, 11.2, color=INK_DARK)
    # Swept-back angular obsidian crest horns & neck spines
    for hs, dx_tip, dy_tip, wm in [(-1, -56, -28, 4.2), (1, -46, -14, 3.2)]:
        h_pts = cubic_pts((hx - 14, hy + hs * 8), (hx - 28, hy + dy_tip * 0.65),
                          (hx - 42, hy + dy_tip * 0.92), (hx + dx_tip, hy + dy_tip), 14)
        stroke_tapered_curve(ink, h_pts, 7.0, wm, 0.6, color=INK_DARK)
        stroke_ink_polyline(gold, h_pts[:10], width=1.1, color=GOLD_MID, alpha=0.75)
    # Sharp elongated skull silhouette + fierce lower jaw
    upper_jaw = [
        (hx - 30, hy - 8), (hx - 14, hy - 18), (hx + 12, hy - 19), (hx + 40, hy - 9),
        (hx + 46, hy - 3), (hx + 30, hy - 1), (hx + 14, hy - 4), (hx + 2, hy + 1),
        (hx - 26, hy + 4),
    ]
    ink.new_path(); ink.move_to(*upper_jaw[0])
    for p in upper_jaw[1:]:
        ink.line_to(*p)
    ink.close_path(); ink.set_source_rgba(0.055, 0.04, 0.035, 1.0); ink.fill_preserve()
    ink.set_source_rgba(*GOLD_MID, 0.92); ink.set_line_width(1.6); ink.stroke()

    lower_jaw = [(hx - 20, hy + 5), (hx + 10, hy + 6), (hx + 36, hy + 12), (hx + 26, hy + 18), (hx - 8, hy + 15)]
    ink.new_path(); ink.move_to(*lower_jaw[0])
    for p in lower_jaw[1:]:
        ink.line_to(*p)
    ink.close_path(); ink.set_source_rgba(0.055, 0.04, 0.035, 1.0); ink.fill_preserve()
    ink.set_source_rgba(*GOLD_MID, 0.86); ink.set_line_width(1.4); ink.stroke()
    # Gold brow filigree + curved razor fangs + narrow glowing slit eye (NO cute dot eye!)
    stroke_ink_polyline(gold, [(hx - 16, hy - 11), (hx + 6, hy - 13), (hx + 26, hy - 7)], width=1.1, color=GOLD_MID, alpha=0.82)
    for fx_t, fy_t, dy_t in [(hx + 24, hy - 2, 7.5), (hx + 34, hy - 3, 6.5), (hx + 28, hy + 11, -5.5)]:
        gold.new_path(); gold.move_to(fx_t - 2.0, fy_t); gold.line_to(fx_t + 2.0, fy_t); gold.line_to(fx_t + 0.5, fy_t + dy_t); gold.close_path()
        gold.set_source_rgba(*INK_IVORY, 0.96); gold.fill()
    gold.new_path()
    gold.move_to(hx - 2, hy - 9.0); gold.line_to(hx + 11, hy - 11.5); gold.line_to(hx + 7, hy - 6.8)
    gold.close_path(); gold.set_source_rgba(*GOLD_LIGHT, 0.99); gold.fill()
    # Crown star floating cleanly above serpent head
    draw_star_diamond(gold, cx, cy - ouro_r - 36.0, 12.0, 3.6, points=4, fill_rgba=(*GOLD_LIGHT, 0.96))

    for ang in (0.0, math.pi * 0.5, math.pi):
        lx, ly = cx + math.cos(ang) * (ouro_r + 38.0), cy + math.sin(ang) * (ouro_r + 38.0)
        draw_glyph(gold, 9, lx, ly, 36.0, color=INK_DARK, alpha=0.95, accent=GOLD_LIGHT)

    # Inner compass rings + glyphs + 8-point star
    for rr, lw, col in [(146.0, 2.2, INK_DARK), (118.0, 1.5, GOLD_MID), (96.0, 2.4, INK_DARK)]:
        ink.arc(cx, cy, rr, 0, math.tau); ink.set_source_rgba(*col, 0.88); ink.set_line_width(lw); ink.stroke()
    for i in range(8):
        a = i * math.tau / 8.0 + math.pi / 8.0
        draw_glyph(ink, [0, 3, 5, 7, 1, 8, 2, 4][i], cx + math.cos(a) * 132.0, cy + math.sin(a) * 132.0, 19.0, color=INK_DARK)
    draw_star_diamond(ink, cx, cy, 108.0, 36.0, points=8,
                      fill_rgba=(*PIG_INDIGO_DEEP, 0.94), stroke_rgba=(*GOLD_MID, 0.88), lw=1.5)

    # Crossed blacksmith hammer behind anvil + ornate anvil with ember runes!
    stroke_ink_polyline(ink, [(cx - 32, cy - 18), (cx + 42, cy + 54)], width=6.5, color=INK_UMBER)
    ink.save(); ink.translate(cx - 34, cy - 20); ink.rotate(-0.78)
    ink.rectangle(-18, -10, 36, 20); ink.set_source_rgba(*INK_DARK, 0.95); ink.fill()
    ink.set_source_rgba(*GOLD_MID, 0.72); ink.set_line_width(1.2); ink.stroke(); ink.restore()

    anvil_pts = [
        (cx - 48, cy + 56), (cx + 48, cy + 56), (cx + 34, cy + 36), (cx + 22, cy + 32),
        (cx + 24, cy + 16), (cx + 58, cy + 8), (cx - 56, cy + 8), (cx - 24, cy + 16),
        (cx - 22, cy + 32), (cx - 34, cy + 36),
    ]
    ink.new_path(); ink.move_to(*anvil_pts[0])
    for p in anvil_pts[1:]:
        ink.line_to(*p)
    ink.close_path(); ink.set_source_rgba(*INK_DARK, 0.98); ink.fill_preserve()
    ink.set_source_rgba(*GOLD_MID, 0.78); ink.set_line_width(1.6); ink.stroke()

    for sc, col_top, col_bot in [(1.0, PIG_CRIMSON_GLOW, GOLD_MID), (0.68, GOLD_MID, GOLD_LIGHT), (0.38, GOLD_LIGHT, INK_IVORY)]:
        fl = cubic_pts((cx, cy - 88 * sc), (cx - 18 * sc, cy - 52 * sc), (cx - 46 * sc, cy - 18 * sc), (cx - 26 * sc, cy + 8), 20)
        fr = cubic_pts((cx, cy - 88 * sc), (cx + 20 * sc, cy - 50 * sc), (cx + 44 * sc, cy - 14 * sc), (cx + 26 * sc, cy + 8), 20)
        fg = cairo.LinearGradient(cx, cy - 88 * sc, cx, cy + 8)
        fg.add_color_stop_rgba(0.0, *col_top, 0.96); fg.add_color_stop_rgba(1.0, *col_bot, 0.98)
        gold.new_path(); gold.move_to(*fl[0])
        for p in fl[1:] + list(reversed(fr)):
            gold.line_to(*p)
        gold.close_path(); gold.set_source(fg); gold.fill()
    fl = cubic_pts((cx, cy - 88), (cx - 18, cy - 52), (cx - 46, cy - 18), (cx - 26, cy + 8), 20)
    fr = cubic_pts((cx, cy - 88), (cx + 20, cy - 50), (cx + 44, cy - 14), (cx + 26, cy + 8), 20)
    stroke_ink_polyline(ink, fl + list(reversed(fr)), width=1.8, color=INK_DARK, alpha=0.88, closed=True)
    for spx, spy in [(cx - 18, cy - 92), (cx + 16, cy - 102), (cx + 4, cy - 114)]:
        draw_star_diamond(gold, spx, spy, 4.2, 1.4, fill_rgba=(*GOLD_LIGHT, 0.95))

    # Left Wing — Engraved antique weapon silhouettes!
    lx_c = ix0 + 148.0
    def draw_engraved_weapon(wx: float, wy: float, kind: str) -> None:
        ink.save(); gold.save()
        ink.translate(wx, wy); gold.translate(wx, wy)
        ink.set_source_rgba(*INK_DARK, 0.96)
        if kind == "pistol":
            ink.new_path(); ink.move_to(-52, 22); ink.curve_to(-46, 2, -32, -2, -20, -2)
            ink.line_to(-20, -12); ink.line_to(50, -12); ink.line_to(50, 1); ink.line_to(-16, 1)
            ink.line_to(-28, 10); ink.line_to(-40, 26); ink.close_path(); ink.fill()
            gold.rectangle(-16, -11, 18, 13); gold.set_source_rgba(*GOLD_MID, 0.95); gold.fill()
            draw_star_diamond(gold, 58, -5, 7.2, 2.0, fill_rgba=(*GOLD_LIGHT, 0.98))
        elif kind == "rifle":
            ink.new_path(); ink.move_to(-72, 12); ink.line_to(-32, 0); ink.line_to(72, -1)
            ink.line_to(72, -8); ink.line_to(-30, -8); ink.line_to(-44, -2); ink.line_to(-70, 2); ink.close_path(); ink.fill()
            ink.rectangle(-18, -16, 30, 6); ink.fill()
            gold.move_to(-6, -4.5); gold.line_to(62, -4.5)
            gold.set_source_rgba(*PIG_TEAL_BRIGHT, 0.98); gold.set_line_width(2.4); gold.stroke()
        elif kind == "staff":
            stroke_tapered_curve(ink, [(-66, 6), (-18, -2), (38, -2)], 5.0, 6.8, 8.2, color=INK_DARK)
            ink.arc(48, -2, 14.0, math.radians(-135), math.radians(135)); ink.set_line_width(3.2); ink.stroke()
            gold.arc(50, -2, 8.0, 0, math.tau); gold.set_source_rgba(*GOLD_LIGHT, 0.98); gold.fill()
        elif kind == "crossbow":
            stroke_ink_polyline(ink, [(-58, 0), (48, 0)], width=5.4, color=INK_DARK)
            for sc_y in (1.0, 0.72):
                bpts = cubic_pts((22, -38 * sc_y), (44, -12 * sc_y), (44, 12 * sc_y), (22, 38 * sc_y), 18)
                stroke_ink_polyline(ink, bpts, width=3.8, color=INK_DARK)
            stroke_ink_polyline(gold, [(22, -36), (-18, 0), (22, 36)], width=1.4, color=GOLD_LIGHT)
            draw_star_diamond(gold, 56, 0, 6.5, 2.0, fill_rgba=(*GOLD_LIGHT, 0.96))
        else:
            ink.new_path(); ink.move_to(-52, 24); ink.curve_to(-44, 4, -28, 0, -18, 0)
            ink.line_to(-18, -12); ink.line_to(56, -12); ink.line_to(62, -4); ink.line_to(52, 2)
            ink.line_to(26, 2); ink.line_to(18, 9); ink.line_to(-22, 2); ink.line_to(-38, 26); ink.close_path(); ink.fill()
            gold.arc(-8, -6, 11.5, 0, math.tau); gold.set_source_rgba(*PIG_VIOLET_PALE, 0.96); gold.fill()
            gold.arc(54, -18, 6.8, math.radians(-115), math.radians(115)); gold.set_line_width(2.0); gold.stroke()
        ink.restore(); gold.restore()

    for idx, wkind in enumerate(["pistol", "rifle", "staff", "crossbow", "revolver"]):
        wy = iy0 + 100 + idx * 78.0
        draw_engraved_weapon(lx_c, wy, wkind)
        if idx < 4:
            stroke_ink_polyline(ink, [(lx_c - 72, wy + 39), (lx_c + 72, wy + 39)], width=1.1, color=GOLD_MID, alpha=0.62)
            draw_star_diamond(gold, lx_c, wy + 39, 4.8, 1.8, fill_rgba=(*GOLD_MID, 0.92))

    # Right Wing — Rising Memory Shards & 3/4 Engraved Treasure Chest!
    rx_c = ix1 - 148.0
    for dy_off, col in [(-90, PIG_VIOLET_PALE), (-20, GOLD_LIGHT)]:
        arc_p = cubic_pts((rx_c - 18, iy0 + 250 + dy_off), (rx_c - 95, iy0 + 165 + dy_off),
                          (cx + 150, cy - 110), (cx + 42, cy - 28), 32)
        gold.save(); gold.set_dash([4.0, 8.0]); gold.set_source_rgba(*col, 0.72); gold.set_line_width(1.6)
        gold.move_to(*arc_p[0])
        for p in arc_p[1:]:
            gold.line_to(*p)
        gold.stroke(); gold.restore()

    for sx, sy, sr, ang in [(rx_c, iy0 + 138, 36.0, 0.0), (rx_c - 44, iy0 + 196, 22.0, -0.35),
                            (rx_c + 44, iy0 + 188, 20.0, 0.32), (rx_c - 12, iy0 + 242, 16.0, 0.12)]:
        gold.save(); ink.save(); gold.translate(sx, sy); ink.translate(sx, sy); gold.rotate(ang); ink.rotate(ang)
        pts = [(0, -sr), (sr * 0.44, -sr * 0.15), (sr * 0.28, sr * 0.78), (0, sr * 0.96), (-sr * 0.34, sr * 0.62), (-sr * 0.42, -sr * 0.20)]
        gold.new_path(); gold.move_to(*pts[0])
        for p in pts[1:]:
            gold.line_to(*p)
        gold.close_path()
        sg = cairo.LinearGradient(-sr * 0.4, -sr, sr * 0.4, sr)
        sg.add_color_stop_rgba(0.0, *INK_IVORY, 0.96); sg.add_color_stop_rgba(0.45, *PIG_VIOLET_PALE, 0.96); sg.add_color_stop_rgba(1.0, *PIG_VIOLET, 0.94)
        gold.set_source(sg); gold.fill()
        ink.new_path(); ink.move_to(*pts[0])
        for p in pts[1:]:
            ink.line_to(*p)
        ink.close_path(); ink.set_source_rgba(*INK_DARK, 0.92); ink.set_line_width(1.8); ink.stroke()
        stroke_ink_polyline(ink, [(0, -sr), (0, sr * 0.96)], width=1.0, color=INK_IVORY, alpha=0.68)
        gold.restore(); ink.restore()

    # Heroic 3/4 antique ink Treasure Chest with arched planks & spilling embossed coins!
    cy_c = bridge_y - 62.0
    # Open curved lid interior
    ink.new_path()
    ink.move_to(rx_c - 64, cy_c - 22); ink.line_to(rx_c - 48, cy_c - 74)
    ink.curve_to(rx_c - 10, cy_c - 90, rx_c + 44, cy_c - 86, rx_c + 64, cy_c - 58)
    ink.line_to(rx_c + 56, cy_c - 20); ink.close_path()
    ink.set_source_rgba(0.11, 0.07, 0.045, 0.96); ink.fill_preserve()
    ink.set_source_rgba(*GOLD_MID, 0.65); ink.set_line_width(1.8); ink.stroke()
    # Crisp stamped/beveled gold sovereign coin hoard (layered ellipses with ink edges!)
    coin_spots = [
        (-42, -16, 9.5, 0.62), (-24, -18, 9.8, 0.58), (-6, -20, 10.2, 0.60), (14, -18, 9.6, 0.58), (32, -16, 9.2, 0.62),
        (-34, -24, 9.2, 0.60), (-14, -27, 10.0, 0.62), (6, -26, 9.6, 0.58), (24, -23, 9.0, 0.62),
        (-22, -33, 9.0, 0.64), (-2, -34, 9.4, 0.60), (16, -31, 8.8, 0.64),
    ]
    for dx_c, dy_c, rr, sy_c in coin_spots:
        cx_k, cy_k = rx_c + dx_c, cy_c + dy_c
        # Thick dark-gold coin rim side
        ink.save(); ink.translate(cx_k, cy_k + 3.0); ink.scale(1.0, sy_c)
        ink.arc(0, 0, rr, 0, math.tau); ink.set_source_rgba(*GOLD_DARK, 0.98); ink.fill_preserve()
        ink.set_source_rgba(*INK_DARK, 0.92); ink.set_line_width(1.3); ink.stroke(); ink.restore()
        # Top stamped gold face
        gold.save(); gold.translate(cx_k, cy_k); gold.scale(1.0, sy_c)
        gold.arc(0, 0, rr, 0, math.tau)
        gold.set_source(gold_linear_pattern(-rr, -rr, rr, rr, 0.99)); gold.fill()
        gold.restore()
        ink.save(); ink.translate(cx_k, cy_k); ink.scale(1.0, sy_c)
        ink.arc(0, 0, rr, 0, math.tau); ink.set_source_rgba(*INK_DARK, 0.90); ink.set_line_width(1.3); ink.stroke()
        ink.arc(0, 0, rr * 0.62, 0, math.tau); ink.set_source_rgba(*GOLD_DARK, 0.72); ink.set_line_width(0.9); ink.stroke()
        ink.restore()
    # Front planked face + right perspective bevel side
    wash.set_source_rgba(*INK_UMBER, 0.90); wash.rectangle(rx_c - 62, cy_c - 14, 102, 56); wash.fill()
    wash.set_source_rgba(*INK_DARK, 0.76)
    wash.new_path(); wash.move_to(rx_c + 40, cy_c - 14); wash.line_to(rx_c + 66, cy_c - 26)
    wash.line_to(rx_c + 66, cy_c + 28); wash.line_to(rx_c + 40, cy_c + 42); wash.close_path(); wash.fill()
    # Horizontal timber planks & vertical iron straps
    stroke_ink_polyline(ink, [(rx_c - 62, cy_c - 14), (rx_c + 40, cy_c - 14), (rx_c + 40, cy_c + 42), (rx_c - 62, cy_c + 42)],
                        width=2.6, color=INK_DARK, closed=True)
    stroke_ink_polyline(ink, [(rx_c + 40, cy_c - 14), (rx_c + 66, cy_c - 26), (rx_c + 66, cy_c + 28), (rx_c + 40, cy_c + 42)],
                        width=2.4, color=INK_DARK, closed=True)
    for py in (cy_c + 4, cy_c + 22):
        stroke_ink_polyline(ink, [(rx_c - 60, py), (rx_c + 38, py)], width=1.1, color=INK_DARK, alpha=0.65)
    for sx_b in (rx_c - 42, rx_c + 18):
        ink.rectangle(sx_b - 5, cy_c - 14, 10, 56); ink.set_source_rgba(*INK_DARK, 0.96); ink.fill()
        for ry in (cy_c - 6, cy_c + 32):
            gold.arc(sx_b, ry, 2.0, 0, math.tau); gold.set_source_rgba(*GOLD_LIGHT, 0.9); gold.fill()
    # Brass lockplate
    gold.rectangle(rx_c - 20, cy_c - 16, 18, 22)
    gold.set_source(gold_linear_pattern(rx_c - 20, cy_c - 16, rx_c - 2, cy_c + 6, 0.98)); gold.fill()
    ink.rectangle(rx_c - 20, cy_c - 16, 18, 22); ink.set_source_rgba(*INK_DARK, 0.95); ink.set_line_width(1.5); ink.stroke()
    ink.arc(rx_c - 11, cy_c - 5, 2.8, 0, math.tau); ink.fill()

    draw_ink_splatter(ink, rng, cx, cy, 340, 42, color=INK_DARK, max_r=1.8, alpha=0.28)
    for c in (ink, wash):
        c.restore()
    return finalize_codex_page(parch, tooth, ink_s, wash_s, gold_s, glow_tint=GOLD_MID, glow_strength=0.62, seed=404)


# ---------------------------------------------------------------------------
# PART 2: UI & ICON PACK (17 assets, 256x256 RGBA transparent!)
# ---------------------------------------------------------------------------
def apply_subtle_grain(rgba: np.ndarray, seed: int, strength: float = 0.018) -> np.ndarray:
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, strength, (*rgba.shape[:2], 1)).astype(np.float32)
    out = rgba.copy()
    mask = (rgba[:, :, 3:4] > 0.05).astype(np.float32)
    out[:, :, :3] = np.clip(out[:, :, :3] + noise * mask, 0.0, 1.0)
    return out


def composite_icon_layers(
    base_rgba: np.ndarray, glow_rgba: np.ndarray | None = None,
    top_rgba: np.ndarray | None = None,
    glow_sigma: float = 7.5, glow_strength: float = 0.72,
    glow_tint: tuple[float, float, float] | None = None,
    drop_shadow: bool = True, seed: int = 1,
) -> Image.Image:
    h, w, _ = base_rgba.shape
    canvas = np.zeros((h, w, 4), dtype=np.float32)
    if drop_shadow:
        sh_a = gaussian_filter(base_rgba[:, :, 3], sigma=5.5)
        sh_shifted = np.zeros_like(sh_a)
        sh_shifted[5:, 2:] = sh_a[:-5, :-2]
        sh = np.zeros((h, w, 4), dtype=np.float32)
        sh[:, :, :3] = (0.04, 0.025, 0.02)
        sh[:, :, 3] = np.clip(sh_shifted * 0.62, 0.0, 1.0)
        canvas = alpha_over(canvas, sh)

    if glow_rgba is not None:
        canvas = alpha_over(canvas, add_layer_bloom(glow_rgba, sigma=glow_sigma, strength=glow_strength, tint=glow_tint))
    canvas = alpha_over(canvas, base_rgba)
    if glow_rgba is not None:
        canvas = alpha_over(canvas, add_layer_bloom(glow_rgba, sigma=2.4, strength=glow_strength * 0.45, tint=None))
        canvas = alpha_over(canvas, glow_rgba)
    if top_rgba is not None:
        canvas = alpha_over(canvas, top_rgba)
    return rgba_to_pil(apply_subtle_grain(canvas, seed=seed, strength=0.015), mode="RGBA")


def draw_octagonal_frame_path(ctx: cairo.Context, cx: float, cy: float, r: float, cut: float = 0.24) -> None:
    c = r * (1.0 - cut)
    pts = [(cx - c, cy - r), (cx + c, cy - r), (cx + r, cy - c), (cx + r, cy + c),
           (cx + c, cy + r), (cx - c, cy + r), (cx - r, cy + c), (cx - r, cy - c)]
    ctx.new_path(); ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def _fill_and_ink(ctx: cairo.Context, fill, lw: float = 4.2, outline=INK_DARK, rim=None) -> None:
    if isinstance(fill, cairo.Pattern):
        ctx.set_source(fill)
    else:
        ctx.set_source_rgba(*fill)
    ctx.fill_preserve()
    if rim is not None:
        ctx.save(); ctx.set_source_rgba(*rim); ctx.set_line_width(lw + 3.0); ctx.stroke_preserve(); ctx.restore()
    ctx.set_source_rgba(*outline); ctx.set_line_width(lw); ctx.stroke()


def draw_hero_portrait(role: str) -> Image.Image:
    """Atmospheric dark-hooded gothic miniature human portraits in carved bronze frames."""
    s_base, ctx = new_cairo_surface(ICON_S, ICON_S)
    s_glow, glow = new_cairo_surface(ICON_S, ICON_S)
    s_top, top = new_cairo_surface(ICON_S, ICON_S)
    cx, cy = 128.0, 128.0

    # Ornate dark-bronze outer frame
    draw_octagonal_frame_path(ctx, cx, cy, 108.0, cut=0.22)
    ctx.set_source(gold_linear_pattern(24, 20, 232, 236, 1.0)); ctx.fill_preserve()
    ctx.set_source_rgba(*INK_DARK, 0.98); ctx.set_line_width(5.0); ctx.stroke()

    # Recessed dark vignette backing clipped strictly inside inner octagon!
    draw_octagonal_frame_path(ctx, cx, cy, 94.0, cut=0.22)
    bg_cols = {
        "nilo": ((0.24, 0.16, 0.08), (0.055, 0.04, 0.03)),
        "sera": ((0.24, 0.08, 0.12), (0.05, 0.035, 0.06)),
        "bram": ((0.08, 0.18, 0.20), (0.045, 0.035, 0.025)),
    }[role]
    bg_g = cairo.RadialGradient(cx, cy - 18, 10, cx, cy, 108)
    bg_g.add_color_stop_rgba(0.0, *bg_cols[0], 1.0); bg_g.add_color_stop_rgba(1.0, *bg_cols[1], 1.0)
    ctx.set_source(bg_g); ctx.fill_preserve()
    ctx.save(); ctx.clip()
    # Same clip for glow & top so gears/lantern glow never spill past frame edge!
    draw_octagonal_frame_path(glow, cx, cy, 94.0, cut=0.22); glow.save(); glow.clip()
    draw_octagonal_frame_path(top, cx, cy, 94.0, cut=0.22); top.save(); top.clip()

    ctx.set_source_rgba(*INK_IVORY, 0.06); ctx.set_line_width(1.2)
    for d in range(-180, 180, 10):
        ctx.move_to(cx + d, 20); ctx.line_to(cx + d - 120, 240)
    ctx.stroke()

    if role == "nilo":
        # Angular dramatic ochre rain-hood & cloak folds
        lg = cairo.RadialGradient(cx + 42, cy + 52, 4, cx + 28, cy + 36, 98)
        lg.add_color_stop_rgba(0.0, *GOLD_LIGHT, 0.72)
        lg.add_color_stop_rgba(0.50, *PIG_OCHRE_LIGHT, 0.22)
        lg.add_color_stop_rgba(1.0, *PIG_OCHRE, 0.0)
        glow.set_source(lg); glow.arc(cx + 28, cy + 36, 98, 0, math.tau); glow.fill()

        ctx.new_path()
        ctx.move_to(36, 240); ctx.line_to(56, 174); ctx.line_to(84, 144)
        ctx.line_to(172, 144); ctx.line_to(204, 176); ctx.line_to(220, 240); ctx.close_path()
        coat_g = cairo.LinearGradient(58, 144, 200, 226)
        coat_g.add_color_stop_rgba(0.0, 0.24, 0.16, 0.06, 1.0)
        coat_g.add_color_stop_rgba(0.58, *PIG_OCHRE, 1.0)
        coat_g.add_color_stop_rgba(1.0, *GOLD_LIGHT, 0.96)
        _fill_and_ink(ctx, coat_g, 4.0)
        stroke_ink_polyline(ctx, [(86, 168), (74, 228)], width=3.0, color=INK_DARK, alpha=0.6)

        # Draped charcoal collar scarf
        ctx.new_path(); ctx.move_to(74, 142); ctx.curve_to(108, 166, 152, 166, 180, 140)
        ctx.line_to(184, 166); ctx.curve_to(148, 188, 108, 190, 68, 166); ctx.close_path()
        _fill_and_ink(ctx, (0.09, 0.09, 0.11, 1.0), 3.4)

        # Sharp pointed Little-Nightmares-style rain hood!
        ctx.new_path()
        ctx.move_to(68, 146); ctx.line_to(72, 92); ctx.line_to(122, 34)
        ctx.line_to(164, 72); ctx.line_to(180, 146)
        ctx.curve_to(148, 158, 102, 158, 68, 146); ctx.close_path()
        hg = cairo.LinearGradient(70, 40, 182, 150)
        hg.add_color_stop_rgba(0.0, 0.30, 0.19, 0.07, 1.0)
        hg.add_color_stop_rgba(0.62, *PIG_OCHRE, 1.0)
        hg.add_color_stop_rgba(1.0, *GOLD_LIGHT, 0.98)
        _fill_and_ink(ctx, hg, 4.2)
        # Hood crease highlight on right facing lantern
        stroke_ink_polyline(ctx, [(124, 42), (162, 102), (168, 142)], width=2.4, color=GOLD_LIGHT, alpha=0.58)

        # Deep abyss under hood with subtle glint eyes
        ctx.new_path()
        ctx.move_to(90, 146); ctx.line_to(92, 98); ctx.line_to(128, 72)
        ctx.line_to(156, 98); ctx.line_to(154, 146); ctx.close_path()
        ctx.set_source_rgba(0.03, 0.02, 0.02, 1.0); ctx.fill()
        for ex in (116, 139):
            glow.arc(ex, 114, 3.6, 0, math.tau); glow.set_source_rgba(*GOLD_LIGHT, 0.98); glow.fill()

        # Detailed caged brass waist/collar lantern on top layer!
        top.rectangle(160, 174, 24, 32)
        top.set_source(gold_linear_pattern(160, 174, 184, 206, 0.96)); top.fill()
        # dark flame cage bars
        top.rectangle(156, 170, 32, 40); top.set_source_rgba(*INK_DARK, 0.95); top.set_line_width(3.4); top.stroke()
        top.move_to(156, 170); top.line_to(172, 154); top.line_to(188, 170); top.stroke()
        top.move_to(172, 170); top.line_to(172, 210); top.stroke()
        glow.arc(172, 190, 14, 0, math.tau); glow.set_source_rgba(*GOLD_LIGHT, 0.86); glow.fill()
        tint = GOLD_MID

    elif role == "sera":
        ctx.new_path()
        ctx.move_to(38, 240); ctx.line_to(56, 166); ctx.line_to(86, 132)
        ctx.line_to(172, 132); ctx.line_to(202, 168); ctx.line_to(218, 240); ctx.close_path()
        mg = cairo.LinearGradient(58, 132, 198, 232)
        mg.add_color_stop_rgba(0.0, *PIG_INDIGO_DEEP, 1.0)
        mg.add_color_stop_rgba(0.60, *PIG_INDIGO, 1.0)
        mg.add_color_stop_rgba(1.0, 0.25, 0.29, 0.44, 1.0)
        _fill_and_ink(ctx, mg, 4.2)

        # Sharp sculpted dark hood cowl
        ctx.new_path()
        ctx.move_to(68, 148); ctx.line_to(74, 88); ctx.line_to(128, 36)
        ctx.line_to(182, 88); ctx.line_to(188, 148); ctx.close_path()
        _fill_and_ink(ctx, (*PIG_INDIGO_DEEP, 1.0), 4.2)

        # Angular sculpted cracked porcelain mask (sharp cheekbones & jaw!)
        mask = [(128, 68), (154, 84), (156, 114), (144, 138), (128, 148),
                (112, 138), (100, 114), (102, 84)]
        ctx.new_path(); ctx.move_to(*mask[0])
        for p in mask[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        pmg = cairo.LinearGradient(98, 72, 158, 144)
        pmg.add_color_stop_rgba(0.0, 0.86, 0.80, 0.72, 1.0)
        pmg.add_color_stop_rgba(0.55, *INK_IVORY, 1.0)
        pmg.add_color_stop_rgba(1.0, 0.52, 0.45, 0.43, 1.0)
        _fill_and_ink(ctx, pmg, 3.4)
        stroke_ink_polyline(ctx, [(112, 74), (118, 94), (111, 116), (120, 142)], width=2.0, color=INK_DARK)
        stroke_ink_polyline(ctx, [(118, 94), (104, 98)], width=1.4, color=INK_DARK)
        for side in (-1, 1):
            glow.new_path()
            glow.move_to(128 + side * 6, 106); glow.line_to(128 + side * 22, 98); glow.line_to(128 + side * 16, 110)
            glow.close_path(); glow.set_source_rgba(*PIG_CRIMSON_GLOW, 0.99); glow.fill()
            glow.arc(128 + side * 14, 104, 2.0, 0, math.tau); glow.set_source_rgba(*GOLD_LIGHT, 0.98); glow.fill()

        # Layered tattered crimson scarf & drifting tail
        ctx.new_path(); ctx.move_to(64, 134); ctx.curve_to(108, 158, 150, 158, 188, 132)
        ctx.line_to(194, 166); ctx.curve_to(150, 190, 110, 192, 54, 174); ctx.close_path()
        cg = cairo.LinearGradient(54, 134, 192, 186)
        cg.add_color_stop_rgba(0.0, *PIG_CRIMSON, 1.0); cg.add_color_stop_rgba(0.55, *PIG_CRIMSON_GLOW, 1.0); cg.add_color_stop_rgba(1.0, *PIG_CRIMSON, 1.0)
        _fill_and_ink(ctx, cg, 3.6)
        stroke_ink_polyline(ctx, [(78, 156), (128, 166), (178, 152)], width=1.8, color=INK_DARK, alpha=0.55)
        ctx.new_path(); ctx.move_to(158, 178); ctx.line_to(182, 232); ctx.line_to(146, 224); ctx.line_to(138, 182); ctx.close_path()
        _fill_and_ink(ctx, (*PIG_CRIMSON, 0.98), 3.0)
        tint = PIG_CRIMSON_GLOW

    else:  # bram (heavy leather trenchcoat, clipped riveted brass gear pauldron, sharp aviator goggles!)
        ctx.new_path()
        ctx.move_to(34, 240); ctx.line_to(48, 166); ctx.line_to(82, 134)
        ctx.line_to(174, 134); ctx.line_to(208, 166); ctx.line_to(222, 240); ctx.close_path()
        lg_c = cairo.LinearGradient(50, 134, 210, 236)
        lg_c.add_color_stop_rgba(0.0, 0.22, 0.14, 0.08, 1.0)
        lg_c.add_color_stop_rgba(0.55, 0.36, 0.22, 0.13, 1.0)
        lg_c.add_color_stop_rgba(1.0, 0.16, 0.095, 0.055, 1.0)
        _fill_and_ink(ctx, lg_c, 4.2)

        # Recessed brass gear pauldron neatly clipped INSIDE octagon frame!
        gx_p, gy_p = 68.0, 186.0
        for i in range(8):
            a = i * math.tau / 8.0
            ctx.save(); ctx.translate(gx_p, gy_p); ctx.rotate(a)
            ctx.rectangle(-5.0, -25.0, 10.0, 10.0)
            ctx.set_source_rgba(*GOLD_MID, 0.96); ctx.fill_preserve()
            ctx.set_source_rgba(*INK_DARK, 0.92); ctx.set_line_width(1.6); ctx.stroke()
            ctx.restore()
        ctx.arc(gx_p, gy_p, 18.0, 0, math.tau)
        _fill_and_ink(ctx, gold_linear_pattern(gx_p - 18, gy_p - 18, gx_p + 18, gy_p + 18, 1.0), 3.0)
        ctx.arc(gx_p, gy_p, 7.0, 0, math.tau); ctx.set_source_rgba(*INK_DARK, 0.96); ctx.fill()

        # Angular heavy leather cowl/helm
        ctx.new_path()
        ctx.move_to(72, 148); ctx.line_to(78, 92); ctx.line_to(108, 56)
        ctx.line_to(148, 56); ctx.line_to(178, 92); ctx.line_to(184, 148); ctx.close_path()
        _fill_and_ink(ctx, (0.24, 0.15, 0.09, 1.0), 4.2)
        ctx.arc(128, 114, 38.0, 0, math.tau); ctx.set_source_rgba(0.055, 0.04, 0.035, 1.0); ctx.fill()

        # Heavy leather strap + twin riveted brass aviator goggles
        ctx.rectangle(76, 100, 104, 18); ctx.set_source_rgba(0.15, 0.09, 0.05, 1.0); ctx.fill()
        for side in (-1, 1):
            gx = 128 + side * 24
            ctx.arc(gx, 108, 22.0, 0, math.tau)
            _fill_and_ink(ctx, gold_linear_pattern(gx - 22, 86, gx + 22, 130, 1.0), 3.2)
            lg_lens = cairo.RadialGradient(gx - 4, 103, 2, gx, 108, 15)
            lg_lens.add_color_stop_rgba(0.0, *INK_IVORY, 0.99)
            lg_lens.add_color_stop_rgba(0.42, *PIG_TEAL_BRIGHT, 0.98)
            lg_lens.add_color_stop_rgba(1.0, *PIG_TEAL, 0.98)
            glow.arc(gx, 108, 14.5, 0, math.tau); glow.set_source(lg_lens); glow.fill()
        ctx.rectangle(121, 102, 14, 12); ctx.set_source(gold_linear_pattern(121, 102, 135, 114, 1.0)); ctx.fill()
        # Ember furnace vent grate on chest
        glow.rectangle(114, 178, 28, 14); glow.set_source_rgba(*PIG_COPPER_LIGHT, 0.95); glow.fill()
        top.rectangle(112, 176, 32, 18); top.set_source_rgba(*INK_DARK, 0.95); top.set_line_width(2.8); top.stroke()
        for vx in (120, 128, 136):
            top.move_to(vx, 176); top.line_to(vx, 194); top.stroke()
        tint = PIG_TEAL_BRIGHT

    ctx.restore(); glow.restore(); top.restore()

    # Crisp frame rim & 4 brass rivets drawn on top layer so nothing ever clips badly over them!
    draw_octagonal_frame_path(top, cx, cy, 94.0, cut=0.22)
    top.set_source_rgba(*GOLD_LIGHT, 0.80); top.set_line_width(2.4); top.stroke()
    draw_octagonal_frame_path(top, cx, cy, 108.0, cut=0.22)
    top.set_source_rgba(*INK_DARK, 0.98); top.set_line_width(4.4); top.stroke()
    for sx, sy in [(52, 48), (204, 48), (52, 208), (204, 208)]:
        top.arc(sx, sy, 6.2, 0, math.tau)
        _fill_and_ink(top, gold_linear_pattern(sx - 6, sy - 6, sx + 6, sy + 6, 1.0), 2.0)

    return composite_icon_layers(
        surface_to_rgba(s_base), surface_to_rgba(s_glow), top_rgba=surface_to_rgba(s_top),
        glow_sigma=7.0, glow_strength=0.62, glow_tint=tint,
        seed={"nilo": 11, "sera": 12, "bram": 13}[role],
    )


def draw_ult_emblem(role: str) -> Image.Image:
    s_base, ctx = new_cairo_surface(ICON_S, ICON_S)
    s_glow, glow = new_cairo_surface(ICON_S, ICON_S)
    s_top, top = new_cairo_surface(ICON_S, ICON_S)
    cx, cy = 128.0, 128.0

    def diamond_path(c: cairo.Context, r: float) -> None:
        c.new_path()
        c.move_to(cx, cy - r); c.line_to(cx + r * 0.92, cy)
        c.line_to(cx, cy + r); c.line_to(cx - r * 0.92, cy); c.close_path()

    diamond_path(ctx, 114.0)
    _fill_and_ink(ctx, gold_linear_pattern(24, 16, 232, 240, 1.0), 4.8)
    diamond_path(ctx, 98.0)
    bg_tint = {"nilo": (0.20, 0.14, 0.06), "sera": (0.19, 0.06, 0.08), "bram": (0.05, 0.16, 0.18)}[role]
    bg = cairo.RadialGradient(cx, cy, 8, cx, cy, 98)
    bg.add_color_stop_rgba(0.0, *bg_tint, 1.0); bg.add_color_stop_rgba(1.0, 0.04, 0.035, 0.045, 1.0)
    ctx.set_source(bg); ctx.fill_preserve()
    ctx.set_source_rgba(*INK_IVORY, 0.42); ctx.set_line_width(2.0); ctx.stroke()

    if role == "nilo":
        glow.arc(cx, cy, 64.0, 0, math.tau)
        glow.set_source_rgba(*GOLD_MID, 0.35); glow.set_line_width(3.2); glow.stroke()
        draw_star_diamond(glow, cx, cy, 86.0, 26.0, points=8,
                          fill_rgba=gold_linear_pattern(cx - 80, cy - 80, cx + 80, cy + 80, 1.0),
                          stroke_rgba=(*INK_DARK, 0.85), lw=2.4)
        draw_star_diamond(glow, cx, cy, 52.0, 20.0, points=4, angle=math.pi * 0.25, fill_rgba=(*INK_IVORY, 0.96))
        glow.arc(cx, cy, 17.0, 0, math.tau)
        _fill_and_ink(glow, (*GOLD_LIGHT, 1.0), 2.4)
        tint = GOLD_LIGHT

    elif role == "sera":
        ctx.arc(cx, cy, 42.0, 0, math.tau)
        ctx.set_source_rgba(0.03, 0.02, 0.03, 1.0); ctx.fill_preserve()
        ctx.set_source_rgba(*PIG_CRIMSON, 0.85); ctx.set_line_width(2.8); ctx.stroke()
        for ang in (-0.65, 2.49):
            glow.save(); glow.translate(cx, cy); glow.rotate(ang)
            glow.new_path(); glow.arc(0, 0, 74.0, -1.28, 1.28)
            glow.arc_negative(-28.0, 0, 62.0, 1.12, -1.12); glow.close_path()
            sg = cairo.LinearGradient(-30, -74, 74, 74)
            sg.add_color_stop_rgba(0.0, *PIG_CRIMSON, 0.98)
            sg.add_color_stop_rgba(0.55, *PIG_CRIMSON_GLOW, 1.0)
            sg.add_color_stop_rgba(1.0, *INK_IVORY, 0.98)
            _fill_and_ink(glow, sg, 2.2)
            glow.restore()
        # Tapered diagonal razor flash
        stroke_tapered_curve(glow, [(cx - 72, cy + 62), (cx, cy), (cx + 72, cy - 62)], 1.0, 7.2, 1.0, color=INK_IVORY, alpha=0.98)
        tint = PIG_CRIMSON_GLOW

    else:  # bram — dome glow behind, CRISP turret drawn ON `top` layer so it reads razor-sharp!
        glow.new_path()
        glow.arc(cx, cy + 8, 62.0, math.pi, 0)
        glow.line_to(cx + 62, cy + 44); glow.line_to(cx - 62, cy + 44); glow.close_path()
        dg = cairo.LinearGradient(cx, cy - 54, cx, cy + 44)
        dg.add_color_stop_rgba(0.0, *INK_IVORY, 0.88)
        dg.add_color_stop_rgba(0.45, *PIG_TEAL_BRIGHT, 0.78)
        dg.add_color_stop_rgba(1.0, *PIG_TEAL, 0.45)
        glow.set_source(dg); glow.fill_preserve()
        glow.set_source_rgba(*INK_IVORY, 0.92); glow.set_line_width(3.4); glow.stroke()
        # Hex rib lines on top of dome
        top.save(); top.set_source_rgba(*INK_DARK, 0.55); top.set_line_width(2.0)
        for ox in (-26, 0, 26):
            top.move_to(cx + ox, cy + 44); top.line_to(cx + ox * 0.5, cy - 46)
        top.stroke(); top.restore()
        # Crisp fortified brass turret silhouette INSIDE dome on `top`!
        top.rectangle(cx - 32, cy + 28, 64, 16)
        _fill_and_ink(top, gold_linear_pattern(cx - 32, cy + 28, cx + 32, cy + 44, 1.0), 3.0)
        top.rectangle(cx - 18, cy + 0, 36, 30)
        _fill_and_ink(top, (0.14, 0.14, 0.16, 1.0), 3.0)
        top.rectangle(cx + 4, cy + 6, 40, 12)
        _fill_and_ink(top, gold_linear_pattern(cx + 4, cy + 6, cx + 44, cy + 18, 1.0), 2.8)
        top.arc(cx, cy + 13, 6.5, 0, math.tau)
        _fill_and_ink(top, (*INK_IVORY, 1.0), 2.0)
        tint = PIG_TEAL_BRIGHT

    return composite_icon_layers(
        surface_to_rgba(s_base), surface_to_rgba(s_glow), top_rgba=surface_to_rgba(s_top),
        glow_sigma=7.5, glow_strength=0.68, glow_tint=tint,
        seed={"nilo": 21, "sera": 22, "bram": 23}[role],
    )


def draw_weapon_icon(name: str) -> Image.Image:
    s_base, ctx = new_cairo_surface(ICON_S, ICON_S)
    s_glow, glow = new_cairo_surface(ICON_S, ICON_S)
    for c in (ctx, glow):
        c.save(); c.translate(128.0, 128.0); c.rotate(math.radians(-35.0))

    iron_g = cairo.LinearGradient(0, -24, 0, 24)
    iron_g.add_color_stop_rgba(0.0, 0.48, 0.50, 0.56, 1.0)
    iron_g.add_color_stop_rgba(0.42, 0.24, 0.25, 0.30, 1.0)
    iron_g.add_color_stop_rgba(1.0, 0.10, 0.10, 0.14, 1.0)
    wood_g = cairo.LinearGradient(-90, -10, -30, 60)
    wood_g.add_color_stop_rgba(0.0, 0.50, 0.30, 0.15, 1.0)
    wood_g.add_color_stop_rgba(1.0, 0.18, 0.10, 0.05, 1.0)
    copper_g = cairo.LinearGradient(0, -26, 0, 26)
    copper_g.add_color_stop_rgba(0.0, *PIG_COPPER_LIGHT, 1.0)
    copper_g.add_color_stop_rgba(0.55, *PIG_COPPER, 1.0)
    copper_g.add_color_stop_rgba(1.0, 0.34, 0.16, 0.08, 1.0)
    rim_gold = (*GOLD_LIGHT, 0.52)
    glow_tint = GOLD_MID

    if name == "wpn_pistola_chispa":
        ctx.new_path()
        ctx.move_to(-32, 6); ctx.curve_to(-52, 8, -78, 36, -82, 64)
        ctx.line_to(-54, 70); ctx.curve_to(-46, 44, -30, 28, -14, 18); ctx.close_path()
        _fill_and_ink(ctx, wood_g, 4.4, rim=rim_gold)
        ctx.arc(-68, 66, 13.0, 0, math.tau)
        _fill_and_ink(ctx, gold_linear_pattern(-82, 52, -54, 80, 1.0), 3.6)
        ctx.rectangle(-8, -22, 108, 22); _fill_and_ink(ctx, iron_g, 4.4, rim=rim_gold)
        ctx.rectangle(88, -24, 14, 26); _fill_and_ink(ctx, gold_linear_pattern(88, -24, 102, 2, 1.0), 3.4)
        ctx.new_path(); ctx.move_to(-34, -8); ctx.line_to(-44, -32); ctx.line_to(-28, -32); ctx.line_to(-22, -10); ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(-44, -32, -22, -10, 1.0), 3.2)
        ctx.rectangle(-28, -24, 34, 36); _fill_and_ink(ctx, gold_linear_pattern(-28, -24, 6, 12, 1.0), 4.0)
        for ry in (-14, -6, 2):
            ctx.move_to(-26, ry); ctx.line_to(4, ry)
            ctx.set_source_rgba(*INK_DARK, 0.72); ctx.set_line_width(2.0); ctx.stroke()
        ctx.arc(-8, 18, 14.0, 0.0, math.pi * 1.1)
        ctx.set_source_rgba(*GOLD_MID, 0.96); ctx.set_line_width(4.5); ctx.stroke()
        draw_star_diamond(glow, 112, -11, 18.0, 4.5, points=4, fill_rgba=(*GOLD_LIGHT, 0.98))

    elif name == "wpn_escopeta_cobre":
        # Sculpted curved shotgun stock + brass buttplate
        ctx.new_path()
        ctx.move_to(-114, 48); ctx.curve_to(-92, 24, -68, 14, -40, 2)
        ctx.line_to(-24, 20); ctx.curve_to(-52, 34, -76, 52, -96, 70); ctx.close_path()
        _fill_and_ink(ctx, wood_g, 4.2, rim=rim_gold)
        ctx.new_path(); ctx.move_to(-116, 46); ctx.line_to(-100, 72); ctx.line_to(-92, 66); ctx.line_to(-108, 40); ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(-116, 40, -92, 72, 1.0), 3.0)
        # Side-lock receiver & twin hammers
        ctx.new_path(); ctx.move_to(-46, -18); ctx.line_to(6, -22); ctx.line_to(6, 12); ctx.line_to(-32, 16); ctx.close_path()
        _fill_and_ink(ctx, iron_g, 4.2, rim=rim_gold)
        ctx.new_path(); ctx.move_to(-32, -16); ctx.line_to(-42, -36); ctx.line_to(-28, -34); ctx.line_to(-22, -16); ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(-42, -36, -22, -16, 1.0), 2.8)
        # Sculpted flared twin copper blunderbuss barrels!
        for by in (-24, -3):
            ctx.new_path()
            ctx.move_to(2, by); ctx.curve_to(48, by, 76, by - 4, 108, by - 11)
            ctx.line_to(108, by + 23); ctx.curve_to(76, by + 16, 48, by + 18, 2, by + 18); ctx.close_path()
            _fill_and_ink(ctx, copper_g, 3.6, rim=rim_gold)
        # Brass rib & dark muzzle openings
        ctx.rectangle(102, -31, 8, 52); _fill_and_ink(ctx, (0.08, 0.04, 0.03, 1.0), 2.2)
        for bx in (26, 62):
            ctx.rectangle(bx, -26, 11, 44); _fill_and_ink(ctx, iron_g, 3.0)
        glow.arc(110, -4, 10.0, 0, math.tau); glow.set_source_rgba(*PIG_COPPER_LIGHT, 0.78); glow.fill()
        glow_tint = PIG_COPPER_LIGHT

    elif name == "wpn_rifle_runico":
        # Ergonomic carved rifle stock with cheek rest
        ctx.new_path()
        ctx.move_to(-118, 24); ctx.curve_to(-94, 4, -68, 2, -46, -2)
        ctx.line_to(-36, 14); ctx.curve_to(-66, 20, -86, 36, -104, 44); ctx.close_path()
        _fill_and_ink(ctx, wood_g, 4.0, rim=rim_gold)
        ctx.new_path(); ctx.move_to(-48, 8); ctx.line_to(-60, 42); ctx.line_to(-42, 44); ctx.line_to(-32, 12); ctx.close_path()
        _fill_and_ink(ctx, wood_g, 3.6)
        # Tapered dark-iron barrel + rune shroud + muzzle brake
        ctx.new_path()
        ctx.move_to(-42, -16); ctx.line_to(96, -12); ctx.line_to(96, 2); ctx.line_to(-42, 10); ctx.close_path()
        _fill_and_ink(ctx, iron_g, 4.0, rim=(*PIG_TEAL_BRIGHT, 0.56))
        ctx.new_path(); ctx.move_to(94, -18); ctx.line_to(116, -14); ctx.line_to(116, 4); ctx.line_to(94, 8); ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(94, -18, 116, 8, 1.0), 3.2)
        # Brass telescopic scope with flared objective bell
        ctx.new_path(); ctx.move_to(-32, -34); ctx.line_to(30, -32); ctx.line_to(44, -38); ctx.line_to(44, -20); ctx.line_to(30, -24); ctx.line_to(-32, -24); ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(-32, -38, 44, -20, 1.0), 3.2)
        for rx in (-24, 4, 32, 60, 86):
            draw_star_diamond(glow, rx, -4, 7.6, 2.8, points=4, fill_rgba=(*PIG_TEAL_BRIGHT, 1.0))
        glow.move_to(-32, -4); glow.line_to(108, -4)
        glow.set_source_rgba(*INK_IVORY, 0.90); glow.set_line_width(2.0); glow.stroke()
        glow_tint = PIG_TEAL_BRIGHT

    elif name == "wpn_baculo_brasas":
        shaft = cubic_pts((-112, 8), (-54, -8), (8, 12), (56, -4), 26)
        stroke_tapered_curve(ctx, shaft, 14.0, 17.0, 23.0, color=INK_DARK, alpha=0.98)
        stroke_ink_polyline(ctx, shaft, width=6.2, color=(0.24, 0.21, 0.26), alpha=0.95)
        for bx in (-66, -24, 24):
            ctx.rectangle(bx - 5, -13, 10, 26); _fill_and_ink(ctx, gold_linear_pattern(bx - 5, -13, bx + 5, 13, 1.0), 2.8)
        for side in (-1, 1):
            c_pts = cubic_pts((52, -4), (66, side * 34), (96, side * 40), (114, side * 14), 16)
            stroke_tapered_curve(ctx, c_pts, 15.0, 9.8, 2.4, color=INK_DARK, alpha=0.98)
            stroke_ink_polyline(ctx, c_pts[:11], width=2.4, color=GOLD_MID, alpha=0.76)
        og = cairo.RadialGradient(84, -8, 4, 88, -2, 24)
        og.add_color_stop_rgba(0.0, *INK_IVORY, 1.0); og.add_color_stop_rgba(0.40, *GOLD_LIGHT, 1.0)
        og.add_color_stop_rgba(0.75, 0.94, 0.36, 0.14, 1.0); og.add_color_stop_rgba(1.0, *PIG_CRIMSON, 0.96)
        glow.arc(88, -2, 23.0, 0, math.tau); glow.set_source(og); glow.fill_preserve()
        glow.set_source_rgba(*INK_DARK, 0.72); glow.set_line_width(2.2); glow.stroke()
        glow_tint = (0.98, 0.48, 0.16)

    elif name == "wpn_ballesta_doble":
        ctx.new_path(); ctx.move_to(-108, 12); ctx.line_to(56, -8); ctx.line_to(78, -2)
        ctx.line_to(56, 12); ctx.line_to(-88, 30); ctx.close_path(); _fill_and_ink(ctx, wood_g, 4.2, rim=rim_gold)
        for off_x, sc_y in ((24, 1.0), (50, 0.78)):
            bpts = cubic_pts((off_x - 30, -82 * sc_y), (off_x + 28, -42 * sc_y),
                             (off_x + 28, 42 * sc_y), (off_x - 30, 82 * sc_y), 24)
            stroke_tapered_curve(ctx, bpts, 5.5, 13.0, 5.5, color=INK_DARK, alpha=0.98)
            stroke_ink_polyline(ctx, bpts, width=5.6, color=(0.76, 0.80, 0.84), alpha=0.96)
            stroke_ink_polyline(ctx, [(off_x - 28, -78 * sc_y), (-38, 2), (off_x - 28, 78 * sc_y)],
                                width=2.2, color=INK_IVORY, alpha=0.92)
        for by in (-10, 6):
            ctx.move_to(-32, by); ctx.line_to(96, by)
            ctx.set_source_rgba(*GOLD_MID, 0.96); ctx.set_line_width(4.2); ctx.stroke()
            draw_star_diamond(glow, 100, by, 13.0, 5.5, points=4, angle=math.pi * 0.25,
                              fill_rgba=(*INK_IVORY, 1.0), stroke_rgba=(*INK_DARK, 0.85), lw=2.0)
        glow_tint = INK_IVORY

    elif name == "wpn_canon_eco":
        ctx.new_path(); ctx.move_to(-68, 16); ctx.curve_to(-78, 32, -84, 52, -82, 64)
        ctx.line_to(-52, 66); ctx.curve_to(-46, 46, -38, 30, -32, 20); ctx.close_path()
        _fill_and_ink(ctx, wood_g, 4.0, rim=rim_gold)
        # Flared sculptural brass resonant bell cannon
        ctx.new_path()
        ctx.move_to(-72, -26); ctx.curve_to(-20, -34, 34, -30, 88, -50)
        ctx.line_to(88, 36); ctx.curve_to(34, 16, -20, 22, -72, 20); ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(-72, -50, 88, 36, 1.0), 4.6, rim=rim_gold)
        # Stepped iron drum breech & dark bell throat
        ctx.rectangle(-46, -38, 36, 66); _fill_and_ink(ctx, iron_g, 3.8)
        ctx.save(); ctx.translate(88, -7); ctx.scale(0.32, 1.0)
        ctx.arc(0, 0, 42, 0, math.tau); ctx.set_source_rgba(0.06, 0.08, 0.10, 1.0); ctx.fill(); ctx.restore()
        # Clean tapered glowing cyan acoustic rings!
        for rx, rh, lw in [(42, 30, 7.0), (68, 37, 8.5), (102, 42, 10.0)]:
            glow.save(); glow.translate(rx, -7); glow.scale(0.30, 1.0)
            glow.arc(0, 0, rh, 0, math.tau)
            glow.set_source_rgba(*PIG_TEAL_BRIGHT, 0.96); glow.set_line_width(lw * 1.4); glow.stroke()
            glow.set_source_rgba(*INK_IVORY, 0.85); glow.set_line_width(lw * 0.45); glow.stroke()
            glow.restore()
        glow_tint = PIG_TEAL_BRIGHT

    else:  # wpn_revolver_vacio (BOSS LEGENDARY!)
        # Curved gothic tarnished-silver grip with spiked pommel
        ctx.new_path()
        ctx.move_to(-38, 12); ctx.curve_to(-58, 22, -78, 48, -80, 74)
        ctx.line_to(-54, 76); ctx.curve_to(-44, 48, -26, 30, -8, 20); ctx.close_path()
        _fill_and_ink(ctx, iron_g, 4.4, rim=(*PIG_VIOLET_PALE, 0.72))
        # Menacing elongated blackened-silver shroud with razor underside thorns
        ctx.new_path()
        ctx.move_to(-2, -28); ctx.line_to(102, -26); ctx.line_to(116, -12)
        ctx.line_to(96, 6); ctx.line_to(62, -1); ctx.line_to(48, 16); ctx.line_to(32, 0); ctx.line_to(-2, 0)
        ctx.close_path()
        bg_s = cairo.LinearGradient(0, -28, 0, 16)
        bg_s.add_color_stop_rgba(0.0, 0.60, 0.54, 0.74, 1.0)
        bg_s.add_color_stop_rgba(0.50, 0.14, 0.11, 0.24, 1.0)
        bg_s.add_color_stop_rgba(1.0, 0.05, 0.04, 0.08, 1.0)
        _fill_and_ink(ctx, bg_s, 4.2, rim=(*PIG_VIOLET_PALE, 0.78))
        # Fuller glow groove along barrel
        glow.move_to(14, -14); glow.line_to(96, -14)
        glow.set_source_rgba(*PIG_VIOLET_PALE, 0.92); glow.set_line_width(3.6); glow.stroke()
        # Floating segmented pale-violet void cylinder + orbiting energy halo!
        glow.arc(-18, -12, 23.0, 0, math.tau)
        vg = cairo.RadialGradient(-22, -16, 2, -18, -12, 23)
        vg.add_color_stop_rgba(0.0, *INK_IVORY, 1.0); vg.add_color_stop_rgba(0.45, *PIG_VIOLET_PALE, 1.0); vg.add_color_stop_rgba(1.0, *PIG_VIOLET, 0.96)
        _fill_and_ink(glow, vg, 2.4)
        glow.save(); glow.translate(-18, -12); glow.rotate(0.45); glow.scale(1.0, 0.42)
        glow.arc(0, 0, 34.0, 0, math.tau); glow.set_source_rgba(*PIG_VIOLET_PALE, 0.90); glow.set_line_width(4.2); glow.stroke(); glow.restore()
        # Razor crescent sight hovering above barrel muzzle!
        glow.arc(92, -39, 15.0, math.radians(-115), math.radians(115))
        glow.arc_negative(99, -39, 11.5, math.radians(102), math.radians(-102)); glow.close_path()
        _fill_and_ink(glow, (*PIG_VIOLET_PALE, 0.99), 2.0)
        glow_tint = PIG_VIOLET_PALE

    for c in (ctx, glow):
        c.restore()
    return composite_icon_layers(
        surface_to_rgba(s_base), surface_to_rgba(s_glow),
        glow_sigma=7.2, glow_strength=0.68, glow_tint=glow_tint,
        seed=sum(ord(c) for c in name) % 997,
    )


def draw_hud_emblem(name: str) -> Image.Image:
    s_base, ctx = new_cairo_surface(ICON_S, ICON_S)
    s_glow, glow = new_cairo_surface(ICON_S, ICON_S)
    cx, cy = 128.0, 128.0

    if name == "icon_hp":
        # Angular faceted crimson vitality ruby-heart in gilded bronze claw bezel!
        heart_pts = [
            (cx, cy + 84), (cx - 46, cy + 44), (cx - 82, cy - 4), (cx - 72, cy - 52),
            (cx - 32, cy - 72), (cx, cy - 42), (cx + 32, cy - 72), (cx + 72, cy - 52),
            (cx + 82, cy - 4), (cx + 46, cy + 44),
        ]
        # Outer gilded bronze setting
        ctx.new_path()
        for i, (px, py) in enumerate(heart_pts):
            dx, dy = px - cx, py - cy
            p = (cx + dx * 1.12, cy + dy * 1.12)
            ctx.move_to(*p) if i == 0 else ctx.line_to(*p)
        ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(36, 40, 220, 214, 1.0), 5.0)
        # Inner crimson crystal heart facets
        glow.new_path()
        for i, (px, py) in enumerate(heart_pts):
            dx, dy = px - cx, py - cy
            p = (cx + dx * 0.92, cy + dy * 0.92)
            glow.move_to(*p) if i == 0 else glow.line_to(*p)
        glow.close_path()
        hg = cairo.RadialGradient(cx - 18, cy - 22, 6, cx, cy + 8, 86)
        hg.add_color_stop_rgba(0.0, 1.0, 0.78, 0.74, 1.0)
        hg.add_color_stop_rgba(0.35, *PIG_CRIMSON_GLOW, 1.0)
        hg.add_color_stop_rgba(0.85, *PIG_CRIMSON, 1.0)
        hg.add_color_stop_rgba(1.0, 0.22, 0.03, 0.05, 1.0)
        _fill_and_ink(glow, hg, 3.6)
        # Sharp jewel-cut facet lines
        glow.set_source_rgba(*INK_IVORY, 0.48); glow.set_line_width(2.0)
        glow.move_to(cx, cy - 38); glow.line_to(cx, cy + 74)
        glow.move_to(cx - 62, cy - 6); glow.line_to(cx, cy + 8); glow.line_to(cx + 62, cy - 6)
        glow.move_to(cx - 32, cy - 62); glow.line_to(cx, cy + 8); glow.line_to(cx + 32, cy - 62)
        glow.stroke()
        draw_star_diamond(glow, cx - 28, cy - 34, 12.0, 3.5, fill_rgba=(*INK_IVORY, 0.95))
        tint = PIG_CRIMSON_GLOW

    elif name == "icon_shield":
        def shield(c: cairo.Context, sc: float) -> None:
            c.new_path()
            c.move_to(cx, cy - 92 * sc); c.line_to(cx + 74 * sc, cy - 66 * sc)
            c.curve_to(cx + 78 * sc, cy + 10 * sc, cx + 46 * sc, cy + 64 * sc, cx, cy + 96 * sc)
            c.curve_to(cx - 46 * sc, cy + 64 * sc, cx - 78 * sc, cy + 10 * sc, cx - 74 * sc, cy - 66 * sc)
            c.close_path()

        shield(ctx, 1.06); _fill_and_ink(ctx, gold_linear_pattern(44, 24, 212, 232, 1.0), 5.2)
        shield(glow, 0.87)
        sg = cairo.LinearGradient(cx - 60, cy - 78, cx + 60, cy + 84)
        sg.add_color_stop_rgba(0.0, 0.72, 0.94, 1.0, 1.0)
        sg.add_color_stop_rgba(0.45, 0.22, 0.64, 0.92, 1.0)
        sg.add_color_stop_rgba(1.0, 0.08, 0.24, 0.48, 1.0)
        _fill_and_ink(glow, sg, 3.6)
        # Bevel corner rivets & diamond ward rune
        for rx, ry in [(cx - 56, cy - 52), (cx + 56, cy - 52), (cx, cy + 72)]:
            glow.arc(rx, ry, 4.8, 0, math.tau); _fill_and_ink(glow, gold_linear_pattern(rx - 4, ry - 4, rx + 4, ry + 4, 1.0), 1.8)
        draw_star_diamond(glow, cx, cy - 6, 48.0, 18.0, points=4,
                          fill_rgba=(*INK_IVORY, 0.94), stroke_rgba=(*INK_DARK, 0.65), lw=2.2)
        glow.move_to(cx, cy - 66); glow.line_to(cx, cy + 66)
        glow.set_source_rgba(*INK_IVORY, 0.55); glow.set_line_width(2.4); glow.stroke()
        tint = (0.30, 0.76, 1.0)

    elif name == "icon_coin":
        # Thick stamped gold sovereign coin — BOTH ctx AND glow properly translated!
        ctx.save(); ctx.translate(cx + 6, cy + 8); ctx.scale(0.90, 0.98)
        ctx.arc(0, 0, 88.0, 0, math.tau)
        _fill_and_ink(ctx, gold_linear_pattern(-88, -88, 88, 88, 1.0), 4.6)
        ctx.restore()

        ctx.save(); ctx.translate(cx - 4, cy - 4); ctx.scale(0.90, 0.98)
        glow.save(); glow.translate(cx - 4, cy - 4); glow.scale(0.90, 0.98)
        ctx.arc(0, 0, 86.0, 0, math.tau)
        _fill_and_ink(ctx, gold_linear_pattern(-86, -86, 86, 86, 1.0), 4.4)
        # Inner engraved recess disc
        ctx.arc(0, 0, 68.0, 0, math.tau)
        ctx.set_source_rgba(0.56, 0.38, 0.14, 0.34); ctx.fill_preserve()
        ctx.set_source_rgba(*GOLD_DARK, 0.95); ctx.set_line_width(3.6); ctx.stroke()
        # Beaded perimeter ticks
        for i in range(24):
            a = i * math.tau / 24.0
            ctx.arc(math.cos(a) * 77.0, math.sin(a) * 77.0, 2.7, 0, math.tau)
            ctx.set_source_rgba(*GOLD_LIGHT, 0.94); ctx.fill()
        # Embossed sovereign compass star RIGHT AT CENTER (0, 0)!
        draw_star_diamond(glow, 0, 0, 52.0, 17.0, points=8,
                          fill_rgba=gold_linear_pattern(-52, -52, 52, 52, 1.0),
                          stroke_rgba=(*INK_DARK, 0.80), lw=2.4)
        glow.arc(0, 0, 14.0, 0, math.tau)
        _fill_and_ink(glow, (*INK_IVORY, 0.92), 2.2)
        glow.restore(); ctx.restore()
        tint = GOLD_LIGHT

    else:  # icon_shard
        shards = [(0.0, 0.0, 1.00, 0.08), (-42.0, 26.0, 0.56, -0.44), (46.0, 22.0, 0.50, 0.42)]
        for ox, oy, sc, ang in shards:
            glow.save(); glow.translate(cx + ox, cy + oy); glow.rotate(ang)
            pts = [(0, -96 * sc), (34 * sc, -24 * sc), (26 * sc, 64 * sc),
                   (0, 92 * sc), (-28 * sc, 62 * sc), (-38 * sc, -18 * sc)]
            glow.new_path(); glow.move_to(*pts[0])
            for p in pts[1:]:
                glow.line_to(*p)
            glow.close_path()
            shg = cairo.LinearGradient(-34 * sc, -96 * sc, 36 * sc, 92 * sc)
            shg.add_color_stop_rgba(0.0, *INK_IVORY, 1.0); shg.add_color_stop_rgba(0.38, *PIG_VIOLET_PALE, 1.0)
            shg.add_color_stop_rgba(0.85, *PIG_VIOLET, 1.0); shg.add_color_stop_rgba(1.0, 0.22, 0.10, 0.38, 1.0)
            _fill_and_ink(glow, shg, 3.4)
            glow.move_to(0, -92 * sc); glow.line_to(-6 * sc, 88 * sc)
            glow.set_source_rgba(*INK_IVORY, 0.80); glow.set_line_width(2.6); glow.stroke()
            glow.move_to(-34 * sc, -16 * sc); glow.line_to(2 * sc, -2 * sc); glow.line_to(32 * sc, -22 * sc)
            glow.set_source_rgba(*INK_IVORY, 0.45); glow.set_line_width(2.0); glow.stroke()
            glow.restore()
        for fx, fy, fr in [(cx - 56, cy - 44, 7.0), (cx + 62, cy - 36, 6.0), (cx + 12, cy - 102, 5.5)]:
            draw_star_diamond(glow, fx, fy, fr, fr * 0.28, points=4, fill_rgba=(*INK_IVORY, 0.96))
        tint = PIG_VIOLET_PALE

    return composite_icon_layers(
        surface_to_rgba(s_base), surface_to_rgba(s_glow),
        glow_sigma=7.8, glow_strength=0.70, glow_tint=tint,
        seed=sum(ord(c) for c in name) % 997,
    )


# ---------------------------------------------------------------------------
# PART 3 (v3): MULTI-CHAPTER SAGA CODEX (5 Pages) + 10 NEW UI ICONS
# ---------------------------------------------------------------------------
def draw_seal_emblem(
    ink: cairo.Context, gold: cairo.Context, cx: float, cy: float, r: float, kind: int,
) -> None:
    """Draw one of the 4 sacred Memory Seals (Eco, Invernadero, Reloj, Despertar)."""
    accent = [PIG_TEAL_BRIGHT, (0.34, 0.72, 0.44), GOLD_LIGHT, PIG_VIOLET_PALE][kind % 4]
    dark_bg = [(0.07, 0.16, 0.18), (0.07, 0.17, 0.11), (0.18, 0.12, 0.06), (0.15, 0.08, 0.22)][kind % 4]

    # Outer bronze bezel & dark recessed core
    ink.save(); gold.save()
    ink.translate(cx, cy); gold.translate(cx, cy)
    ink.arc(0, 0, r * 1.08, 0, math.tau)
    _fill_and_ink(ink, gold_linear_pattern(-r, -r, r, r, 1.0), max(1.6, r * 0.08))
    ink.arc(0, 0, r * 0.84, 0, math.tau)
    ink.set_source_rgba(*dark_bg, 0.98); ink.fill_preserve()
    ink.set_source_rgba(*accent, 0.85); ink.set_line_width(max(1.2, r * 0.055)); ink.stroke()

    # 4 cardinal notch ticks
    for a in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
        gold.move_to(math.cos(a) * r * 0.84, math.sin(a) * r * 0.84)
        gold.line_to(math.cos(a) * r * 1.08, math.sin(a) * r * 1.08)
    gold.set_source_rgba(*GOLD_LIGHT, 0.92); gold.set_line_width(max(1.2, r * 0.055)); gold.stroke()

    k = kind % 4
    if k == 0:  # Cap. I — Sello del Eco (faceted cyan crystal diamond)
        pts = [(0, -r * 0.62), (r * 0.36, -r * 0.10), (r * 0.24, r * 0.48), (0, r * 0.64),
               (-r * 0.26, r * 0.44), (-r * 0.36, -r * 0.12)]
        gold.new_path(); gold.move_to(*pts[0])
        for p in pts[1:]:
            gold.line_to(*p)
        gold.close_path(); _fill_and_ink(gold, (*accent, 0.98), max(1.0, r * 0.045))
        gold.move_to(0, -r * 0.58); gold.line_to(0, r * 0.60)
        gold.set_source_rgba(*INK_IVORY, 0.88); gold.set_line_width(max(1.0, r * 0.04)); gold.stroke()
    elif k == 1:  # Cap. II — Sello del Invernadero (pointed leaf/root arch)
        gold.new_path()
        gold.move_to(0, -r * 0.62)
        gold.curve_to(r * 0.56, -r * 0.24, r * 0.48, r * 0.38, 0, r * 0.60)
        gold.curve_to(-r * 0.48, r * 0.38, -r * 0.56, -r * 0.24, 0, -r * 0.62)
        gold.close_path(); _fill_and_ink(gold, (*accent, 0.96), max(1.0, r * 0.045))
        gold.move_to(0, -r * 0.48); gold.line_to(0, r * 0.52)
        gold.set_source_rgba(*INK_IVORY, 0.82); gold.set_line_width(max(1.0, r * 0.04)); gold.stroke()
        for vy, vw in [(-0.14, 0.22), (0.14, 0.18)]:
            gold.move_to(0, r * vy); gold.line_to(-r * vw, r * (vy - 0.16))
            gold.move_to(0, r * vy); gold.line_to(r * vw, r * (vy - 0.16)); gold.stroke()
    elif k == 2:  # Cap. III — Sello del Reloj Roto (fractured gear-clock)
        for i in range(8):
            a = i * math.tau / 8.0
            gold.save(); gold.rotate(a)
            gold.rectangle(-r * 0.11, -r * 0.64, r * 0.22, r * 0.22)
            gold.set_source_rgba(*accent, 0.96); gold.fill(); gold.restore()
        gold.arc(0, 0, r * 0.44, 0, math.tau)
        _fill_and_ink(gold, (*GOLD_MID, 0.98), max(1.0, r * 0.045))
        ink.arc(0, 0, r * 0.24, 0, math.tau); ink.set_source_rgba(*dark_bg, 0.98); ink.fill()
        # Clock hands frozen + diagonal fracture crack
        gold.move_to(0, 0); gold.line_to(0, -r * 0.26)
        gold.move_to(0, 0); gold.line_to(r * 0.22, r * 0.12)
        gold.set_source_rgba(*INK_IVORY, 0.95); gold.set_line_width(max(1.1, r * 0.05)); gold.stroke()
    else:  # Cap. IV — Sello del Despertar (radiant eye-eclipse sun)
        draw_star_diamond(gold, 0, 0, r * 0.68, r * 0.26, points=8, fill_rgba=(*accent, 0.94))
        gold.new_path()
        gold.move_to(-r * 0.48, 0)
        gold.curve_to(-r * 0.22, -r * 0.32, r * 0.22, -r * 0.32, r * 0.48, 0)
        gold.curve_to(r * 0.22, r * 0.32, -r * 0.22, r * 0.32, -r * 0.48, 0)
        gold.close_path(); _fill_and_ink(gold, (*INK_IVORY, 0.96), max(1.0, r * 0.04))
        gold.arc(0, 0, r * 0.14, 0, math.tau); gold.set_source_rgba(*PIG_VIOLET, 0.98); gold.fill()
    ink.restore(); gold.restore()


# ---------------------------------------------------------------------------
# CODEX PAGE 1 (v3): LA FRACTURA Y LOS 4 SELLOS DE LA MEMORIA
# ---------------------------------------------------------------------------
def build_page_1_fractura() -> Image.Image:
    rng = np.random.default_rng(501)
    parch, tooth = build_parchment_canvas(CODEX_W, CODEX_H, seed=501)
    ink_s, ink = new_cairo_surface(CODEX_W, CODEX_H)
    wash_s, wash = new_cairo_surface(CODEX_W, CODEX_H)
    gold_s, gold = new_cairo_surface(CODEX_W, CODEX_H)

    ix0, iy0, ix1, iy1 = draw_codex_frame(ink, gold, rng, [1, 5, 3, 2, 0, 9, 4, 8, 7, 1], accent=GOLD_MID)
    cx = (ix0 + ix1) * 0.5
    horizon_y = iy0 + 236.0

    for c in (ink, wash):
        c.save(); c.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); c.clip()

    # Stormy eclipse sky wash & horizontal engraving lines
    sky_g = cairo.LinearGradient(cx, iy0, cx, horizon_y + 20)
    sky_g.add_color_stop_rgba(0.0, *PIG_INDIGO_DEEP, 0.88)
    sky_g.add_color_stop_rgba(0.55, *PIG_INDIGO, 0.62)
    sky_g.add_color_stop_rgba(1.0, 0.22, 0.16, 0.26, 0.20)
    wash.set_source(sky_g); wash.rectangle(ix0, iy0, ix1 - ix0, horizon_y - iy0 + 24); wash.fill()

    my = iy0 + 74.0
    ink.save(); ink.rectangle(ix0, iy0, ix1 - ix0, horizon_y - iy0 + 4); ink.clip()
    for y in np.arange(iy0 + 8, horizon_y, 4.8):
        ink.set_source_rgba(*INK_DARK, 0.40 * (1.0 - (y - iy0) / (horizon_y - iy0) * 0.55))
        ink.set_line_width(0.85)
        x = ix0
        while x < ix1:
            seg = float(rng.uniform(28.0, 110.0))
            if math.hypot(x + seg * 0.5 - cx, y - my) > 78.0:
                ink.move_to(x, y); ink.line_to(min(ix1, x + seg), y)
            x += seg + float(rng.uniform(8.0, 22.0))
        ink.stroke()
    ink.restore()

    # Shattered Crescent-Eclipse casting fracturing lightning down toward the manor!
    for rad, lw, a, col in [(168.0, 1.3, 0.46, GOLD_MID), (126.0, 1.5, 0.34, INK_IVORY), (92.0, 1.1, 0.52, PIG_VIOLET_PALE)]:
        ink.save(); ink.set_source_rgba(*col, a); ink.set_line_width(lw); ink.set_dash([11.0, 6.0])
        ink.arc(cx, my, rad, 0, math.tau); ink.stroke(); ink.restore()
    # Fractured eclipse discs splitting apart horizontally
    for side in (-1, 1):
        gold.save()
        gold.translate(side * 6.0, -side * 3.0)
        gold.arc(cx, my, 52.0, math.radians(-90 + (0 if side == 1 else 180)), math.radians(90 + (0 if side == 1 else 180)))
        gold.close_path()
        gold.set_source(gold_linear_pattern(cx - 52, my - 52, cx + 52, my + 52, 0.96)); gold.fill()
        ink.save(); ink.translate(side * 6.0, -side * 3.0)
        ink.arc(cx, my, 52.0, math.radians(-90 + (0 if side == 1 else 180)), math.radians(90 + (0 if side == 1 else 180)))
        ink.close_path(); ink.set_source_rgba(*INK_DARK, 0.96); ink.set_line_width(2.2); ink.stroke()
        ink.restore(); gold.restore()
    # Jagged vertical fracture bolt splitting sky
    bolt = [(cx - 2, my - 66), (cx + 10, my - 18), (cx - 12, my + 16), (cx + 8, my + 56), (cx - 6, horizon_y - 126)]
    stroke_tapered_curve(gold, bolt, 3.2, 6.2, 2.2, color=GOLD_LIGHT, alpha=0.92)
    stroke_ink_polyline(gold, [(cx + 4, my + 12), (cx + 76, my + 62), (cx + 148, my + 48)], width=1.6, color=GOLD_LIGHT, alpha=0.72)
    stroke_ink_polyline(gold, [(cx - 6, my + 6), (cx - 88, my + 52), (cx - 170, my + 34)], width=1.6, color=GOLD_LIGHT, alpha=0.72)

    # 5 Tilting, Fractured Geological Strata layers split wide by the abyssal rift!
    strata_defs = [
        (0.0,   14.0, (0.31, 0.22, 0.14), 0.64, "chevron"),
        (50.0,  16.0, PIG_INDIGO,         0.56, "hatch"),
        (108.0, 20.0, PIG_TEAL,           0.48, "wave"),
        (170.0, 18.0, PIG_INDIGO_DEEP,    0.70, "columns"),
        (234.0, 18.0, PIG_INDIGO_DEEP,    0.88, "cross"),
    ]
    strata_lines = []
    for idx, (dy, amp_w, col, a, pat) in enumerate(strata_defs):
        pts = []
        for x in np.linspace(ix0, ix1, 46):
            d_mid = abs(x - cx)
            tilt = max(0.0, (340.0 - d_mid) / 340.0) * (18.0 + idx * 14.0)
            wave = math.sin(x * 0.021 + idx * 1.4) * (amp_w * 0.42)
            pts.append((float(x), float(horizon_y + dy + tilt + wave)))
        strata_lines.append((pts, col, a, pat))
    for i, (pts, col, a, pat) in enumerate(strata_lines):
        wash.save(); wash.move_to(*pts[0])
        for p in pts[1:]:
            wash.line_to(*p)
        wash.line_to(ix1, iy1); wash.line_to(ix0, iy1); wash.close_path()
        wash.set_source_rgba(*col, a); wash.fill(); wash.restore()
        ink.save(); ink.move_to(*pts[0])
        for p in pts[1:]:
            ink.line_to(*p)
        if i + 1 < len(strata_lines):
            for p in reversed(strata_lines[i + 1][0]):
                ink.line_to(*p)
        else:
            ink.line_to(ix1, iy1); ink.line_to(ix0, iy1)
        ink.close_path(); ink.clip()
        if pat == "chevron":
            for zx in np.arange(ix0, ix1, 24.0):
                zy = horizon_y + 12 + (int(zx) % 48 == 0) * 6
                stroke_ink_polyline(ink, [(zx, zy + 16), (zx + 12, zy), (zx + 24, zy + 16)], width=1.4, color=INK_DARK, alpha=0.65)
        elif pat == "hatch":
            hatch_box_clipped(ink, (ix0, horizon_y + 30, ix1, iy1), spacing=6.0, angle_deg=-38, color=INK_DARK, alpha=0.45)
        elif pat == "wave":
            for wy in np.arange(horizon_y + 100, horizon_y + 195, 12.0):
                wpts = [(x, wy + math.sin(x * 0.08 + wy * 0.1) * 5.0) for x in np.linspace(ix0, ix1, 68)]
                stroke_ink_polyline(ink, wpts, width=1.1, color=INK_IVORY, alpha=0.25)
        elif pat == "columns":
            for bx in np.arange(ix0, ix1, 16.0):
                stroke_ink_polyline(ink, [(bx, horizon_y + 150), (bx, horizon_y + 280)], width=1.4, color=INK_DARK, alpha=0.62)
        else:
            hatch_box_clipped(ink, (ix0, horizon_y + 215, ix1, iy1), spacing=5.0, angle_deg=-44, color=INK_DARK, alpha=0.66, cross=True)
        ink.restore()
        stroke_ink_polyline(ink, pts, width=2.8 if i == 0 else 2.1, color=INK_DARK, alpha=0.94, rng=rng, amp=0.65, incise_highlight=(i == 0))

    # Wide jagged FRACTURING ABYSSAL CHASM splitting the whole world in two!
    rift_l = [(cx - 108, horizon_y + 2), (cx - 168, horizon_y + 68), (cx - 134, horizon_y + 126),
              (cx - 216, horizon_y + 198), (cx - 168, horizon_y + 266), (cx - 248, iy1 + 4)]
    rift_r = [(cx + 108, horizon_y + 2), (cx + 162, horizon_y + 72), (cx + 128, horizon_y + 132),
              (cx + 210, horizon_y + 202), (cx + 174, horizon_y + 264), (cx + 242, iy1 + 4)]
    rift_poly = rift_l + list(reversed(rift_r))
    ink.new_path(); ink.move_to(*rift_poly[0])
    for p in rift_poly[1:]:
        ink.line_to(*p)
    ink.close_path()
    rg = cairo.LinearGradient(cx, horizon_y, cx, iy1)
    rg.add_color_stop_rgba(0.0, 0.06, 0.04, 0.06, 0.96)
    rg.add_color_stop_rgba(0.55, 0.08, 0.07, 0.14, 0.98)
    rg.add_color_stop_rgba(1.0, 0.16, 0.10, 0.25, 1.0)
    ink.set_source(rg); ink.fill_preserve()
    ink.set_source_rgba(*GOLD_MID, 0.78); ink.set_line_width(2.2); ink.stroke()

    # Tilted crumbling cliff halves with detailed crooked manor halves + chimney/shingles cracking apart!
    for side in (-1, 1):
        ink.save(); ink.translate(cx + side * 68.0, horizon_y + 2.0); ink.rotate(side * 0.08)
        gold.save(); gold.translate(cx + side * 68.0, horizon_y + 2.0); gold.rotate(side * 0.08)
        if side == -1:
            half = [(-98, 10), (-94, -44), (-114, -40), (-60, -84), (-44, -70), (-30, -76),
                    (-38, -104), (-52, -98), (12, -148), (18, -128), (10, -110), (22, -88),
                    (12, -62), (24, -36), (14, -12), (22, 10)]
        else:
            half = [(-18, 10), (-12, -18), (-22, -46), (-10, -74), (-20, -106), (-10, -138),
                    (22, -112), (26, -150), (42, -148), (38, -98), (54, -84), (106, -42), (88, -44), (92, 10)]
        ink.new_path(); ink.move_to(*half[0])
        for p in half[1:]:
            ink.line_to(*p)
        ink.close_path(); ink.set_source_rgba(*INK_DARK, 0.98); ink.fill_preserve()
        ink.set_source_rgba(*INK_IVORY, 0.36); ink.set_line_width(1.5); ink.stroke()
        # Subtle roof shingle etch lines
        for ry_s in (0.35, 0.62):
            stroke_ink_polyline(ink, [(side * 12, -122 + ry_s * 34), (side * 46, -98 + ry_s * 24)],
                                width=1.0, color=INK_IVORY, alpha=0.22)
        # Lit glowing amber windows on each fractured manor half
        for wx_o, wy_o, ww, wh in ([(side * 34, -46, 10, 20), (side * 12, -96, 8, 16)]):
            gold.arc(wx_o, wy_o, ww * 0.5, math.pi, 0)
            gold.line_to(wx_o + ww * 0.5, wy_o + wh); gold.line_to(wx_o - ww * 0.5, wy_o + wh); gold.close_path()
            gold.set_source_rgba(*GOLD_LIGHT, 0.92); gold.fill()
        gold.restore(); ink.restore()

    # Flanking gnarled trees clutching the outer cliff ledges
    for side in (-1, 1):
        tx, ty = cx + side * 340, horizon_y + 8
        trunk = cubic_pts((tx, ty), (tx - side * 20, ty - 42), (tx + side * 24, ty - 88), (tx - side * 12, ty - 134), 20)
        stroke_tapered_curve(ink, trunk, 14, 6.2, 1.4, color=INK_DARK)
        for tp, ang, blen in [(0.40, -0.8, 52), (0.62, 0.65, 44), (0.80, -0.5, 32)]:
            bx, by = trunk[int(tp * (len(trunk) - 1))]
            ex, ey = bx + side * math.cos(ang) * blen, by - abs(math.sin(ang)) * blen - 8
            stroke_tapered_curve(ink, [(bx, by), ((bx + ex) * 0.5, by - 14), (ex, ey)], 4.8, 2.2, 0.6, color=INK_DARK)

    # THE 4 SACRED MEMORY SEALS plummeting down the fracturing abyss on golden threads!
    seal_positions = [
        (cx - 78, horizon_y + 92,  34.0, 0),
        (cx + 82, horizon_y + 150, 34.0, 1),
        (cx - 64, horizon_y + 216, 34.0, 2),
        (cx + 12, horizon_y + 278, 38.0, 3),
    ]
    # Dotted golden descent threads connecting manor crack -> all 4 seals
    gold.save(); gold.set_dash([4.0, 8.0]); gold.set_source_rgba(*GOLD_LIGHT, 0.65); gold.set_line_width(1.6)
    for sx, sy, sr, _ in seal_positions:
        pts = cubic_pts((cx, horizon_y - 16), (sx * 0.4 + cx * 0.6, horizon_y + 24), (sx, sy - 64), (sx, sy - sr), 18)
        gold.move_to(*pts[0])
        for p in pts[1:]:
            gold.line_to(*p)
        gold.stroke()
    gold.restore()

    for sx, sy, sr, kind in seal_positions:
        draw_seal_emblem(ink, gold, sx, sy, sr, kind)

    # Extra falling memory-star sparks
    for _ in range(36):
        sx = rng.uniform(cx - 180, cx + 180)
        sy = rng.uniform(horizon_y + 18, iy1 - 24)
        draw_star_diamond(gold, sx, sy, rng.uniform(2.5, 6.2), 1.4, points=4, fill_rgba=(*GOLD_LIGHT, rng.uniform(0.55, 0.96)))

    draw_ink_splatter(ink, rng, cx, horizon_y + 155, 250, 56, color=INK_DARK, max_r=2.1, alpha=0.40)
    for c in (ink, wash):
        c.restore()
    return finalize_codex_page(parch, tooth, ink_s, wash_s, gold_s, glow_tint=GOLD_MID, glow_strength=0.60, seed=501)


# ---------------------------------------------------------------------------
# CODEX PAGE 2 (v3): MAPA JEROGLÍFICO DE LOS 4 REINOS SUBTERRÁNEOS
# ---------------------------------------------------------------------------
def build_page_2_reinos() -> Image.Image:
    rng = np.random.default_rng(502)
    parch, tooth = build_parchment_canvas(CODEX_W, CODEX_H, seed=502)
    ink_s, ink = new_cairo_surface(CODEX_W, CODEX_H)
    wash_s, wash = new_cairo_surface(CODEX_W, CODEX_H)
    gold_s, gold = new_cairo_surface(CODEX_W, CODEX_H)

    ix0, iy0, ix1, iy1 = draw_codex_frame(ink, gold, rng, [2, 8, 4, 3, 5, 1, 9, 0, 7, 6], accent=PIG_TEAL_BRIGHT)
    for c in (ink, wash):
        c.save(); c.rectangle(ix0, iy0, ix1 - ix0, iy1 - iy0); c.clip()

    # Background topographic subterranean cartography rings & hatch lines
    cx_all, cy_all = (ix0 + ix1) * 0.5, (iy0 + iy1) * 0.5
    ink.save(); ink.set_source_rgba(*INK_UMBER, 0.16); ink.set_line_width(1.0)
    for rad in (140, 220, 310, 410, 520, 620):
        ink.arc(cx_all, cy_all + 220, rad, math.pi, math.tau); ink.stroke()
    ink.restore()

    # 4 Staggered Gothic Arched Cartography Vignettes (descending left -> right!)
    panels = [
        (ix0 + 148, iy0 + 82,  218, 392, 0, PIG_TEAL),
        (ix0 + 414, iy0 + 108, 218, 392, 1, (0.14, 0.34, 0.25)),
        (ix0 + 680, iy0 + 134, 218, 392, 2, (0.34, 0.23, 0.11)),
        (ix0 + 946, iy0 + 160, 218, 392, 3, (0.24, 0.13, 0.34)),
    ]

    # Glowing dotted golden pilgrim descent route linking ALL 4 realms!
    gold.save(); gold.set_dash([6.0, 9.0]); gold.set_source_rgba(*GOLD_LIGHT, 0.85); gold.set_line_width(2.4)
    route = [(px, py + ph * 0.56) for px, py, pw, ph, _, _ in panels]
    for i in range(len(route) - 1):
        p0, p1 = route[i], route[i + 1]
        pts = cubic_pts(p0, (p0[0] + 90, p0[1] - 48), (p1[0] - 90, p1[1] + 48), p1, 20)
        gold.move_to(*pts[0])
        for p in pts[1:]:
            gold.line_to(*p)
        gold.stroke()
    gold.restore()

    def arch_path(c: cairo.Context, pcx: float, top_y: float, pw: float, ph: float) -> None:
        hw = pw * 0.5
        bot_y = min(iy1 - 12.0, top_y + ph)
        c.new_path()
        c.move_to(pcx - hw, bot_y)
        c.line_to(pcx - hw, top_y + hw * 0.92)
        c.curve_to(pcx - hw * 0.92, top_y + hw * 0.22, pcx - hw * 0.28, top_y + 6, pcx, top_y)
        c.curve_to(pcx + hw * 0.28, top_y + 6, pcx + hw * 0.92, top_y + hw * 0.22, pcx + hw, top_y + hw * 0.92)
        c.line_to(pcx + hw, bot_y); c.close_path()

    for pcx, ptop, pw, ph, kind, tint in panels:
        pbot = min(iy1 - 12.0, ptop + ph)
        hw = pw * 0.5
        # Soft realm shadow + mineral wash inside pointed arch
        arch_path(wash, pcx, ptop, pw, ph)
        wg = cairo.LinearGradient(pcx, ptop, pcx, pbot)
        wg.add_color_stop_rgba(0.0, *PIG_INDIGO_DEEP, 0.92)
        wg.add_color_stop_rgba(0.55, *tint, 0.62)
        wg.add_color_stop_rgba(1.0, *PIG_INDIGO_DEEP, 0.94)
        wash.set_source(wg); wash.fill()

        ink.save(); gold.save()
        arch_path(ink, pcx, ptop, pw, ph); ink.clip()
        arch_path(gold, pcx, ptop, pw, ph); gold.clip()

        if kind == 0:  # CAP I: Cavernas del Eco (stalactites, cyan crystals, descending lantern steps!)
            for ox, ws, hs in [(-66, 36, 98), (-22, 26, 72), (24, 30, 82), (68, 38, 108)]:
                draw_jagged_stalactite(ink, rng, pcx + ox, ptop + 22, ws, hs)
            # Distant dark arch doorway + stone floor terrace
            ink.rectangle(pcx - hw, pbot - 108, pw, 108); ink.set_source_rgba(0.08, 0.09, 0.12, 0.92); ink.fill()
            for sy_step in range(5):
                yy = pbot - 96 + sy_step * 18
                stroke_ink_polyline(ink, [(pcx - 42 - sy_step * 6, yy), (pcx + 42 + sy_step * 6, yy)], width=2.2, color=INK_IVORY, alpha=0.35)
            # Faceted glowing teal crystal clusters with dark basalt collars & specular ridges
            for cx_cr, cy_cr, sc in [(pcx - 54, pbot - 64, 1.0), (pcx + 56, pbot - 52, 0.88), (pcx - 28, pbot - 36, 0.68)]:
                pts = [(cx_cr, cy_cr - 56 * sc), (cx_cr + 17 * sc, cy_cr - 14 * sc),
                       (cx_cr + 12 * sc, cy_cr + 22 * sc), (cx_cr - 14 * sc, cy_cr + 22 * sc), (cx_cr - 18 * sc, cy_cr - 10 * sc)]
                gold.new_path(); gold.move_to(*pts[0])
                for p in pts[1:]:
                    gold.line_to(*p)
                gold.close_path()
                cg_cr = cairo.LinearGradient(cx_cr - 16 * sc, cy_cr - 56 * sc, cx_cr + 16 * sc, cy_cr + 22 * sc)
                cg_cr.add_color_stop_rgba(0.0, *INK_IVORY, 0.98)
                cg_cr.add_color_stop_rgba(0.36, *PIG_TEAL_BRIGHT, 0.96)
                cg_cr.add_color_stop_rgba(1.0, *PIG_TEAL, 0.94)
                gold.set_source(cg_cr); gold.fill()
                ink.new_path(); ink.move_to(*pts[0])
                for p in pts[1:]:
                    ink.line_to(*p)
                ink.close_path(); ink.set_source_rgba(*INK_DARK, 0.95); ink.set_line_width(1.8); ink.stroke()
                # Inner crystal facet ridge & rock collar base
                stroke_ink_polyline(ink, [(cx_cr, cy_cr - 52 * sc), (cx_cr - 2 * sc, cy_cr + 20 * sc)], width=1.1, color=INK_IVORY, alpha=0.68)
                stroke_ink_polyline(ink, [(cx_cr - 22 * sc, cy_cr + 22 * sc), (cx_cr + 20 * sc, cy_cr + 22 * sc)], width=4.0, color=INK_DARK, alpha=0.92)
            # Hanging echo lantern
            draw_glyph(gold, 9, pcx, ptop + 132, 34.0, color=INK_DARK, alpha=0.95, accent=GOLD_LIGHT)

        elif kind == 1:  # CAP II: Invernadero Sumergido (flooded glass dome, giant roots & hanging vines!)
            water_y = pbot - 122.0
            # Ribbed gothic glass conservatory dome
            ink.save(); ink.set_source_rgba(*INK_IVORY, 0.32); ink.set_line_width(2.0)
            for rx_frac in (0.4, 0.72, 1.0):
                ink.save(); ink.translate(pcx, water_y - 20); ink.scale(rx_frac, 1.0)
                ink.arc(0, 0, hw - 14, math.pi, 0); ink.stroke(); ink.restore()
            for hy_r in (water_y - 96, water_y - 62, water_y - 32):
                ink.move_to(pcx - hw + 14, hy_r); ink.line_to(pcx + hw - 14, hy_r); ink.stroke()
            ink.restore()
            # Giant sinuous dark roots & organic asymmetrical hanging vines cascading into water
            vine_defs = [
                (pcx - 76, ptop + 28, pcx - 24, ptop + 112, pcx - 86, water_y - 34, pcx - 38, water_y + 44, -1),
                (pcx + 68, ptop + 36, pcx + 18, ptop + 104, pcx + 84, water_y - 48, pcx + 50, water_y + 32, 1),
                (pcx - 10, ptop + 18, pcx + 28, ptop + 96, pcx - 32, water_y - 52, pcx + 6, water_y + 18, 1),
            ]
            for x0, y0, x1, y1, x2, y2, x3, y3, sd in vine_defs:
                vine = cubic_pts((x0, y0), (x1, y1), (x2, y2), (x3, y3), 22)
                stroke_tapered_curve(ink, vine, 8.5, 4.8, 1.4, color=(0.06, 0.12, 0.08))
                for t_l in (0.24, 0.44, 0.64, 0.80):
                    lx, ly = vine[int(t_l * (len(vine) - 1))]
                    gold.save(); gold.translate(lx, ly); gold.rotate(sd * 0.65)
                    gold.new_path(); gold.move_to(0, -10); gold.curve_to(9, -3, 7, 7, 0, 10); gold.curve_to(-7, 7, -9, -3, 0, -10)
                    gold.close_path(); gold.set_source_rgba(0.32, 0.72, 0.44, 0.86); gold.fill(); gold.restore()
            # Submerged turquoise water-line waves & sunken archway
            wg_w = cairo.LinearGradient(pcx, water_y, pcx, pbot)
            wg_w.add_color_stop_rgba(0.0, 0.16, 0.48, 0.46, 0.78)
            wg_w.add_color_stop_rgba(1.0, 0.04, 0.12, 0.18, 0.96)
            ink.set_source(wg_w); ink.rectangle(pcx - hw, water_y, pw, pbot - water_y); ink.fill()
            for dy_w in (0, 22, 46, 72):
                wpts = [(x, water_y + dy_w + math.sin(x * 0.08 + dy_w) * 4.5) for x in np.linspace(pcx - hw, pcx + hw, 28)]
                stroke_ink_polyline(gold, wpts, width=1.6 if dy_w == 0 else 1.0, color=PIG_TEAL_BRIGHT, alpha=0.65 - dy_w * 0.005)
            # Sunken doorway silhouette under water
            ink.arc(pcx, pbot - 36, 26.0, math.pi, 0); ink.line_to(pcx + 26, pbot); ink.line_to(pcx - 26, pbot); ink.close_path()
            ink.set_source_rgba(0.03, 0.07, 0.09, 0.90); ink.fill()

        elif kind == 2:  # CAP III: Torre del Reloj Roto (tilted clocktower, giant broken brass gears, pendulum!)
            # Giant background interlocking gear silhouettes
            for gx, gy, gr, teeth in [(pcx - 56, ptop + 148, 52, 10), (pcx + 58, pbot - 108, 62, 12)]:
                ink.save(); ink.translate(gx, gy)
                for i in range(teeth):
                    a = i * math.tau / teeth
                    ink.save(); ink.rotate(a); ink.rectangle(-5, -gr - 9, 10, 14)
                    ink.set_source_rgba(*GOLD_DARK, 0.78); ink.fill(); ink.restore()
                ink.arc(0, 0, gr, 0, math.tau); ink.set_source_rgba(*GOLD_DARK, 0.70); ink.fill_preserve()
                ink.set_source_rgba(*INK_DARK, 0.92); ink.set_line_width(2.0); ink.stroke()
                ink.arc(0, 0, gr * 0.56, 0, math.tau); ink.set_source_rgba(0.09, 0.07, 0.06, 0.95); ink.fill()
                ink.restore()
            # Tilted fractured clocktower body
            ink.save(); ink.translate(pcx, pbot + 8); ink.rotate(-0.085)
            gold.save(); gold.translate(pcx, pbot + 8); gold.rotate(-0.085)
            tower = [(-56, 0), (-48, -228), (-60, -228), (0, -304), (58, -228), (46, -228), (56, 0)]
            ink.new_path(); ink.move_to(*tower[0])
            for p in tower[1:]:
                ink.line_to(*p)
            ink.close_path(); ink.set_source_rgba(0.08, 0.06, 0.05, 0.98); ink.fill_preserve()
            ink.set_source_rgba(*GOLD_MID, 0.70); ink.set_line_width(1.8); ink.stroke()
            # Shattered clock face dial (tick marks, NO Roman text/numbers!)
            gold.arc(0, -172, 36.0, 0, math.tau)
            gold.set_source_rgba(*GOLD_LIGHT, 0.90); gold.set_line_width(2.6); gold.stroke()
            for i in range(12):
                a = i * math.tau / 12.0
                gold.move_to(math.cos(a) * 26, -172 + math.sin(a) * 26)
                gold.line_to(math.cos(a) * 34, -172 + math.sin(a) * 34)
            gold.set_line_width(1.6); gold.stroke()
            # Bent clock hands & broken pendulum hanging below
            gold.move_to(0, -172); gold.line_to(-16, -196); gold.move_to(0, -172); gold.line_to(22, -162)
            gold.set_source_rgba(*INK_IVORY, 0.95); gold.set_line_width(2.6); gold.stroke()
            stroke_ink_polyline(gold, [(0, -124), (16, -42)], width=2.2, color=GOLD_MID)
            gold.arc(16, -40, 12.0, 0, math.tau); gold.set_source_rgba(*GOLD_LIGHT, 0.95); gold.fill()
            gold.restore(); ink.restore()

        else:  # CAP IV: Corazón del Despertar (radiant concentric celestial heart-eye + broken chains!)
            ey_c = ptop + ph * 0.44
            # Blazing dawn sunburst rays
            for i in range(32):
                a = i * math.tau / 32.0
                gold.move_to(pcx + math.cos(a) * 34, ey_c + math.sin(a) * 34)
                gold.line_to(pcx + math.cos(a) * (150 if i % 2 == 0 else 112), ey_c + math.sin(a) * (150 if i % 2 == 0 else 112))
                gold.set_source_rgba(*(PIG_VIOLET_PALE if i % 2 == 0 else GOLD_LIGHT), 0.36)
                gold.set_line_width(1.8 if i % 2 == 0 else 1.0); gold.stroke()
            # Shattered outward-snapping iron chains
            for ang in (-2.5, -0.65, 0.72, 2.42):
                pts = [(pcx + math.cos(ang) * r_c, ey_c + math.sin(ang) * r_c) for r_c in (62, 86, 108)]
                stroke_ink_polyline(ink, pts, width=5.6, color=INK_DARK)
                stroke_ink_polyline(gold, pts[:2], width=1.8, color=GOLD_MID, alpha=0.80)
            # Concentric celestial rings + Awakening Heart-Eye!
            for rad, lw, col in [(62, 2.2, GOLD_MID), (46, 1.8, PIG_VIOLET_PALE)]:
                gold.arc(pcx, ey_c, rad, 0, math.tau); gold.set_source_rgba(*col, 0.92); gold.set_line_width(lw); gold.stroke()
            gold.new_path()
            gold.move_to(pcx - 42, ey_c)
            gold.curve_to(pcx - 18, ey_c - 30, pcx + 18, ey_c - 30, pcx + 42, ey_c)
            gold.curve_to(pcx + 18, ey_c + 30, pcx - 18, ey_c + 30, pcx - 42, ey_c)
            gold.close_path(); _fill_and_ink(gold, (*INK_IVORY, 0.98), 2.2)
            gold.arc(pcx, ey_c, 13.0, 0, math.tau); gold.set_source_rgba(*PIG_VIOLET, 0.98); gold.fill()
            draw_star_diamond(gold, pcx, ey_c, 7.5, 2.4, fill_rgba=(*GOLD_LIGHT, 1.0))

        ink.restore(); gold.restore()

        # Ornate pointed-arch ink + gold frame around realm vignette
        arch_path(ink, pcx, ptop, pw, ph)
        ink.set_source_rgba(*INK_DARK, 0.96); ink.set_line_width(4.2); ink.stroke()
        arch_path(gold, pcx, ptop, pw, ph)
        gold.set_source_rgba(*GOLD_MID, 0.85); gold.set_line_width(1.6); gold.stroke()
        # Crown each kingdom arch with its matching Sacred Memory Seal!
        draw_seal_emblem(ink, gold, pcx, ptop - 4.0, 27.0, kind)

    draw_ink_splatter(ink, rng, cx_all, cy_all, 420, 48, color=INK_DARK, max_r=1.9, alpha=0.30)
    for c in (ink, wash):
        c.restore()
    return finalize_codex_page(parch, tooth, ink_s, wash_s, gold_s, glow_tint=GOLD_MID, glow_strength=0.58, seed=502)


def _overlay_cairo_on_pil(img: Image.Image, draw_fn: Callable[[cairo.Context, cairo.Context], None],
                          glow_tint: tuple[float, float, float] | None = None, glow_strength: float = 0.52) -> Image.Image:
    base = np.asarray(img, dtype=np.float32) / 255.0
    h, w, _ = base.shape
    canvas = np.concatenate([base, np.ones((h, w, 1), dtype=np.float32)], axis=-1)
    ink_s, ink = new_cairo_surface(w, h)
    gold_s, gold = new_cairo_surface(w, h)
    draw_fn(ink, gold)
    canvas = alpha_over(canvas, surface_to_rgba(ink_s))
    g_arr = surface_to_rgba(gold_s)
    canvas = alpha_over(canvas, add_layer_bloom(g_arr, sigma=7.0, strength=glow_strength, tint=glow_tint))
    canvas = alpha_over(canvas, g_arr)
    return rgba_to_pil(canvas, mode="RGB")


def build_page_3_hombre_vacio() -> Image.Image:
    """First Guardian: El Hombre Vacío sealing the threshold of ALL 4 realms."""
    base = build_page_2_hombre_vacio()
    def overlay(ink: cairo.Context, gold: cairo.Context) -> None:
        # 4 Sacred Seal lock-medallions chained across the colossal doorway wings!
        cx = CODEX_W * 0.5
        for sx, sy, kind in [
            (cx - 216, 294, 0),
            (cx + 216, 294, 1),
            (cx - 216, 434, 2),
            (cx + 216, 434, 3),
        ]:
            stroke_ink_polyline(ink, [(sx, sy - 26), (cx + (-1 if sx < cx else 1) * 140, sy - 10)], width=2.4, color=GOLD_DARK, alpha=0.75)
            draw_seal_emblem(ink, gold, sx, sy, 22.0, kind)
    return _overlay_cairo_on_pil(base, overlay, glow_tint=PIG_VIOLET_PALE, glow_strength=0.45)


def build_page_4_errantes() -> Image.Image:
    """Errantes descending the SHIFTING multi-path subterranean labyrinth."""
    base = build_page_3_errantes()
    def overlay(ink: cairo.Context, gold: cairo.Context) -> None:
        # Subtle shifting-labyrinth drafting arcs & phantom alternate chamber doorways
        cx, cy = CODEX_W * 0.5 + 34.0, CODEX_H * 0.5 + 24.0
        ink.save(); ink.set_source_rgba(*INK_IVORY, 0.22); ink.set_line_width(1.2); ink.set_dash([6.0, 9.0])
        ink.arc(cx, cy, 240.0, 0, math.tau); ink.stroke()
        ink.arc(cx, cy, 336.0, 0, math.tau); ink.stroke()
        ink.restore()
        # Subtle directional compass notches hinting at rotating/shifting floors
        for ang in (0.4, 2.0, 3.8, 5.2):
            px, py = cx + math.cos(ang) * 336.0, cy + math.sin(ang) * 204.0
            draw_star_diamond(gold, px, py, 8.0, 2.8, points=4, fill_rgba=(*PIG_TEAL_BRIGHT, 0.85))
    return _overlay_cairo_on_pil(base, overlay, glow_tint=PIG_TEAL_BRIGHT, glow_strength=0.40)


def build_page_5_pacto() -> Image.Image:
    """Pacto de los Ecos — upgrades left weapon cartouche to showcase ALL 9 weapons!"""
    base = build_page_4_pacto()
    def overlay(ink: cairo.Context, gold: cairo.Context) -> None:
        ix0, iy0, ix1, iy1 = 90.0, 84.0, CODEX_W - 90.0, CODEX_H - 84.0
        bridge_y = iy1 - 50.0
        lx_c = ix0 + 148.0
        # Repaint recessed left cartouche interior cleanly with warm indigo-parchment backing
        ink.new_path()
        ink.move_to(lx_c - 95, iy0 + 44); ink.line_to(lx_c, iy0 + 22); ink.line_to(lx_c + 95, iy0 + 44)
        ink.line_to(lx_c + 95, bridge_y - 25); ink.line_to(lx_c - 95, bridge_y - 25); ink.close_path()
        ink.set_source_rgba(0.68, 0.61, 0.49, 0.96); ink.fill_preserve()
        ink.set_source_rgba(*GOLD_MID, 0.72); ink.set_line_width(1.3); ink.stroke()

        # Draw 7 signature engraved weapons incl. NEW Lanza de Rayo & Grimorio del Eco!
        kinds = ["pistol", "shotgun", "rifle", "staff", "crossbow", "spear", "tome", "revolver"]
        ys = np.linspace(iy0 + 76.0, bridge_y - 52.0, len(kinds))
        for idx, (wk, wy) in enumerate(zip(kinds, ys)):
            ink.save(); gold.save()
            ink.translate(lx_c, float(wy)); gold.translate(lx_c, float(wy))
            ink.set_source_rgba(*INK_DARK, 0.96)
            if wk == "pistol":
                ink.new_path(); ink.move_to(-40, 15); ink.curve_to(-34, 1, -22, -2, -12, -2)
                ink.line_to(-12, -10); ink.line_to(38, -10); ink.line_to(38, 0); ink.line_to(-10, 0); ink.line_to(-28, 17); ink.close_path(); ink.fill()
                gold.rectangle(-10, -9, 13, 10); gold.set_source_rgba(*GOLD_MID, 0.96); gold.fill()
            elif wk == "shotgun":
                ink.new_path(); ink.move_to(-52, 13); ink.line_to(-20, 0); ink.line_to(48, -2); ink.line_to(56, -7); ink.line_to(56, 7); ink.line_to(48, 4); ink.line_to(-18, 5); ink.line_to(-46, 17); ink.close_path(); ink.fill()
                gold.rectangle(8, -5, 36, 9); gold.set_source_rgba(*PIG_COPPER_LIGHT, 0.92); gold.fill()
            elif wk == "rifle":
                ink.new_path(); ink.move_to(-60, 10); ink.line_to(-24, -1); ink.line_to(60, -1); ink.line_to(60, -6); ink.line_to(-24, -6); ink.line_to(-58, 2); ink.close_path(); ink.fill()
                gold.move_to(-4, -3.5); gold.line_to(50, -3.5); gold.set_source_rgba(*PIG_TEAL_BRIGHT, 0.96); gold.set_line_width(2.0); gold.stroke()
            elif wk == "staff":
                stroke_tapered_curve(ink, [(-54, 4), (-10, 0), (32, 0)], 4.0, 5.2, 6.4, color=INK_DARK)
                ink.arc(40, 0, 10.0, math.radians(-130), math.radians(130)); ink.set_line_width(2.4); ink.stroke()
                gold.arc(42, 0, 6.0, 0, math.tau); gold.set_source_rgba(*GOLD_LIGHT, 0.96); gold.fill()
            elif wk == "crossbow":
                stroke_ink_polyline(ink, [(-46, 0), (38, 0)], width=4.2, color=INK_DARK)
                stroke_ink_polyline(ink, cubic_pts((18, -20), (34, -8), (34, 8), (18, 20), 14), width=3.2, color=INK_DARK)
                stroke_ink_polyline(gold, [(18, -19), (-14, 0), (18, 19)], width=1.2, color=GOLD_LIGHT)
            elif wk == "spear":  # NEW Lanza de Rayo!
                stroke_ink_polyline(ink, [(-58, 2), (34, -1)], width=4.2, color=INK_DARK)
                for cx_r in (4, 15, 26):
                    gold.rectangle(cx_r - 2, -7, 4, 13); gold.set_source_rgba(*PIG_TEAL_BRIGHT, 0.96); gold.fill()
                gold.new_path(); gold.move_to(32, -1); gold.line_to(46, -9); gold.line_to(64, -1); gold.line_to(46, 7); gold.close_path()
                gold.set_source_rgba(*PIG_TEAL_BRIGHT, 0.98); gold.fill()
            elif wk == "tome":  # NEW Grimorio del Eco!
                ink.new_path(); ink.move_to(-26, -12); ink.line_to(0, -6); ink.line_to(26, -12); ink.line_to(22, 12); ink.line_to(0, 17); ink.line_to(-22, 12); ink.close_path(); ink.fill()
                gold.new_path(); gold.move_to(-20, -9); gold.line_to(0, -4); gold.line_to(20, -9); gold.line_to(17, 9); gold.line_to(0, 13); gold.line_to(-17, 9); gold.close_path()
                gold.set_source_rgba(*PIG_VIOLET_PALE, 0.92); gold.fill()
                draw_star_diamond(gold, 0, -13, 6.0, 2.0, fill_rgba=(*PIG_TEAL_BRIGHT, 0.98))
            else:  # Void Revolver
                ink.new_path(); ink.move_to(-42, 17); ink.curve_to(-34, 2, -22, 0, -12, 0); ink.line_to(-12, -10)
                ink.line_to(46, -10); ink.line_to(52, -3); ink.line_to(44, 2); ink.line_to(22, 2); ink.line_to(16, 7); ink.line_to(-14, 2); ink.line_to(-30, 18); ink.close_path(); ink.fill()
                gold.arc(-6, -5, 9.0, 0, math.tau); gold.set_source_rgba(*PIG_VIOLET_PALE, 0.98); gold.fill()
                gold.arc(46, -14, 5.2, math.radians(-115), math.radians(115)); gold.set_line_width(1.6); gold.stroke()
            ink.restore(); gold.restore()
            if idx < len(kinds) - 1:
                yy = float((wy + ys[idx + 1]) * 0.5)
                stroke_ink_polyline(ink, [(lx_c - 66, yy), (lx_c + 66, yy)], width=0.9, color=INK_SEPIA, alpha=0.45)
    return _overlay_cairo_on_pil(base, overlay, glow_tint=GOLD_MID, glow_strength=0.42)


def draw_new_weapon_icon(name: str) -> Image.Image:
    """2 New v3 Weapons: wpn_lanza_rayo & wpn_grimorio_eco (256x256 RGBA)."""
    s_base, ctx = new_cairo_surface(ICON_S, ICON_S)
    s_glow, glow = new_cairo_surface(ICON_S, ICON_S)
    cx, cy = 128.0, 128.0

    copper_g = cairo.LinearGradient(0, -18, 0, 18)
    copper_g.add_color_stop_rgba(0.0, *PIG_COPPER_LIGHT, 1.0)
    copper_g.add_color_stop_rgba(0.55, *PIG_COPPER, 1.0)
    copper_g.add_color_stop_rgba(1.0, 0.34, 0.16, 0.08, 1.0)

    if name == "wpn_lanza_rayo":
        for c in (ctx, glow):
            c.save(); c.translate(cx, cy); c.rotate(math.radians(-38.0))
        # Long copper Tesla spear shaft + iron grip butt cap
        ctx.rectangle(-122, -7, 152, 14)
        _fill_and_ink(ctx, copper_g, 3.8, rim=(*GOLD_LIGHT, 0.45))
        ctx.rectangle(-126, -11, 18, 22)
        _fill_and_ink(ctx, gold_linear_pattern(-126, -11, -108, 11, 1.0), 3.4)
        # 3 Glowing turquoise Tesla induction coils
        for tx in (-26, -2, 22):
            ctx.rectangle(tx - 6, -22, 12, 44)
            _fill_and_ink(ctx, gold_linear_pattern(tx - 6, -22, tx + 6, 22, 1.0), 3.0)
            glow.rectangle(tx - 3, -24, 6, 48)
            glow.set_source_rgba(*PIG_TEAL_BRIGHT, 0.98); glow.fill()
        # Flared collar guard
        ctx.new_path(); ctx.move_to(32, -26); ctx.line_to(48, -14); ctx.line_to(48, 14); ctx.line_to(32, 26); ctx.close_path()
        _fill_and_ink(ctx, gold_linear_pattern(32, -26, 48, 26, 1.0), 3.6)
        # Sharp faceted glowing cyan crystal spearhead!
        head = [(42, 0), (74, -24), (126, 0), (74, 24)]
        glow.new_path(); glow.move_to(*head[0])
        for p in head[1:]:
            glow.line_to(*p)
        glow.close_path()
        hg = cairo.LinearGradient(42, -24, 126, 24)
        hg.add_color_stop_rgba(0.0, *PIG_TEAL, 1.0)
        hg.add_color_stop_rgba(0.45, *PIG_TEAL_BRIGHT, 1.0)
        hg.add_color_stop_rgba(1.0, *INK_IVORY, 1.0)
        _fill_and_ink(glow, hg, 3.4)
        glow.move_to(44, 0); glow.line_to(120, 0)
        glow.set_source_rgba(*INK_IVORY, 0.92); glow.set_line_width(2.6); glow.stroke()
        # Jagged crackling electric arcs leaping between coils and tip!
        for arc in [
            [(-22, -22), (-10, -40), (4, -28), (18, -42), (38, -22)],
            [(18, 26), (34, 42), (56, 22), (76, 36), (104, 12)],
        ]:
            stroke_ink_polyline(glow, arc, width=3.4, color=PIG_TEAL_BRIGHT, alpha=0.95)
            stroke_ink_polyline(glow, arc, width=1.4, color=INK_IVORY, alpha=0.98)
        for c in (ctx, glow):
            c.restore()
        tint = PIG_TEAL_BRIGHT

    else:  # wpn_grimorio_eco (floating open iron-bound arcane grimoire!)
        # Dark-leather & iron outer covers angled open heroically
        ctx.save(); glow.save()
        ctx.translate(cx, cy + 8); ctx.rotate(-0.14)
        glow.translate(cx, cy + 8); glow.rotate(-0.14)
        # Back cover bevel
        ctx.new_path()
        ctx.move_to(-96, -34); ctx.line_to(-6, -12); ctx.line_to(8, 2)
        ctx.line_to(22, -12); ctx.line_to(102, -38); ctx.line_to(90, 56)
        ctx.line_to(0, 74); ctx.line_to(-88, 52); ctx.close_path()
        _fill_and_ink(ctx, (0.17, 0.11, 0.16, 1.0), 4.4, rim=(*GOLD_MID, 0.56))
        # Gilded bronze corner brackets
        for bx, by in [(-88, 44), (82, 48), (-90, -28), (94, -32)]:
            ctx.arc(bx, by, 7.5, 0, math.tau)
            _fill_and_ink(ctx, gold_linear_pattern(bx - 7, by - 7, bx + 7, by + 7, 1.0), 2.4)
        # Fanned glowing parchment/arcane pages open upward!
        for side in (-1, 1):
            pts = [
                (0, -14), (side * 42, -34), (side * 86, -24),
                (side * 76, 48), (side * 34, 42), (0, 62),
            ]
            ctx.new_path(); ctx.move_to(*pts[0])
            for p in pts[1:]:
                ctx.line_to(*p)
            ctx.close_path()
            pg = cairo.LinearGradient(0, -34, side * 82, 56)
            pg.add_color_stop_rgba(0.0, *INK_IVORY, 1.0)
            pg.add_color_stop_rgba(0.65, 0.88, 0.81, 0.68, 1.0)
            pg.add_color_stop_rgba(1.0, 0.62, 0.52, 0.44, 1.0)
            _fill_and_ink(ctx, pg, 3.2)
            # Glowing inked rune lines etched across pages
            for ry in (-6, 10, 26):
                stroke_ink_polyline(glow, [(side * 16, ry - 4), (side * 58, ry - 8)], width=3.0, color=PIG_VIOLET, alpha=0.88)
        # Floating glowing cyan-violet echo rune ring rising above open spine!
        glow.save(); glow.translate(0, -58); glow.scale(1.0, 0.44)
        glow.arc(0, 0, 44.0, 0, math.tau)
        glow.set_source_rgba(*PIG_TEAL_BRIGHT, 0.92); glow.set_line_width(4.8); glow.stroke()
        glow.restore()
        draw_star_diamond(glow, 0, -58, 28.0, 9.5, points=4, fill_rgba=(*PIG_VIOLET_PALE, 1.0), stroke_rgba=(*INK_DARK, 0.72), lw=2.0)
        for sx, sy, sr in [(-46, -68, 8.0), (50, -64, 7.5), (0, -96, 6.5)]:
            draw_star_diamond(glow, sx, sy, sr, sr * 0.28, points=4, fill_rgba=(*INK_IVORY, 0.98))
        ctx.restore(); glow.restore()
        tint = PIG_VIOLET_PALE

    return composite_icon_layers(
        surface_to_rgba(s_base), surface_to_rgba(s_glow),
        glow_sigma=7.6, glow_strength=0.72, glow_tint=tint,
        seed=sum(ord(c) for c in name) % 997,
    )


def draw_relic_icon(name: str) -> Image.Image:
    """8 Circular Reliquary Medallions (Pactos del Eco) — 256x256 transparent RGBA."""
    s_base, ctx = new_cairo_surface(ICON_S, ICON_S)
    s_glow, glow = new_cairo_surface(ICON_S, ICON_S)
    s_top, top = new_cairo_surface(ICON_S, ICON_S)
    cx, cy = 128.0, 128.0

    # Distinctive circular hammered-bronze & obsidian Reliquary backing!
    meta = {
        "relic_eco_dividido":   ((0.18, 0.14, 0.06), GOLD_LIGHT),
        "relic_brasa":          ((0.22, 0.08, 0.05), (0.98, 0.44, 0.16)),
        "relic_rebote":         ((0.06, 0.18, 0.19), PIG_TEAL_BRIGHT),
        "relic_paso_fantasma":  ((0.15, 0.08, 0.22), PIG_VIOLET_PALE),
        "relic_sifon":          ((0.06, 0.14, 0.24), (0.36, 0.80, 1.0)),
        "relic_sobrecarga":     ((0.22, 0.16, 0.05), GOLD_LIGHT),
        "relic_salto_sismico":  ((0.19, 0.11, 0.06), PIG_OCHRE_LIGHT),
        "relic_oro":            ((0.18, 0.14, 0.05), GOLD_LIGHT),
    }
    bg_core, tint = meta[name]

    ctx.arc(cx, cy, 108.0, 0, math.tau)
    _fill_and_ink(ctx, gold_linear_pattern(22, 20, 234, 236, 1.0), 5.0)
    ctx.arc(cx, cy, 92.0, 0, math.tau)
    bg = cairo.RadialGradient(cx, cy - 12, 8, cx, cy, 96)
    bg.add_color_stop_rgba(0.0, *bg_core, 1.0)
    bg.add_color_stop_rgba(1.0, 0.04, 0.03, 0.04, 1.0)
    ctx.set_source(bg); ctx.fill_preserve()
    ctx.set_source_rgba(*INK_DARK, 0.92); ctx.set_line_width(3.4); ctx.stroke()
    # 4 cardinal bronze relic lugs
    for a in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
        lx, ly = cx + math.cos(a) * 100.0, cy + math.sin(a) * 100.0
        top.arc(lx, ly, 7.2, 0, math.tau)
        _fill_and_ink(top, gold_linear_pattern(lx - 7, ly - 7, lx + 7, ly + 7, 1.0), 2.2)

    if name == "relic_eco_dividido":
        # Incoming arrow splitting through diamond prism into 3 fanning echo arrows!
        glow.move_to(cx - 72, cy); glow.line_to(cx - 18, cy)
        glow.set_source_rgba(*GOLD_MID, 0.96); glow.set_line_width(6.5); glow.stroke()
        draw_star_diamond(glow, cx - 8, cy, 24.0, 14.0, points=4, fill_rgba=(*INK_IVORY, 0.98), stroke_rgba=(*INK_DARK, 0.8), lw=2.2)
        for dy_t, ang in [(-46, -0.56), (0, 0.0), (46, 0.56)]:
            tx, ty = cx + 62, cy + dy_t
            glow.move_to(cx + 8, cy); glow.line_to(tx, ty)
            glow.set_source_rgba(*GOLD_LIGHT, 0.98); glow.set_line_width(5.6); glow.stroke()
            glow.save(); glow.translate(tx, ty); glow.rotate(ang)
            glow.new_path(); glow.move_to(14, 0); glow.line_to(-10, -10); glow.line_to(-6, 0); glow.line_to(-10, 10); glow.close_path()
            _fill_and_ink(glow, (*INK_IVORY, 1.0), 2.0); glow.restore()

    elif name == "relic_brasa":
        # Cracked glowing volcanic ember coal cradled in forged iron claws + flame!
        fl = cubic_pts((cx, cy - 72), (cx - 28, cy - 36), (cx - 48, cy + 4), (cx - 24, cy + 44), 18)
        fr = cubic_pts((cx, cy - 72), (cx + 28, cy - 36), (cx + 48, cy + 4), (cx + 24, cy + 44), 18)
        glow.new_path(); glow.move_to(*fl[0])
        for p in fl[1:] + list(reversed(fr)):
            glow.line_to(*p)
        glow.close_path()
        fg = cairo.LinearGradient(cx, cy - 72, cx, cy + 44)
        fg.add_color_stop_rgba(0.0, *INK_IVORY, 1.0); fg.add_color_stop_rgba(0.45, *GOLD_LIGHT, 1.0)
        fg.add_color_stop_rgba(0.82, 0.94, 0.30, 0.12, 1.0); fg.add_color_stop_rgba(1.0, *PIG_CRIMSON, 1.0)
        _fill_and_ink(glow, fg, 2.8)
        # Iron cage claws cradling base
        for ox in (-28, 0, 28):
            stroke_tapered_curve(top, [(cx + ox, cy + 62), (cx + ox * 1.15, cy + 28), (cx + ox * 0.72, cy + 2)],
                                 9.5, 6.2, 2.0, color=INK_DARK)
        top.rectangle(cx - 38, cy + 50, 76, 14)
        _fill_and_ink(top, gold_linear_pattern(cx - 38, cy + 50, cx + 38, cy + 64, 1.0), 2.4)

    elif name == "relic_rebote":
        # Two angled carved stone bumpers + ricocheting glowing teal-gold orb!
        stroke_ink_polyline(top, [(cx - 64, cy - 12), (cx - 18, cy - 58)], width=13.0, color=(0.56, 0.56, 0.62))
        stroke_ink_polyline(top, [(cx + 18, cy + 58), (cx + 64, cy + 12)], width=13.0, color=(0.56, 0.56, 0.62))
        bounce = [(cx - 62, cy + 50), (cx - 32, cy - 28), (cx + 34, cy + 28), (cx + 64, cy - 48)]
        glow.save(); glow.set_dash([8.0, 6.0]); glow.set_source_rgba(*PIG_TEAL_BRIGHT, 0.96); glow.set_line_width(5.2)
        glow.move_to(*bounce[0])
        for p in bounce[1:]:
            glow.line_to(*p)
        glow.stroke(); glow.restore()
        glow.arc(cx + 64, cy - 48, 16.0, 0, math.tau)
        _fill_and_ink(glow, (*INK_IVORY, 1.0), 2.6)
        for px, py in bounce[1:3]:
            draw_star_diamond(glow, px, py, 14.0, 4.5, fill_rgba=(*GOLD_LIGHT, 0.98))

    elif name == "relic_paso_fantasma":
        # Hooded phantom dash trail sweeping past glowing spiked shadow-mine!
        for off, a in [(-42, 0.30), (-20, 0.55)]:
            glow.save(); glow.translate(cx + off, cy - 6); glow.scale(0.85, 1.0)
            glow.new_path(); glow.move_to(-16, 46); glow.line_to(-14, -6); glow.line_to(2, -48)
            glow.line_to(20, -6); glow.line_to(24, 46); glow.close_path()
            glow.set_source_rgba(*PIG_VIOLET_PALE, a); glow.fill(); glow.restore()
        # Foreground spiked shadow-mine pulsing violet
        draw_star_diamond(glow, cx + 28, cy + 26, 36.0, 18.0, points=8,
                          fill_rgba=(*PIG_VIOLET, 0.98), stroke_rgba=(*INK_DARK, 0.9), lw=2.4)
        glow.arc(cx + 28, cy + 26, 12.0, 0, math.tau)
        _fill_and_ink(glow, (*INK_IVORY, 0.98), 2.0)

    elif name == "relic_sifon":
        # Azure ward shield pulling swirling cyan soul-tendrils into chalice crest!
        for side in (-1, 1):
            sw = cubic_pts((cx + side * 64, cy + 40), (cx + side * 72, cy - 16), (cx + side * 24, cy - 12), (cx, cy - 38), 20)
            stroke_tapered_curve(glow, sw, 2.5, 6.5, 3.0, color=PIG_TEAL_BRIGHT, alpha=0.95)
        shield_p = [(cx, cy - 68), (cx + 44, cy - 50), (cx + 38, cy + 12), (cx, cy + 64), (cx - 38, cy + 12), (cx - 44, cy - 50)]
        glow.new_path(); glow.move_to(*shield_p[0])
        for p in shield_p[1:]:
            glow.line_to(*p)
        glow.close_path()
        sg = cairo.LinearGradient(cx, cy - 68, cx, cy + 64)
        sg.add_color_stop_rgba(0.0, 0.78, 0.96, 1.0, 1.0); sg.add_color_stop_rgba(1.0, 0.14, 0.42, 0.78, 1.0)
        _fill_and_ink(glow, sg, 3.0)
        draw_star_diamond(glow, cx, cy - 4, 24.0, 9.0, points=4, fill_rgba=(*INK_IVORY, 0.98))

    elif name == "relic_sobrecarga":
        # Cracking brass arcane gauge overflowing golden lightning & nova star!
        top.arc(cx, cy, 48.0, 0, math.tau); top.set_source_rgba(*GOLD_MID, 0.85); top.set_line_width(6.5); top.stroke()
        draw_star_diamond(glow, cx, cy, 76.0, 22.0, points=8,
                          fill_rgba=gold_linear_pattern(cx - 72, cy - 72, cx + 72, cy + 72, 1.0),
                          stroke_rgba=(*INK_DARK, 0.8), lw=2.0)
        # Sharp lightning bolt down center
        bolt = [(cx + 12, cy - 66), (cx - 18, cy - 2), (cx + 6, cy - 2), (cx - 14, cy + 64), (cx + 22, cy - 12), (cx - 4, cy - 12)]
        glow.new_path(); glow.move_to(*bolt[0])
        for p in bolt[1:]:
            glow.line_to(*p)
        glow.close_path(); _fill_and_ink(glow, (*INK_IVORY, 1.0), 2.4)

    elif name == "relic_salto_sismico":
        # Plunging heavy iron boot/weight cracking stone with concentric gold shockwave rings!
        for rx, ry, lw, a in [(72, 22, 5.2, 0.92), (48, 14, 4.2, 0.98)]:
            glow.save(); glow.translate(cx, cy + 38); glow.scale(1.0, ry / rx)
            glow.arc(0, 0, rx, 0, math.tau)
            glow.set_source_rgba(*GOLD_LIGHT, a); glow.set_line_width(lw); glow.stroke(); glow.restore()
        # Downward arrow/hammer impact plunging into rings
        top.new_path(); top.move_to(cx - 22, cy - 66); top.line_to(cx + 22, cy - 66)
        top.line_to(cx + 22, cy - 8); top.line_to(cx + 46, cy - 8); top.line_to(cx, cy + 38)
        top.line_to(cx - 46, cy - 8); top.line_to(cx - 22, cy - 8); top.close_path()
        _fill_and_ink(top, gold_linear_pattern(cx - 46, cy - 66, cx + 46, cy + 38, 1.0), 3.4)
        glow.move_to(cx, cy - 52); glow.line_to(cx, cy + 20)
        glow.set_source_rgba(*INK_IVORY, 0.92); glow.set_line_width(4.2); glow.stroke()

    else:  # relic_oro (stitched leather pouch bursting stamped sovereign coins!)
        # Stitched leather pouch silhouette
        ctx.new_path(); ctx.move_to(cx - 24, cy - 28); ctx.line_to(cx - 56, cy + 20)
        ctx.curve_to(cx - 58, cy + 66, cx + 58, cy + 66, cx + 56, cy + 20)
        ctx.line_to(cx + 24, cy - 28); ctx.close_path()
        _fill_and_ink(ctx, (0.38, 0.22, 0.12, 1.0), 4.0)
        # Flared pouch neck + brass tie cord
        ctx.new_path(); ctx.move_to(cx - 24, cy - 28); ctx.line_to(cx - 38, cy - 56); ctx.line_to(cx + 38, cy - 56); ctx.line_to(cx + 24, cy - 28); ctx.close_path()
        _fill_and_ink(ctx, (0.30, 0.17, 0.09, 1.0), 3.4)
        top.rectangle(cx - 30, cy - 34, 60, 12); _fill_and_ink(top, gold_linear_pattern(cx - 30, cy - 34, cx + 30, cy - 22, 1.0), 2.4)
        # Bursting stamped gold coins peeking out & glinting!
        for ox, oy, rr in [(-20, -48, 14), (2, -56, 16), (22, -46, 13), (38, 44, 15), (-36, 48, 14)]:
            glow.arc(cx + ox, cy + oy, rr, 0, math.tau)
            _fill_and_ink(glow, gold_linear_pattern(cx + ox - rr, cy + oy - rr, cx + ox + rr, cy + oy + rr, 1.0), 2.6)
        draw_star_diamond(glow, cx + 2, cy + 24, 22.0, 7.5, points=4, fill_rgba=(*GOLD_LIGHT, 0.96))

    return composite_icon_layers(
        surface_to_rgba(s_base), surface_to_rgba(s_glow), top_rgba=surface_to_rgba(s_top),
        glow_sigma=7.2, glow_strength=0.66, glow_tint=tint,
        seed=sum(ord(c) for c in name) % 997,
    )


# ---------------------------------------------------------------------------
# Contact Sheets & Integrity Audit
# ---------------------------------------------------------------------------
def build_icon_contact_sheet(icon_paths: list[Path], out_path: Path) -> None:
    cols = 6
    rows = max(1, (len(icon_paths) + cols - 1) // cols)
    cell, pad, header = 180, 20, 54
    w = pad + cols * (cell + pad)
    h = header + pad + rows * (cell + pad + 24)
    sheet = Image.new("RGB", (w, h), (28, 25, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 13)
        title_font = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 21)
    except OSError:
        font = title_font = ImageFont.load_default()
    draw.text((pad, 16), f"DARK-PARCHMENT UI ICON CONTACT SHEET ({len(icon_paths)} x 256x256 RGBA)", fill=(238, 206, 138), font=title_font)

    checker = Image.new("RGBA", (cell, cell), (42, 38, 44, 255))
    cd = ImageDraw.Draw(checker)
    for y in range(0, cell, 15):
        for x in range(0, cell, 15):
            if ((x // 15) + (y // 15)) % 2 == 0:
                cd.rectangle([x, y, x + 14, y + 14], fill=(56, 52, 58, 255))

    for idx, path in enumerate(icon_paths):
        r, c = divmod(idx, cols)
        x, y = pad + c * (cell + pad), header + pad + r * (cell + pad + 24)
        sheet.paste(checker.convert("RGB"), (x, y))
        im = Image.open(path).convert("RGBA").resize((cell, cell), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y), im)
        draw.rectangle([x, y, x + cell, y + cell], outline=(110, 92, 64), width=1)
        draw.text((x + 4, y + cell + 4), path.stem, fill=(224, 212, 188), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, "PNG")


def verify_outputs(codex_paths: list[Path], icon_paths: list[Path]) -> None:
    errors: list[str] = []
    for p in codex_paths:
        im = Image.open(p)
        if im.size != (CODEX_W, CODEX_H) or im.mode != "RGB":
            errors.append(f"{p.name}: expected {CODEX_W}x{CODEX_H} RGB, got {im.size} {im.mode}")
        if np.asarray(im, dtype=np.float32).std() < 18.0:
            errors.append(f"{p.name}: low contrast")

    for p in icon_paths:
        im = Image.open(p)
        if im.size != (ICON_S, ICON_S) or im.mode != "RGBA":
            errors.append(f"{p.name}: expected {ICON_S}x{ICON_S} RGBA, got {im.size} {im.mode}")
        a = np.asarray(im)[:, :, 3]
        if a.min() > 0 or a.max() < 245:
            errors.append(f"{p.name}: bad alpha min={a.min()} max={a.max()}")
        if not (0.08 < (a > 20).mean() < 0.90):
            errors.append(f"{p.name}: weird coverage={(a > 20).mean():.3f}")
        cmax = max(int(a[0, 0]), int(a[0, -1]), int(a[-1, 0]), int(a[-1, -1]))
        if cmax > 2:
            errors.append(f"{p.name}: non-transparent corner alpha={cmax}")

    if errors:
        for e in errors:
            print(f"[FAIL] {e}", file=sys.stderr)
        sys.exit(1)
    total = len(codex_paths) + len(icon_paths)
    print(f"[OK] Verified {len(codex_paths)} codex pages + {len(icon_paths)} UI icons ({total}/{total} pass).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate v3 codex pages and dark-roguelike UI icons.")
    parser.add_argument("--contact-sheet", type=Path, default=None)
    parser.add_argument("--v3-new", action="store_true",
                        help="Build only the 5 v3 codex pages + 10 new UI icons (leaves existing 17 UI icons untouched).")
    parser.add_argument("--only", type=str, default=None,
                        help="Comma-separated subset of asset stems to regenerate.")
    args = parser.parse_args()

    CODEX_DIR.mkdir(parents=True, exist_ok=True)
    UI_DIR.mkdir(parents=True, exist_ok=True)

    only_set = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None

    v3_codex = [
        ("page_1_fractura.png", build_page_1_fractura),
        ("page_2_reinos.png", build_page_2_reinos),
        ("page_3_hombre_vacio.png", build_page_3_hombre_vacio),
        ("page_4_errantes.png", build_page_4_errantes),
        ("page_5_pacto.png", build_page_5_pacto),
    ]
    codex_paths: list[Path] = []
    for fname, fn in v3_codex:
        out = CODEX_DIR / fname
        if only_set is None or fname in only_set or out.stem in only_set:
            img = fn()
            img.save(out, "PNG", optimize=True)
            print(f"Generated codex: {out.relative_to(ROOT)} ({img.size[0]}x{img.size[1]} {img.mode})")
        codex_paths.append(out)

    existing_ui = [
        *[f"portrait_{r}" for r in ("nilo", "sera", "bram")],
        *[f"ult_{r}" for r in ("nilo", "sera", "bram")],
        "wpn_pistola_chispa", "wpn_escopeta_cobre", "wpn_rifle_runico",
        "wpn_baculo_brasas", "wpn_ballesta_doble", "wpn_canon_eco", "wpn_revolver_vacio",
        "icon_hp", "icon_shield", "icon_coin", "icon_shard",
    ]
    new_weapons = ["wpn_lanza_rayo", "wpn_grimorio_eco"]
    new_relics = [
        "relic_eco_dividido", "relic_brasa", "relic_rebote", "relic_paso_fantasma",
        "relic_sifon", "relic_sobrecarga", "relic_salto_sismico", "relic_oro",
    ]
    all_ui_names = [*existing_ui, *new_weapons, *new_relics]
    icon_paths: list[Path] = [UI_DIR / f"{nm}.png" for nm in all_ui_names]

    if not args.v3_new:
        for role in ("nilo", "sera", "bram"):
            nm = f"portrait_{role}"
            if only_set is None or nm in only_set:
                draw_hero_portrait(role).save(UI_DIR / f"{nm}.png", "PNG", optimize=True)
        for role in ("nilo", "sera", "bram"):
            nm = f"ult_{role}"
            if only_set is None or nm in only_set:
                draw_ult_emblem(role).save(UI_DIR / f"{nm}.png", "PNG", optimize=True)
        for wpn in (
            "wpn_pistola_chispa", "wpn_escopeta_cobre", "wpn_rifle_runico",
            "wpn_baculo_brasas", "wpn_ballesta_doble", "wpn_canon_eco", "wpn_revolver_vacio",
        ):
            if only_set is None or wpn in only_set:
                draw_weapon_icon(wpn).save(UI_DIR / f"{wpn}.png", "PNG", optimize=True)
        for emb in ("icon_hp", "icon_shield", "icon_coin", "icon_shard"):
            if only_set is None or emb in only_set:
                draw_hud_emblem(emb).save(UI_DIR / f"{emb}.png", "PNG", optimize=True)

    for wpn in new_weapons:
        if only_set is None or wpn in only_set:
            draw_new_weapon_icon(wpn).save(UI_DIR / f"{wpn}.png", "PNG", optimize=True)
            print(f"Generated weapon icon: assets/ui/{wpn}.png")
    for rel in new_relics:
        if only_set is None or rel in only_set:
            draw_relic_icon(rel).save(UI_DIR / f"{rel}.png", "PNG", optimize=True)
            print(f"Generated relic icon: assets/ui/{rel}.png")

    verify_outputs(codex_paths, icon_paths)

    if args.contact_sheet is not None:
        build_icon_contact_sheet(icon_paths, args.contact_sheet)
        print(f"Saved contact sheet: {args.contact_sheet}")


if __name__ == "__main__":
    main()
