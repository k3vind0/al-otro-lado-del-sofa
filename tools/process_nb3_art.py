"""Post-processor & storybook compositor for Nano Banana art assets.

Pipeline:
1. Splits all 10 Nano Banana 2x2 chroma-green (#00FF00) sprite sheets cleanly
   along the lowest-density green center seams.
2. Removes chroma green via HSV + green-excess matting, border flood-fill,
   enclosed-hole clearing, warm-glow preservation (`soft_glow_mode` for fireflies
   & awakening halos), and edge color despill so zero green halo leaks remain.
3. Adds smooth Euclidean die-cut cream-white (#FFF7E8) cardstock sticker borders,
   subtle warm sepia (#3B281E) drop shadows, and gentle cotton-paper tooth grain.
4. Composites all 8 1280x720 opaque storybook illustrations & postcards using
   cropped @diorama-3d EEVEE room renders + painterly gouache lighting/grading +
   actual Nano Banana cutout characters with soft contact shadows.
5. Builds 3 QA contact sheets for visual inspection via `read_file`.

Usage:
    python tools/process_nb3_art.py
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
from scipy import ndimage

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ART_ROOT = PROJECT_ROOT / "assets" / "art"
DEFAULT_CONTACT_DIR = Path(
    r"C:\Users\LENOVO\.gemini\antigravity\brain\b21dd7bb-49c3-4c0e-9ea5-6e66fceb9de5\scratch"
)

BRAIN_SRC = r"C:\Users\LENOVO\.gemini\antigravity\brain\db93e273-c9a3-4d85-b871-2be1a73fb27a"
DIORAMA_SRC = r"C:\Users\LENOVO\.gemini\antigravity\brain\8510d6c9-8b68-4b79-80cf-e8ad94390f8b"

# Warm cream die-cut cardstock & warm sepia-umber shadow (never pure #000000)
STICKER_CREAM = (255, 247, 232)  # #FFF7E8
SHADOW_COLOR = (59, 40, 30)      # #3B281E


@dataclass(frozen=True)
class QuadrantSpec:
    out_rel: str
    canvas_size: int
    anchor: str                 # "bottom" or "center"
    border_px: int              # 0 disables die-cut border (e.g. glowing fireflies)
    shadow_alpha: float
    shadow_blur: float
    shadow_dy: int
    fill_ratio: float
    pad_margin: int
    allow_interior_green_clear: bool = True
    soft_glow_mode: bool = False
    protect_olive_low_sat: bool = False
    drop_tiny_below: int = 14
    despill_strength: float = 1.0


@dataclass(frozen=True)
class SheetSpec:
    name: str
    path: str
    quads: Dict[str, QuadrantSpec]


def hero(out_name: str, plane: bool = False) -> QuadrantSpec:
    return QuadrantSpec(
        out_rel=f"heroes/{out_name}",
        canvas_size=512,
        anchor="center" if plane else "bottom",
        border_px=10,
        shadow_alpha=0.28,
        shadow_blur=4.0,
        shadow_dy=4,
        fill_ratio=0.86 if plane else 0.88,
        pad_margin=14,
    )


def enemy(
    out_name: str,
    centered: bool = False,
    protect_olive: bool = False,
) -> QuadrantSpec:
    return QuadrantSpec(
        out_rel=f"enemies/{out_name}",
        canvas_size=512,
        anchor="center" if centered else "bottom",
        border_px=10,
        shadow_alpha=0.28,
        shadow_blur=4.0,
        shadow_dy=4,
        fill_ratio=0.85,
        pad_margin=14,
        protect_olive_low_sat=protect_olive,
    )


def boss(
    out_name: str,
    fill_ratio: float = 0.89,
    border_px: int = 12,
    centered: bool = False,
    soft_glow_mode: bool = False,
    protect_olive: bool = False,
    drop_tiny_below: int = 18,
) -> QuadrantSpec:
    return QuadrantSpec(
        out_rel=f"bosses/{out_name}",
        canvas_size=768,
        anchor="center" if centered else "bottom",
        border_px=border_px,
        shadow_alpha=0.24 if border_px > 0 else 0.0,
        shadow_blur=6.0 if border_px > 0 else 0.0,
        shadow_dy=5 if border_px > 0 else 0,
        fill_ratio=fill_ratio,
        pad_margin=18 if border_px > 0 else 28,
        soft_glow_mode=soft_glow_mode,
        protect_olive_low_sat=protect_olive,
        drop_tiny_below=drop_tiny_below,
    )


def ui_icon(out_name: str, border_px: int = 6, fill_ratio: float = 0.84) -> QuadrantSpec:
    return QuadrantSpec(
        out_rel=f"ui/{out_name}",
        canvas_size=256,
        anchor="center",
        border_px=border_px,
        shadow_alpha=0.26,
        shadow_blur=3.0,
        shadow_dy=3,
        fill_ratio=fill_ratio,
        pad_margin=10,
        drop_tiny_below=10,
    )


SHEETS: List[SheetSpec] = [
    SheetSpec(
        name="pinta",
        path=rf"{BRAIN_SRC}\pinta_sprite_sheet_1798836474499.jpg",
        quads={
            "TL": hero("pinta_idle.png"),
            "TR": hero("pinta_walk.png"),
            "BL": hero("pinta_action.png"),
            "BR": hero("pinta_plane.png", plane=True),
        },
    ),
    SheetSpec(
        name="clip",
        path=rf"{BRAIN_SRC}\clip_sprite_sheet_1798836476062.jpg",
        quads={
            "TL": hero("clip_idle.png"),
            "TR": hero("clip_walk.png"),
            "BL": hero("clip_action.png"),
            "BR": hero("clip_plane.png", plane=True),
        },
    ),
    SheetSpec(
        name="borrador",
        path=rf"{BRAIN_SRC}\borrador_sprite_sheet_1798836466192.jpg",
        quads={
            "TL": hero("borrador_idle.png"),
            "TR": hero("borrador_walk.png"),
            "BL": hero("borrador_action.png"),
            "BR": hero("borrador_plane.png", plane=True),
        },
    ),
    SheetSpec(
        name="lupa",
        path=rf"{BRAIN_SRC}\lupa_sprite_sheet_v2_1798836488174.jpg",
        quads={
            "TL": hero("lupa_idle.png"),
            "TR": hero("lupa_walk.png"),
            "BL": hero("lupa_action.png"),
            "BR": hero("lupa_plane.png", plane=True),
        },
    ),
    SheetSpec(
        name="enemies_a",
        path=rf"{BRAIN_SRC}\pinza_pelusin_spritesheet_v2_1798836515929.jpg",
        quads={
            "TL": enemy("pinza_shadow.png"),
            "TR": enemy("pinza_lit.png"),
            "BL": enemy("pinza_calmed.png"),
            "BR": enemy("pelusin_shadow.png"),
        },
    ),
    SheetSpec(
        name="enemies_b",
        path=rf"{BRAIN_SRC}\sprite_sheet_2x2_creatures_1798836499019.jpg",
        quads={
            "TL": enemy("pelusin_calmed.png"),
            "TR": enemy("nota_shadow.png"),
            "BL": enemy("nota_calmed.png"),
            "BR": enemy("tinta_shadow.png"),
        },
    ),
    SheetSpec(
        name="enemies_c",
        path=rf"{BRAIN_SRC}\sprite_sheet_calmed_crafts_v2_1798836515842.jpg",
        quads={
            "TL": enemy("tinta_calmed.png", centered=True),
            "TR": enemy("boton_shadow.png", protect_olive=True),
            "BL": enemy("boton_calmed.png", protect_olive=True),
            "BR": ui_icon("sticker_sol.png", border_px=4, fill_ratio=0.88),
        },
    ),
    SheetSpec(
        name="ui_icons",
        path=rf"{BRAIN_SRC}\ui_icon_sheet_2x2_1798836528399.jpg",
        quads={
            "TL": ui_icon("sticker_estrella.png", border_px=4, fill_ratio=0.88),
            "TR": ui_icon("icon_fold_heart.png", border_px=6, fill_ratio=0.84),
            "BL": ui_icon("icon_wax_seal.png", border_px=6, fill_ratio=0.86),
            "BR": ui_icon("icon_lamp.png", border_px=6, fill_ratio=0.86),
        },
    ),
    SheetSpec(
        name="boss_rey_pinza",
        path=rf"{BRAIN_SRC}\el_rey_pinza_boss_sheet_1798836515508.jpg",
        quads={
            "TL": boss("rey_pinza_idle.png", fill_ratio=0.90),
            "TR": boss("rey_pinza_dizzy.png", fill_ratio=0.90, drop_tiny_below=40),
            "BL": boss("rey_pinza_calmed.png", fill_ratio=0.89, protect_olive=True, drop_tiny_below=35),
            "BR": boss("rey_pinza_sock.png", fill_ratio=0.78, border_px=10, centered=True, drop_tiny_below=30),
        },
    ),
    SheetSpec(
        name="boss_abrigo",
        path=rf"{BRAIN_SRC}\el_abrigo_vacio_spritesheet_1798836501081.jpg",
        quads={
            "TL": boss("abrigo_shadow.png", fill_ratio=0.90, border_px=11, drop_tiny_below=30),
            "TR": boss("abrigo_awakening.png", fill_ratio=0.90, border_px=10, soft_glow_mode=True, drop_tiny_below=25),
            "BL": boss("abrigo_sweater_revealed.png", fill_ratio=0.89, border_px=11, soft_glow_mode=True, drop_tiny_below=25),
            "BR": boss("abrigo_fireflies.png", fill_ratio=0.88, border_px=0, centered=True, soft_glow_mode=True, drop_tiny_below=16),
        },
    ),
]


# ---------------------------------------------------------------------------
# Color space & chroma-key matting helpers
# ---------------------------------------------------------------------------

def _rgb_to_hsv_np(rgb: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized RGB [0..1] -> H [0..360), S [0..1], V [0..1]."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin

    h = np.zeros_like(cmax)
    nonzero = delta > 1e-6
    mask_r = nonzero & (cmax == r)
    mask_g = nonzero & (cmax == g)
    mask_b = nonzero & (cmax == b)

    h[mask_r] = (60.0 * ((g[mask_r] - b[mask_r]) / delta[mask_r])) % 360.0
    h[mask_g] = 60.0 * (((b[mask_g] - r[mask_g]) / delta[mask_g]) + 2.0)
    h[mask_b] = 60.0 * (((r[mask_b] - g[mask_b]) / delta[mask_b]) + 4.0)

    s = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    v = cmax
    return h, s, v


def _find_split_coord(rgb_u8: np.ndarray, axis: int) -> int:
    rgb = rgb_u8.astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    green_score = (g - np.maximum(r, b)) > 75.0
    fg = ~green_score

    size = rgb_u8.shape[axis]
    lo = int(size * 0.42)
    hi = int(size * 0.58)
    counts = fg.sum(axis=1 - axis)[lo:hi]
    min_val = counts.min()
    best_indices = np.where(counts == min_val)[0] + lo
    center = size // 2
    return int(best_indices[np.argmin(np.abs(best_indices - center))])


def split_2x2_sheet(img: Image.Image) -> Dict[str, Image.Image]:
    arr = np.asarray(img.convert("RGB"))
    split_x = _find_split_coord(arr, axis=1)
    split_y = _find_split_coord(arr, axis=0)
    h, w, _ = arr.shape
    return {
        "TL": Image.fromarray(arr[:split_y, :split_x]),
        "TR": Image.fromarray(arr[:split_y, split_x:w]),
        "BL": Image.fromarray(arr[split_y:h, :split_x]),
        "BR": Image.fromarray(arr[split_y:h, split_x:w]),
    }


def _border_connected(mask: np.ndarray) -> np.ndarray:
    labeled, num = ndimage.label(mask)
    if num == 0:
        return np.zeros_like(mask, dtype=bool)
    border_labels = np.unique(
        np.concatenate([labeled[0, :], labeled[-1, :], labeled[:, 0], labeled[:, -1]])
    )
    border_labels = border_labels[border_labels != 0]
    if len(border_labels) == 0:
        return np.zeros_like(mask, dtype=bool)
    return np.isin(labeled, border_labels)


def remove_chroma_green(
    quad_img: Image.Image,
    allow_interior_green_clear: bool = True,
    soft_glow_mode: bool = False,
    protect_olive_low_sat: bool = False,
    drop_tiny_below: int = 14,
    despill_strength: float = 1.0,
) -> Image.Image:
    """Remove #00FF00 chroma green with JPEG-safe matting, hole clearing & glow preservation."""
    rgb_u8 = np.asarray(quad_img.convert("RGB"))
    rgb = rgb_u8.astype(np.float32) / 255.0
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h, s, v = _rgb_to_hsv_np(rgb)

    border_pix = np.concatenate(
        [rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1]], axis=0
    )
    br_med, bg_med, bb_med = np.median(border_pix, axis=0)
    dist_bg = np.sqrt((r - br_med) ** 2 + (g - bg_med) ** 2 + (b - bb_med) ** 2)

    max_rb = np.maximum(r, b)
    g_excess = g - max_rb

    # Warm golden glow protection (high R, warm amber/yellow tint fading over green)
    if soft_glow_mode:
        # In soft_glow_mode, estimate green-screen alpha linearly by how much background green
        # remains mixed with warm golden/white light!
        # Pure background ~ (br_med, bg_med, bb_med). Warm glow has high R (~0.6-1.0).
        warm_glow = (r >= 0.45) & (g >= 0.50) & (b <= 0.85) & (g - r < 0.55)
    else:
        warm_glow = (r >= 0.65) & (g >= 0.55) & (h < 82.0) & (g_excess < 0.28)

    # Protect desaturated olive/sage grass tufts & brass patina from being mistaken for #00FF00
    olive_protect = np.zeros_like(warm_glow)
    if protect_olive_low_sat:
        olive_protect = (s < 0.55) & (v < 0.78) & (g_excess < 0.26)

    strong_green = (
        ((h >= 88.0) & (h <= 152.0) & (s >= 0.33) & (v >= 0.36) & (g_excess >= 0.24))
        | (dist_bg < 0.24)
    ) & (~olive_protect)

    soft_green_bg = (
        (h >= 76.0) & (h <= 162.0) & (s >= 0.25) & (v >= 0.20) & (g_excess >= 0.08)
    ) | (dist_bg < 0.38)
    soft_green_bg = soft_green_bg & (~warm_glow) & (~olive_protect)

    if soft_glow_mode:
        # Keep pure green removed cleanly, then compute smooth glow alpha over the blended yellow-green zone
        hard_bg = _border_connected(dist_bg < 0.28)
        if allow_interior_green_clear:
            hard_bg |= strong_green & (r < 0.35)
        alpha = (~hard_bg).astype(np.float32)

        # Solve additive warm-glow matte wherever green exceeds red+small tolerance:
        # fg = alpha * (R_fg, G_fg, B_fg) + (1 - alpha) * (0, 1, 0)
        # Since green bg has R~0, B~0, a pixel's true warm-glow opacity tracks R well!
        # Only apply inside pixels that still carry noticeable green spill (g > r + 0.06 and h in [68..150]).
        glow_blend_zone = (
            (~hard_bg)
            & (h >= 64.0)
            & (h <= 155.0)
            & (g_excess > 0.05)
            & (r > 0.05)
            & (s > 0.30)
        )
        # Smooth ramp: higher R relative to G means mostly solid golden firefly glow;
        # lower R / higher G means mostly transparent green background.
        ratio_rg = np.clip((r - 0.14) / 0.72, 0.0, 1.0)
        excess_fade = np.clip(1.0 - (g_excess - 0.06) / 0.55, 0.0, 1.0)
        soft_a = np.clip(np.minimum(ratio_rg * 1.15, excess_fade * 1.25), 0.0, 1.0)
        # Keep pure white-gold cores solidly opaque
        bright_core = (r > 0.86) & (g > 0.80) & (b > 0.35)
        soft_a = np.where(bright_core, 1.0, soft_a)
        alpha = np.where(glow_blend_zone & (~bright_core), np.minimum(alpha, soft_a), alpha)

        # Also clean hard background edges with soft excess fade
        bg_region = hard_bg
        near_bg_2 = ndimage.binary_dilation(bg_region, iterations=2)
        near_bg_5 = ndimage.binary_dilation(bg_region, iterations=5)

        out_r = r.copy()
        out_g = g.copy()
        out_b = b.copy()
        # Shift yellow-green glow tint cleanly to pure warm honey-amber gold (zero lime hue!)
        glow_despill = (alpha > 0.0) & (g > max_rb * 0.90) & (glow_blend_zone | near_bg_5)
        target_gold_g = np.minimum(out_g, np.maximum(out_r * 0.84, max_rb * 0.92))
        out_g = np.where(glow_despill, target_gold_g, out_g)
        # Give remaining outer glow a warm amber-gold push so fireflies glow golden, never chartreuse
        warm_push = glow_blend_zone & (alpha > 0.02) & (alpha < 0.94)
        out_r = np.where(warm_push, np.clip(out_r * 1.18 + 0.12, 0.0, 1.0), out_r)
        out_g = np.where(warm_push, np.clip(np.minimum(out_g, out_r * 0.84), 0.0, 1.0), out_g)
        out_b = np.where(warm_push, np.clip(out_b * 0.72 + 0.03, 0.0, 1.0), out_b)
        # Standard ink-edge cleanup for non-glow parts (coat hem, chair legs, hanger)
        dark_edge = (~glow_blend_zone) & near_bg_2 & (alpha > 0.0) & (g_excess > 0.03)
        fringe_alpha = np.clip(1.0 - np.maximum(g_excess - 0.03, 0.0) / 0.20, 0.0, 1.0)
        alpha = np.where(dark_edge, np.minimum(alpha, fringe_alpha), alpha)
        out_g = np.where(dark_edge, np.minimum(out_g, max_rb + 0.015), out_g)
    else:
        bg_region = _border_connected(soft_green_bg | strong_green)
        if allow_interior_green_clear:
            interior_seed = strong_green & (~warm_glow) & (~olive_protect)
            labeled_soft, _ = ndimage.label(soft_green_bg | strong_green)
            hole_labels = np.unique(labeled_soft[interior_seed])
            hole_labels = hole_labels[hole_labels != 0]
            if len(hole_labels) > 0:
                bg_region |= np.isin(labeled_soft, hole_labels)

        alpha = (~bg_region).astype(np.float32)

        near_bg_2 = ndimage.binary_dilation(bg_region, iterations=2)
        near_bg_4 = ndimage.binary_dilation(bg_region, iterations=4)
        fringe_mask = (alpha > 0.5) & near_bg_2 & (~warm_glow) & (~olive_protect)
        fringe_alpha = np.clip(1.0 - np.maximum(g_excess - 0.03, 0.0) / 0.20, 0.0, 1.0)
        alpha = np.where(fringe_mask & (g_excess > 0.03), np.minimum(alpha, fringe_alpha), alpha)

        out_r = r.copy()
        out_g = g.copy()
        out_b = b.copy()

        despill_band = (alpha > 0.0) & near_bg_4 & (~olive_protect)
        spill_amt = np.maximum(out_g - max_rb, 0.0)
        band_weight = np.where(near_bg_2, 1.0, 0.55) * float(despill_strength)
        band_weight = np.where(warm_glow, band_weight * 0.35, band_weight)
        clamp_target = max_rb + 0.025
        new_g = np.where(
            despill_band & (spill_amt > 0.0),
            out_g - spill_amt * band_weight * 0.92,
            out_g,
        )
        dark_edge = despill_band & (v < 0.45) & (new_g > clamp_target)
        new_g = np.where(dark_edge, np.minimum(new_g, clamp_target), new_g)
        out_g = np.clip(new_g, 0.0, 1.0)

        halo = despill_band & (h >= 78.0) & (h <= 165.0) & (s >= 0.20) & (v >= 0.55) & (~warm_glow)
        out_g = np.where(halo, np.minimum(out_g, max_rb + 0.01), out_g)
        alpha = np.where(halo & (g_excess > 0.14), np.minimum(alpha, 0.0), alpha)

    # Remove microscopic stray JPEG specks
    if drop_tiny_below > 0:
        fg_bin = alpha > 0.18
        lbl, n_lbl = ndimage.label(fg_bin)
        if n_lbl > 0:
            sizes = ndimage.sum(fg_bin, lbl, range(1, n_lbl + 1))
            tiny_ids = np.where(sizes < drop_tiny_below)[0] + 1
            if len(tiny_ids) > 0:
                alpha[np.isin(lbl, tiny_ids)] = 0.0

    # Safe cream RGB under zero-alpha pixels so bilinear/mipmap filtering never turns dark/green
    zero_a = alpha < 0.015
    out_r[zero_a] = 1.0
    out_g[zero_a] = 0.97
    out_b[zero_a] = 0.91

    rgba = np.dstack([
        np.clip(out_r * 255.0, 0, 255),
        np.clip(out_g * 255.0, 0, 255),
        np.clip(out_b * 255.0, 0, 255),
        np.clip(alpha * 255.0, 0, 255),
    ]).astype(np.uint8)
    return Image.fromarray(rgba, mode="RGBA")


def _add_paper_grain(rgb: np.ndarray, alpha_mask: np.ndarray, seed: int, strength: float = 0.016) -> np.ndarray:
    rng = np.random.default_rng(seed)
    h, w = alpha_mask.shape
    noise = rng.normal(0.0, 1.0, (h, w)).astype(np.float32)
    noise_img = Image.fromarray(np.clip(noise * 40 + 128, 0, 255).astype(np.uint8))
    noise_soft = (np.asarray(noise_img.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) - 128.0) / 40.0
    factor = 1.0 + noise_soft * strength
    out = rgb.astype(np.float32)
    out = np.where(alpha_mask[..., None] > 0.05, out * factor[..., None], out)
    return np.clip(out, 0, 255).astype(np.uint8)


def compose_diecut_sticker(cutout: Image.Image, spec: QuadrantSpec, seed: int) -> Image.Image:
    rgba = np.asarray(cutout, dtype=np.uint8)
    alpha_u8 = rgba[..., 3]
    thresh = 18 if spec.soft_glow_mode else 24
    ys, xs = np.where(alpha_u8 > thresh)
    if len(xs) == 0:
        raise ValueError(f"Empty cutout after chroma removal for {spec.out_rel}")

    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = cutout.crop((x0, y0, x1, y1))

    c_size = spec.canvas_size
    extra_shadow = int(spec.shadow_blur * 2) + abs(spec.shadow_dy) if spec.border_px > 0 else 0
    avail = c_size - 2 * (spec.pad_margin + spec.border_px) - extra_shadow
    target_box = min(int(c_size * spec.fill_ratio) - 2 * spec.border_px, avail + int(spec.shadow_blur))

    cw, ch = cropped.size
    scale = min(target_box / float(cw), target_box / float(ch))
    new_w = max(1, int(round(cw * scale)))
    new_h = max(1, int(round(ch * scale)))

    # Premultiplied Lanczos downsample
    arr_c = np.asarray(cropped, dtype=np.float32)
    a_c = arr_c[..., 3:4] / 255.0
    pm_rgb = np.clip(arr_c[..., :3] * a_c, 0, 255).astype(np.uint8)
    pm_rgba = np.dstack([pm_rgb, arr_c[..., 3].astype(np.uint8)])
    resized_pm = Image.fromarray(pm_rgba, mode="RGBA").resize((new_w, new_h), Image.Resampling.LANCZOS)
    r_arr = np.asarray(resized_pm, dtype=np.float32)
    r_a = r_arr[..., 3:4] / 255.0
    unpm_rgb = np.where(r_a > 1e-3, r_arr[..., :3] / np.maximum(r_a, 1e-3), 0.0)
    resized = Image.fromarray(
        np.dstack([np.clip(unpm_rgb, 0, 255), np.clip(r_arr[..., 3], 0, 255)]).astype(np.uint8),
        mode="RGBA",
    )

    px = (c_size - new_w) // 2
    if spec.anchor == "bottom":
        bottom_target = c_size - spec.pad_margin - spec.border_px - int(spec.shadow_dy) - 2
        py = max(spec.pad_margin + spec.border_px, bottom_target - new_h)
    else:
        py = (c_size - new_h) // 2

    art_canvas = Image.new("RGBA", (c_size, c_size), (0, 0, 0, 0))
    art_canvas.paste(resized, (px, py))

    art_arr = np.asarray(art_canvas, dtype=np.float32)
    art_a = art_arr[..., 3] / 255.0

    # Borderless glowing overlay (e.g. abrgo_fireflies.png)
    if spec.border_px <= 0:
        out_rgb = art_arr[..., :3].copy()
        zero_out = art_a < 0.008
        out_rgb[zero_out] = (255, 232, 160)
        return Image.fromarray(
            np.dstack([np.clip(out_rgb, 0, 255), np.clip(art_a * 255.0, 0, 255)]).astype(np.uint8),
            mode="RGBA",
        )

    # Smooth Euclidean die-cut cream cardstock border (ignore wispy soft-glow alpha < 0.45 for sticker silhouette)
    solid_thresh = 0.48 if spec.soft_glow_mode else 0.32
    solid_mask = art_a > solid_thresh
    closed_mask = ndimage.binary_closing(solid_mask, iterations=2)
    dist_outside = ndimage.distance_transform_edt(~closed_mask)

    b_rad = float(spec.border_px)
    border_alpha = np.clip((b_rad + 0.75 - dist_outside) / 1.5, 0.0, 1.0)
    filled = ndimage.binary_fill_holes(border_alpha > 0.5)
    hole_only = filled & (border_alpha <= 0.5)
    if np.any(hole_only):
        lbl_h, n_h = ndimage.label(hole_only)
        for hid in range(1, n_h + 1):
            hm = lbl_h == hid
            if hm.sum() < (c_size * c_size) * 0.025:
                border_alpha[hm] = 1.0

    border_rgb = np.empty((c_size, c_size, 3), dtype=np.uint8)
    border_rgb[..., 0] = STICKER_CREAM[0]
    border_rgb[..., 1] = STICKER_CREAM[1]
    border_rgb[..., 2] = STICKER_CREAM[2]
    outer_rim = (dist_outside > b_rad - 1.2) & (border_alpha > 0.1)
    border_rgb[outer_rim] = (241, 229, 209)
    border_rgb = _add_paper_grain(border_rgb, border_alpha, seed=seed, strength=0.015)

    shadow_mask = Image.fromarray(np.clip(border_alpha * 255.0, 0, 255).astype(np.uint8), mode="L")
    shadow_shifted = Image.new("L", (c_size, c_size), 0)
    shadow_shifted.paste(shadow_mask, (0, spec.shadow_dy))
    shadow_blurred = shadow_shifted.filter(ImageFilter.GaussianBlur(spec.shadow_blur))
    sh_a = (np.asarray(shadow_blurred, dtype=np.float32) / 255.0) * spec.shadow_alpha

    comp_a = np.zeros((c_size, c_size), dtype=np.float32)
    comp_rgb = np.zeros((c_size, c_size, 3), dtype=np.float32)

    def _over(src_rgb: np.ndarray, src_a: np.ndarray) -> None:
        nonlocal comp_rgb, comp_a
        sa = src_a[..., None]
        da = comp_a[..., None]
        out_a = src_a + comp_a * (1.0 - src_a)
        safe_out = np.maximum(out_a[..., None], 1e-6)
        comp_rgb = (src_rgb * sa + comp_rgb * da * (1.0 - sa)) / safe_out
        comp_a = out_a

    sh_rgb = np.empty((c_size, c_size, 3), dtype=np.float32)
    sh_rgb[..., 0] = SHADOW_COLOR[0]
    sh_rgb[..., 1] = SHADOW_COLOR[1]
    sh_rgb[..., 2] = SHADOW_COLOR[2]
    _over(sh_rgb, sh_a)
    _over(border_rgb.astype(np.float32), border_alpha)

    art_grained = _add_paper_grain(art_arr[..., :3], art_a, seed=seed + 101, strength=0.014)
    _over(art_grained.astype(np.float32), art_a)

    zero_out = comp_a < 0.004
    comp_rgb[zero_out] = STICKER_CREAM

    final = np.dstack([
        np.clip(comp_rgb, 0, 255),
        np.clip(comp_a * 255.0, 0, 255),
    ]).astype(np.uint8)
    return Image.fromarray(final, mode="RGBA")


# ---------------------------------------------------------------------------
# Painterly 1280x720 storybook illustration & postcard compositor
# ---------------------------------------------------------------------------

def _crop_inside_diorama(path: str, box_norm: Tuple[float, float, float, float], size: Tuple[int, int] = (1280, 720)) -> Image.Image:
    """Crop inside a 1280x720 EEVEE diorama render to exclude outer void, then fit cleanly."""
    im = Image.open(path).convert("RGB")
    w, h = im.size
    x0, y0, x1, y1 = int(box_norm[0] * w), int(box_norm[1] * h), int(box_norm[2] * w), int(box_norm[3] * h)
    crop = im.crop((x0, y0, x1, y1))
    return ImageOps.fit(crop, size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def _grade_gouache(
    img: Image.Image,
    warm_mul: Tuple[float, float, float] = (1.06, 1.01, 0.92),
    shadow_tint: Tuple[float, float, float] = (0.20, 0.17, 0.30),
    shadow_strength: float = 0.18,
    saturation: float = 1.18,
    contrast: float = 1.06,
    vignette: float = 0.42,
    soft_bloom: float = 0.14,
    seed: int = 7,
) -> Image.Image:
    """Apply warm/indigo hand-painted gouache color grading, paper tooth, soft bloom & vignette."""
    # Gentle painterly softening before crisping ink edges slightly
    base = img.filter(ImageFilter.GaussianBlur(0.8))
    base = ImageEnhance.Color(base).enhance(saturation)
    base = ImageEnhance.Contrast(base).enhance(contrast)

    arr = np.asarray(base, dtype=np.float32) / 255.0
    h, w, _ = arr.shape

    # Lift deep shadows into soft storybook indigo/plum instead of muddy black
    lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])[..., None]
    sh_mask = np.clip(1.0 - lum * 1.8, 0.0, 1.0)
    sh_col = np.array(shadow_tint, dtype=np.float32)[None, None, :]
    arr = arr * (1.0 - sh_mask * shadow_strength) + sh_col * (sh_mask * shadow_strength)

    # Warm highlight multiplier
    arr *= np.array(warm_mul, dtype=np.float32)[None, None, :]
    arr = np.clip(arr, 0.0, 1.0)

    # Soft golden bloom from bright lamps / fairy lights / moon
    if soft_bloom > 0.0:
        bright = np.clip((lum - 0.58) / 0.42, 0.0, 1.0)
        bloom_img = Image.fromarray(np.clip(arr * bright * 255.0, 0, 255).astype(np.uint8))
        bloom_blur = np.asarray(bloom_img.filter(ImageFilter.GaussianBlur(18.0)), dtype=np.float32) / 255.0
        arr = 1.0 - (1.0 - arr) * (1.0 - np.clip(bloom_blur * soft_bloom * 1.6, 0.0, 0.75))

    # Cozy vignette (warm dark indigo-umber corners, never harsh black)
    if vignette > 0.0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        nx = (xx / w - 0.5) * 2.0
        ny = (yy / h - 0.52) * 2.0
        rad = np.sqrt(nx * nx * 0.92 + ny * ny * 1.15)
        vig = np.clip((rad - 0.55) / 0.95, 0.0, 1.0) ** 1.6 * vignette
        vig_col = np.array([0.14, 0.13, 0.24], dtype=np.float32)[None, None, :]
        arr = arr * (1.0 - vig[..., None]) + vig_col * vig[..., None]

    # Subtle watercolor/cotton-paper tooth texture across the whole spread
    rng = np.random.default_rng(seed)
    tooth = rng.normal(0.0, 1.0, (h // 2, w // 2)).astype(np.float32)
    tooth_im = Image.fromarray(np.clip(tooth * 36 + 128, 0, 255).astype(np.uint8)).resize((w, h), Image.Resampling.BILINEAR)
    tooth_f = (np.asarray(tooth_im.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) - 128.0) / 36.0
    arr = np.clip(arr * (1.0 + tooth_f[..., None] * 0.022), 0.0, 1.0)

    return Image.fromarray((arr * 255.0).astype(np.uint8), mode="RGB")


def _add_radial_glow(
    canvas: Image.Image,
    cx: float,
    cy: float,
    radius: float,
    color: Tuple[int, int, int] = (255, 224, 148),
    strength: float = 0.42,
) -> Image.Image:
    """Additive cozy radial light pool / lamp halo."""
    arr = np.asarray(canvas, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    fall = np.clip(1.0 - dist / radius, 0.0, 1.0) ** 2.1 * strength
    col = np.array(color, dtype=np.float32) / 255.0
    out = 1.0 - (1.0 - arr) * (1.0 - fall[..., None] * col[None, None, :])
    return Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def _draw_fireflies(
    canvas: Image.Image,
    count: int,
    seed: int,
    region: Tuple[float, float, float, float] = (0.05, 0.08, 0.95, 0.88),
    color: Tuple[int, int, int] = (255, 234, 152),
    scale: float = 1.0,
) -> Image.Image:
    rng = np.random.default_rng(seed)
    w, h = canvas.size
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    core = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(core)
    for _ in range(count):
        fx = rng.uniform(region[0], region[2]) * w
        fy = rng.uniform(region[1], region[3]) * h
        r = rng.uniform(2.5, 6.0) * scale
        a = int(rng.uniform(110, 225))
        gr = r * rng.uniform(3.2, 5.2)
        gd.ellipse([fx - gr, fy - gr, fx + gr, fy + gr], fill=(color[0], color[1], color[2], int(a * 0.42)))
        cd.ellipse([fx - r, fy - r, fx + r, fy + r], fill=(255, 250, 220, a))
    glow = glow.filter(ImageFilter.GaussianBlur(9.0 * scale))
    core = core.filter(ImageFilter.GaussianBlur(1.2))
    out = canvas.convert("RGBA")
    out = Image.alpha_composite(out, glow)
    out = Image.alpha_composite(out, core)
    return out.convert("RGB")


def _draw_rain_streaks(canvas: Image.Image, seed: int, count: int = 85, alpha_scale: float = 1.0) -> Image.Image:
    rng = np.random.default_rng(seed)
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x = rng.uniform(-60, w + 40)
        y = rng.uniform(-40, h)
        length = rng.uniform(26, 72)
        dx = -length * 0.24
        dy = length
        a = int(rng.uniform(28, 72) * alpha_scale)
        d.line([(x, y), (x + dx, y + dy)], fill=(214, 228, 252, a), width=1 if length < 52 else 2)
    layer = layer.filter(ImageFilter.GaussianBlur(0.6))
    return Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")


def _draw_light_beam(
    canvas: Image.Image,
    pts: List[Tuple[float, float]],
    color: Tuple[int, int, int] = (255, 226, 158),
    alpha: int = 44,
    blur: float = 28.0,
) -> Image.Image:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon(pts, fill=(color[0], color[1], color[2], alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")


def _draw_paper_stars(canvas: Image.Image, seed: int, count: int = 10) -> Image.Image:
    rng = np.random.default_rng(seed)
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        cx = rng.uniform(0.08, 0.92) * w
        cy = rng.uniform(0.08, 0.42) * h
        rad = rng.uniform(6, 14)
        rot = rng.uniform(0, 6.28)
        pts = []
        for k in range(10):
            ang = rot + k * np.pi / 5.0
            rr = rad if k % 2 == 0 else rad * 0.44
            pts.append((cx + np.cos(ang) * rr, cy + np.sin(ang) * rr))
        d.polygon(pts, fill=(255, 240, 178, int(rng.uniform(155, 225))), outline=(255, 250, 232, 220))
    layer = layer.filter(ImageFilter.GaussianBlur(0.5))
    return Image.alpha_composite(canvas.convert("RGBA"), layer).convert("RGB")


def _place_sprite(
    canvas: Image.Image,
    sprite_rel: str,
    center_x: float,
    bottom_y: float,
    target_h: int,
    flip_x: bool = False,
    tint_rgb: Optional[Tuple[float, float, float]] = None,
    opacity: float = 1.0,
    shadow: bool = True,
    shadow_width_ratio: float = 0.62,
    shadow_alpha: float = 0.34,
    angle: float = 0.0,
    anchor: str = "bottom",
) -> Image.Image:
    """Composite a processed Nano Banana sprite with natural grounding shadow & warm integration."""
    sp = Image.open(ART_ROOT / sprite_rel).convert("RGBA")
    if flip_x:
        sp = ImageOps.mirror(sp)
    # Trim empty canvas margins so positioning at bottom_y lands accurately on the floor!
    a_np = np.asarray(sp)[..., 3]
    ys, xs = np.where(a_np > 20)
    if len(xs) > 0:
        sp = sp.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    scale = target_h / float(max(sp.height, 1))
    nw = max(1, int(round(sp.width * scale)))
    nh = max(1, int(round(sp.height * scale)))
    sp = sp.resize((nw, nh), Image.Resampling.LANCZOS)
    if abs(angle) > 0.1:
        sp = sp.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        nw, nh = sp.size

    if tint_rgb is not None or opacity < 0.999:
        arr = np.asarray(sp, dtype=np.float32)
        if tint_rgb is not None:
            arr[..., 0] = np.clip(arr[..., 0] * tint_rgb[0], 0, 255)
            arr[..., 1] = np.clip(arr[..., 1] * tint_rgb[1], 0, 255)
            arr[..., 2] = np.clip(arr[..., 2] * tint_rgb[2], 0, 255)
        arr[..., 3] = np.clip(arr[..., 3] * opacity, 0, 255)
        sp = Image.fromarray(arr.astype(np.uint8), mode="RGBA")

    out = canvas.convert("RGBA")
    px = int(round(center_x - nw / 2.0))
    py = int(round(bottom_y - nh)) if anchor == "bottom" else int(round(bottom_y - nh / 2.0))

    if shadow and anchor == "bottom":
        sw = max(18, int(nw * shadow_width_ratio))
        sh = max(8, int(target_h * 0.10))
        sh_layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh_layer)
        sx0 = int(center_x - sw / 2)
        sy0 = int(bottom_y - sh * 0.58)
        sd.ellipse([sx0, sy0, sx0 + sw, sy0 + sh], fill=(42, 30, 26, int(255 * shadow_alpha)))
        sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(max(4.0, sh * 0.45)))
        out = Image.alpha_composite(out, sh_layer)

    out.paste(sp, (px, py), sp)
    return out.convert("RGB")


def _soft_postcard_matte(canvas: Image.Image, border_px: int = 16, warm: bool = True) -> Image.Image:
    """Optional whisper-soft creamy deckle vignette frame for postcards (no text!)."""
    w, h = canvas.size
    arr = np.asarray(canvas, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = np.minimum(xx, w - 1 - xx)
    dy = np.minimum(yy, h - 1 - yy)
    edge = np.minimum(dx, dy)
    # Soft feathered cream frame just along outer 12-18px
    m = np.clip((border_px - edge) / 5.0, 0.0, 1.0)
    col = np.array([255, 246, 229] if warm else [246, 242, 236], dtype=np.float32)[None, None, :]
    out = arr * (1.0 - m[..., None] * 0.88) + col * (m[..., None] * 0.88)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGB")


def build_story_illustrations() -> List[Path]:
    story_dir = ART_ROOT / "story"
    story_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    def _save(name: str, im: Image.Image) -> None:
        p = story_dir / name
        im.save(p, format="PNG", optimize=True)
        written.append(p)
        print(f"OK story/{name:30s} {im.size[0]}x{im.size[1]} RGB  bytes={p.stat().st_size}")

    mesita_p = rf"{DIORAMA_SRC}\preview_mesita_de_noche.png"
    pasillo_p = rf"{DIORAMA_SRC}\preview_pasillo_calcetines.png"
    fuerte_p = rf"{DIORAMA_SRC}\preview_fuerte_cojines.png"
    ventana_p = rf"{DIORAMA_SRC}\preview_silla_ventana.png"
    hub_p = rf"{DIORAMA_SRC}\preview_escritorio_hub.png"

    # 1. title_cover.png — Enchanting wide storybook spread with all 4 heroes & roomy top for title UI
    c = _crop_inside_diorama(mesita_p, (0.18, 0.21, 0.82, 0.84))
    c = _grade_gouache(c, warm_mul=(1.08, 1.00, 0.90), shadow_tint=(0.18, 0.16, 0.34), shadow_strength=0.28, saturation=1.22, contrast=1.10, vignette=0.52, soft_bloom=0.26, seed=11)
    c = _draw_light_beam(c, [(255, 195), (120, 610), (760, 610)], color=(255, 218, 134), alpha=48, blur=36.0)
    c = _add_radial_glow(c, 270, 200, 380, color=(255, 214, 128), strength=0.45)
    c = _add_radial_glow(c, 640, 120, 260, color=(255, 232, 168), strength=0.18)
    # Soft fairy-light sparkle band + fireflies
    c = _draw_fireflies(c, 36, seed=101, region=(0.06, 0.08, 0.94, 0.86), scale=1.05)
    # All 4 heroes warmly lit on the rug (middle-lower band so title logo reads above!)
    c = _place_sprite(c, "heroes/borrador_idle.png", 265, 650, 215, tint_rgb=(1.0, 0.97, 0.93))
    c = _place_sprite(c, "heroes/clip_idle.png", 465, 668, 240, tint_rgb=(1.0, 0.98, 0.95))
    c = _place_sprite(c, "heroes/pinta_idle.png", 680, 682, 262, tint_rgb=(1.04, 1.0, 0.95))
    c = _place_sprite(c, "heroes/lupa_idle.png", 895, 658, 224, flip_x=True, tint_rgb=(1.02, 0.98, 0.92))
    c = _place_sprite(c, "enemies/pinza_calmed.png", 1070, 636, 132, flip_x=True, tint_rgb=(0.94, 0.92, 0.96), shadow_alpha=0.28)
    c = _add_radial_glow(c, 640, 560, 420, color=(255, 216, 150), strength=0.12)
    _save("title_cover.png", c)

    # 2. intro_1_rain.png — Rainy cozy night, dimming desk lamp, glowing ink drop hitting open sketchbook
    c = _crop_inside_diorama(hub_p, (0.19, 0.21, 0.81, 0.82))
    c = _grade_gouache(c, warm_mul=(0.82, 0.85, 1.04), shadow_tint=(0.12, 0.14, 0.30), shadow_strength=0.38, saturation=1.08, contrast=1.08, vignette=0.60, soft_bloom=0.18, seed=22)
    # Soft moonlit rain beam from right upper window corner
    c = _draw_light_beam(c, [(1020, 0), (1280, 0), (880, 720), (420, 720)], color=(166, 198, 248), alpha=38, blur=34.0)
    # Dim warm amber dying lamp pool
    c = _add_radial_glow(c, 285, 245, 280, color=(255, 196, 112), strength=0.32)
    # Falling rain streaks softly across the scene
    c = _draw_rain_streaks(c, seed=202, count=110, alpha_scale=1.05)
    # Glowing magical drop of ink landing on the open sketchbook center!
    drop_x, drop_y = 635, 455
    c = _add_radial_glow(c, drop_x, drop_y, 240, color=(150, 206, 255), strength=0.45)
    c = _add_radial_glow(c, drop_x, drop_y, 85, color=(255, 232, 168), strength=0.55)
    # Draw delicate ripple rings & falling luminous ink droplet
    rip = Image.new("RGBA", c.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rip)
    for rx, ry, a in ((42, 14, 150), (82, 26, 95), (126, 38, 52)):
        rd.ellipse([drop_x - rx, drop_y - ry, drop_x + rx, drop_y + ry], outline=(235, 244, 255, a), width=2)
    # Luminous ink drop above the ripple
    rd.ellipse([drop_x - 10, drop_y - 46, drop_x + 10, drop_y - 20], fill=(224, 238, 255, 240))
    rd.polygon([(drop_x, drop_y - 68), (drop_x - 9, drop_y - 36), (drop_x + 9, drop_y - 36)], fill=(224, 238, 255, 240))
    rip = rip.filter(ImageFilter.GaussianBlur(0.7))
    c = Image.alpha_composite(c.convert("RGBA"), rip).convert("RGB")
    c = _draw_fireflies(c, 18, seed=203, region=(0.30, 0.30, 0.72, 0.78), color=(198, 224, 255), scale=0.85)
    _save("intro_1_rain.png", c)

    # 3. intro_2_sketchbook.png — Pinta & Clip stepping out of the glowing open sketchbook!
    c = _crop_inside_diorama(hub_p, (0.20, 0.24, 0.80, 0.83))
    c = _grade_gouache(c, warm_mul=(1.10, 1.02, 0.88), shadow_tint=(0.22, 0.16, 0.30), shadow_strength=0.20, saturation=1.24, contrast=1.08, vignette=0.44, soft_bloom=0.28, seed=33)
    c = _add_radial_glow(c, 640, 445, 420, color=(255, 224, 146), strength=0.46)
    c = _draw_light_beam(c, [(410, 460), (870, 460), (1040, 0), (240, 0)], color=(255, 234, 174), alpha=40, blur=32.0)
    c = _draw_fireflies(c, 42, seed=303, region=(0.18, 0.12, 0.82, 0.84), scale=1.15)
    c = _place_sprite(c, "heroes/pinta_action.png", 495, 592, 305, tint_rgb=(1.04, 1.01, 0.96), angle=-4)
    c = _place_sprite(c, "heroes/clip_walk.png", 795, 582, 285, flip_x=True, tint_rgb=(1.02, 0.99, 0.95), angle=4)
    c = _place_sprite(c, "heroes/pinta_plane.png", 955, 235, 118, anchor="center", angle=-10, shadow=False)
    _save("intro_2_sketchbook.png", c)

    # 4. intro_3_coat_shadow.png — Gentle Little Nightmares-inspired wide moonlit coat silhouette
    c = _crop_inside_diorama(ventana_p, (0.18, 0.21, 0.82, 0.84))
    c = _grade_gouache(c, warm_mul=(0.86, 0.90, 1.08), shadow_tint=(0.11, 0.13, 0.28), shadow_strength=0.42, saturation=1.08, contrast=1.10, vignette=0.58, soft_bloom=0.22, seed=44)
    c = _draw_light_beam(c, [(480, 30), (795, 30), (960, 720), (310, 720)], color=(178, 206, 250), alpha=42, blur=36.0)
    c = _draw_rain_streaks(c, seed=404, count=72, alpha_scale=0.65)
    c = _add_radial_glow(c, 580, 145, 240, color=(205, 224, 255), strength=0.34)
    # Tall poetic empty coat draped directly over the giant wooden chair backrest & seat!
    c = _place_sprite(c, "bosses/abrigo_shadow.png", 640, 488, 378, tint_rgb=(0.90, 0.92, 1.06), shadow_alpha=0.42, shadow_width_ratio=0.54)
    # Tiny heroes gazing up across the rug for epic cozy miniature scale
    c = _place_sprite(c, "heroes/pinta_idle.png", 550, 682, 178, tint_rgb=(0.92, 0.92, 1.05))
    c = _place_sprite(c, "heroes/clip_idle.png", 718, 688, 170, flip_x=True, tint_rgb=(0.90, 0.92, 1.05))
    c = _draw_fireflies(c, 16, seed=405, region=(0.18, 0.16, 0.82, 0.72), color=(196, 220, 255), scale=0.80)
    _save("intro_3_coat_shadow.png", c)

    # 5. postcard_1_mesita.png — Warm nostalgic nightstand postcard with happy calmed friends
    c = _crop_inside_diorama(mesita_p, (0.18, 0.21, 0.82, 0.84))
    c = _grade_gouache(c, warm_mul=(1.10, 1.02, 0.90), shadow_tint=(0.24, 0.16, 0.26), shadow_strength=0.18, saturation=1.24, contrast=1.06, vignette=0.34, soft_bloom=0.28, seed=55)
    c = _add_radial_glow(c, 265, 200, 420, color=(255, 222, 140), strength=0.46)
    c = _draw_light_beam(c, [(275, 195), (120, 660), (760, 660)], color=(255, 224, 144), alpha=42, blur=32.0)
    c = _draw_fireflies(c, 28, seed=505, region=(0.08, 0.10, 0.92, 0.82), scale=1.0)
    c = _place_sprite(c, "heroes/pinta_idle.png", 360, 660, 232)
    c = _place_sprite(c, "heroes/clip_idle.png", 550, 666, 222)
    c = _place_sprite(c, "enemies/pinza_calmed.png", 760, 646, 165, flip_x=True)
    c = _place_sprite(c, "enemies/pelusin_calmed.png", 950, 650, 178)
    c = _place_sprite(c, "ui/sticker_sol.png", 1110, 155, 112, anchor="center", angle=8, shadow_alpha=0.22)
    c = _soft_postcard_matte(c, border_px=14)
    _save("postcard_1_mesita.png", c)

    # 6. postcard_2_calcetines.png — Festive sock banners & smiling El Rey Pinza
    c = _crop_inside_diorama(pasillo_p, (0.18, 0.21, 0.82, 0.84))
    c = _grade_gouache(c, warm_mul=(1.10, 1.03, 0.92), shadow_tint=(0.24, 0.16, 0.28), shadow_strength=0.16, saturation=1.25, contrast=1.05, vignette=0.32, soft_bloom=0.24, seed=66)
    c = _add_radial_glow(c, 290, 240, 320, color=(255, 222, 148), strength=0.35)
    c = _add_radial_glow(c, 980, 240, 320, color=(255, 212, 152), strength=0.35)
    c = _draw_paper_stars(c, seed=606, count=12)
    c = _draw_fireflies(c, 26, seed=607, scale=0.95)
    c = _place_sprite(c, "bosses/rey_pinza_calmed.png", 645, 638, 332)
    c = _place_sprite(c, "heroes/pinta_walk.png", 345, 666, 222)
    c = _place_sprite(c, "heroes/clip_action.png", 930, 668, 222, flip_x=True)
    c = _place_sprite(c, "enemies/nota_calmed.png", 170, 648, 148)
    c = _soft_postcard_matte(c, border_px=14)
    _save("postcard_2_calcetines.png", c)

    # 7. postcard_3_cojines.png — Cozy glowing pillow fort with paper stars & butterflies
    c = _crop_inside_diorama(fuerte_p, (0.18, 0.21, 0.82, 0.84))
    c = _grade_gouache(c, warm_mul=(1.08, 1.02, 0.94), shadow_tint=(0.22, 0.17, 0.34), shadow_strength=0.22, saturation=1.24, contrast=1.06, vignette=0.36, soft_bloom=0.30, seed=77)
    c = _add_radial_glow(c, 345, 360, 290, color=(255, 214, 134), strength=0.40)
    c = _add_radial_glow(c, 920, 360, 290, color=(255, 218, 142), strength=0.40)
    c = _add_radial_glow(c, 640, 260, 420, color=(255, 232, 174), strength=0.22)
    c = _draw_paper_stars(c, seed=707, count=14)
    c = _draw_fireflies(c, 34, seed=708, scale=1.0)
    c = _place_sprite(c, "heroes/borrador_idle.png", 405, 662, 226)
    c = _place_sprite(c, "heroes/lupa_action.png", 660, 672, 240)
    c = _place_sprite(c, "enemies/nota_calmed.png", 885, 650, 168, flip_x=True)
    c = _place_sprite(c, "enemies/boton_calmed.png", 205, 648, 164)
    c = _place_sprite(c, "enemies/tinta_calmed.png", 525, 285, 162, anchor="center", angle=-10, shadow=False)
    c = _place_sprite(c, "enemies/tinta_calmed.png", 930, 255, 126, anchor="center", flip_x=True, angle=14, shadow=False)
    c = _soft_postcard_matte(c, border_px=14)
    _save("postcard_3_cojines.png", c)

    # 8. postcard_4_ventana.png — Warm golden firefly finale: cozy sweater chair + 4 waving heroes!
    c = _crop_inside_diorama(ventana_p, (0.18, 0.21, 0.82, 0.84))
    c = _grade_gouache(c, warm_mul=(1.14, 1.04, 0.88), shadow_tint=(0.24, 0.18, 0.28), shadow_strength=0.14, saturation=1.24, contrast=1.06, vignette=0.30, soft_bloom=0.34, seed=88)
    c = _draw_light_beam(c, [(475, 30), (805, 30), (1050, 720), (230, 720)], color=(255, 228, 152), alpha=56, blur=36.0)
    c = _add_radial_glow(c, 640, 290, 460, color=(255, 224, 138), strength=0.48)
    c = _add_radial_glow(c, 640, 325, 210, color=(255, 238, 178), strength=0.42)
    # 4 corner lanterns glowing warm
    for lx, ly in ((220, 430), (1060, 430), (260, 270), (1020, 270)):
        c = _add_radial_glow(c, lx, ly, 165, color=(255, 218, 132), strength=0.32)
    c = _place_sprite(c, "bosses/abrigo_sweater_revealed.png", 640, 502, 340, shadow_alpha=0.30, shadow_width_ratio=0.58)
    c = _place_sprite(c, "bosses/abrigo_fireflies.png", 415, 255, 195, anchor="center", shadow=False, opacity=0.95)
    c = _place_sprite(c, "bosses/abrigo_fireflies.png", 885, 240, 185, anchor="center", flip_x=True, shadow=False, opacity=0.95)
    c = _draw_fireflies(c, 48, seed=808, scale=1.12)
    # All 4 heroes waving goodbye happily across the warm sunlit rug!
    c = _place_sprite(c, "heroes/borrador_walk.png", 295, 672, 204)
    c = _place_sprite(c, "heroes/clip_idle.png", 495, 682, 214)
    c = _place_sprite(c, "heroes/pinta_idle.png", 765, 684, 224)
    c = _place_sprite(c, "heroes/lupa_walk.png", 965, 672, 206, flip_x=True)
    c = _place_sprite(c, "enemies/tinta_calmed.png", 815, 145, 118, anchor="center", flip_x=True, angle=14, shadow=False)
    c = _soft_postcard_matte(c, border_px=14)
    _save("postcard_4_ventana.png", c)

    return written


# ---------------------------------------------------------------------------
# Verification contact sheets (dual slate-tile backdrop exposes halos & leaks)
# ---------------------------------------------------------------------------

def _make_qa_bg(w: int, h: int) -> Image.Image:
    arr = np.empty((h, w, 3), dtype=np.uint8)
    tile = 24
    yy, xx = np.indices((h, w))
    pat = ((xx // tile) + (yy // tile)) % 2
    arr[pat == 0] = (52, 62, 82)
    arr[pat == 1] = (44, 53, 71)
    return Image.fromarray(arr, mode="RGB")


def build_contact_sheet(
    items: List[Tuple[str, Path]],
    out_path: Path,
    cols: int = 4,
    cell_w: int = 260,
    cell_h: int = 270,
    opaque: bool = False,
) -> Optional[Path]:
    existing = [(label, p) for label, p in items if p.exists()]
    if not existing:
        return None
    rows = (len(existing) + cols - 1) // cols
    pad = 14
    bg = _make_qa_bg(cols * cell_w + (cols + 1) * pad, rows * cell_h + (rows + 1) * pad)
    draw = ImageDraw.Draw(bg)

    for idx, (label, path) in enumerate(existing):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_w + pad)
        y = pad + r * (cell_h + pad)
        draw.rectangle([x - 2, y - 2, x + cell_w + 1, y + cell_h + 1], outline=(112, 128, 154), width=1)
        im = Image.open(path)
        max_w, max_h = cell_w - 14, cell_h - 32
        im.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
        ix = x + (cell_w - im.width) // 2
        iy = y + (max_h - im.height) // 2 + 4
        if opaque or im.mode != "RGBA":
            bg.paste(im.convert("RGB"), (ix, iy))
        else:
            bg.paste(im, (ix, iy), im)
        draw.text((x + 8, y + cell_h - 21), label, fill=(255, 247, 232))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bg.save(out_path, format="PNG")
    return out_path


def run_processing(contact_dir: Path, build_contacts: bool = True) -> None:
    count = 0
    for s_idx, sheet in enumerate(SHEETS):
        src = Path(sheet.path)
        if not src.exists():
            print(f"SKIP missing sheet: {src}")
            continue
        img = Image.open(src)
        quads = split_2x2_sheet(img)
        for q_key, spec in sheet.quads.items():
            cut = remove_chroma_green(
                quads[q_key],
                allow_interior_green_clear=spec.allow_interior_green_clear,
                soft_glow_mode=spec.soft_glow_mode,
                protect_olive_low_sat=spec.protect_olive_low_sat,
                drop_tiny_below=spec.drop_tiny_below,
                despill_strength=spec.despill_strength,
            )
            final = compose_diecut_sticker(cut, spec, seed=s_idx * 37 + ord(q_key[0]) * 7 + ord(q_key[1]))
            out = ART_ROOT / spec.out_rel
            out.parent.mkdir(parents=True, exist_ok=True)
            final.save(out, format="PNG", optimize=True)
            a = np.asarray(final)[..., 3]
            cov = float((a > 128).mean()) * 100.0
            print(f"OK {spec.out_rel:36s} {final.size[0]}x{final.size[1]} RGBA cov={cov:4.1f}% bytes={out.stat().st_size}")
            count += 1

    story_paths = build_story_illustrations()
    count += len(story_paths)
    print(f"TOTAL processed: {count} asset(s).")

    if build_contacts:
        heroes_items = [(p.name, p) for p in sorted((ART_ROOT / "heroes").glob("*.png"))]
        enemies_ui_items = [
            (p.name, p) for sub in ("enemies", "ui") if (ART_ROOT / sub).exists()
            for p in sorted((ART_ROOT / sub).glob("*.png"))
        ]
        bosses_items = [(p.name, p) for p in sorted((ART_ROOT / "bosses").glob("*.png"))]
        story_items = [(p.name, p) for p in sorted((ART_ROOT / "story").glob("*.png"))]

        c1 = build_contact_sheet(heroes_items + enemies_ui_items[:11], contact_dir / "contact_heroes_enemies.png", cols=4, cell_w=240, cell_h=250)
        c2 = build_contact_sheet(bosses_items + enemies_ui_items[11:], contact_dir / "contact_bosses_ui.png", cols=4, cell_w=260, cell_h=275)
        c3 = build_contact_sheet(story_items, contact_dir / "contact_story_postcards.png", cols=2, cell_w=540, cell_h=330, opaque=True)
        for p in (c1, c2, c3):
            if p:
                print(f"CONTACT: {p}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Process Nano Banana sprite sheets & compose story art.")
    parser.add_argument("--contact-dir", type=Path, default=DEFAULT_CONTACT_DIR)
    parser.add_argument("--no-contacts", action="store_true")
    args = parser.parse_args()
    run_processing(args.contact_dir, build_contacts=not args.no_contacts)


if __name__ == "__main__":
    main()
