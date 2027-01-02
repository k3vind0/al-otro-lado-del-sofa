"""Generate seamless tileable dark-dungeon PBR textures for Blender 5.3 worlds.

Outputs crisp 512x512 PNG maps into assets/textures/world_*.png using
numpy + Pillow (periodic FBM, Voronoi cellular fractures, ashlar flagstones,
wood planks, hammered iron, mossy rock, crystals, embers, chasm veins, and
the Room 6 boss sanctum runic sigil).
"""

from __future__ import annotations

import math
import os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "textures"
SIZE = 512


def _ensure_dir() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)


def _tile_noise(freq_x: int, freq_y: int, seed: int, size: int = SIZE) -> np.ndarray:
    """Periodic smooth value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((freq_y, freq_x), dtype=np.float32)
    ys = np.linspace(0, freq_y, size, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, freq_x, size, endpoint=False, dtype=np.float32)
    yi = np.floor(ys).astype(np.int32)
    xi = np.floor(xs).astype(np.int32)
    yf = ys - yi
    xf = xs - xi
    # Quintic smoothstep
    uy = yf * yf * yf * (yf * (yf * 6.0 - 15.0) + 10.0)
    ux = xf * xf * xf * (xf * (xf * 6.0 - 15.0) + 10.0)

    y0 = yi[:, None] % freq_y
    y1 = (yi[:, None] + 1) % freq_y
    x0 = xi[None, :] % freq_x
    x1 = (xi[None, :] + 1) % freq_x

    v00 = grid[y0, x0]
    v10 = grid[y0, x1]
    v01 = grid[y1, x0]
    v11 = grid[y1, x1]

    nx0 = v00 + (v10 - v00) * ux[None, :]
    nx1 = v01 + (v11 - v01) * ux[None, :]
    return nx0 + (nx1 - nx0) * uy[:, None]


def _fbm(octaves: list[tuple[int, float]], seed: int, size: int = SIZE) -> np.ndarray:
    total = np.zeros((size, size), dtype=np.float32)
    norm = 0.0
    for i, (freq, amp) in enumerate(octaves):
        total += _tile_noise(freq, freq, seed + i * 37, size) * amp
        norm += amp
    return np.clip(total / max(norm, 1e-6), 0.0, 1.0)


def _ridged_fbm(octaves: list[tuple[int, float]], seed: int, size: int = SIZE) -> np.ndarray:
    total = np.zeros((size, size), dtype=np.float32)
    norm = 0.0
    for i, (freq, amp) in enumerate(octaves):
        n = _tile_noise(freq, freq, seed + i * 53, size)
        r = 1.0 - np.abs(n * 2.0 - 1.0)
        total += (r * r) * amp
        norm += amp
    return np.clip(total / max(norm, 1e-6), 0.0, 1.0)


def _voronoi_tileable(cells: int, seed: int, size: int = SIZE, jitter: float = 0.82) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (f1_dist, edge_dist, cell_id_norm) periodic Voronoi maps."""
    rng = np.random.default_rng(seed)
    pts_x = (np.arange(cells)[None, :] + 0.5 + (rng.random((cells, cells)) - 0.5) * jitter) / cells
    pts_y = (np.arange(cells)[:, None] + 0.5 + (rng.random((cells, cells)) - 0.5) * jitter) / cells
    cid = rng.random((cells, cells), dtype=np.float32)

    coords = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    gx, gy = np.meshgrid(coords, coords)
    cx = np.floor(gx * cells).astype(np.int32)
    cy = np.floor(gy * cells).astype(np.int32)

    f1 = np.full((size, size), 99.0, dtype=np.float32)
    f2 = np.full((size, size), 99.0, dtype=np.float32)
    best_id = np.zeros((size, size), dtype=np.float32)

    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nx = (cx + dx) % cells
            ny = (cy + dy) % cells
            px = pts_x[ny, nx]
            py = pts_y[ny, nx]
            # Wrap-around delta in [-0.5, 0.5]
            ddx = px - gx
            ddx -= np.round(ddx)
            ddy = py - gy
            ddy -= np.round(ddy)
            d = np.sqrt(ddx * ddx + ddy * ddy) * cells
            closer = d < f1
            f2 = np.where(closer, f1, np.minimum(f2, d))
            f1 = np.where(closer, d, f1)
            best_id = np.where(closer, cid[ny, nx], best_id)

    edge = np.clip(f2 - f1, 0.0, 1.0)
    return np.clip(f1, 0.0, 1.0), edge, best_id


def _height_to_normal(height: np.ndarray, strength: float = 4.0) -> np.ndarray:
    """Periodic Sobel-style height -> tangent-space normal (OpenGL +Y up)."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    # Image Y goes down, OpenGL normal +Y points up, so invert dy
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    length = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgb = np.stack([(nx / length) * 0.5 + 0.5, (ny / length) * 0.5 + 0.5, (nz / length) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def _save_rgb(name: str, arr: np.ndarray) -> None:
    arr8 = np.clip(arr, 0, 255).astype(np.uint8) if arr.dtype != np.uint8 else arr
    Image.fromarray(arr8, mode="RGB").save(OUT_DIR / name)


def _save_gray(name: str, arr: np.ndarray) -> None:
    arr8 = np.clip(arr * 255.0, 0, 255).astype(np.uint8) if arr.dtype != np.uint8 else arr
    Image.fromarray(arr8, mode="L").save(OUT_DIR / name)


def _brick_mask(rows: int, cols: int, mortar_x: float, mortar_y: float, seed: int, bevel: float = 0.08, warp_amp: float = 0.012) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (stone_height, inside_mask, stone_id) for staggered ashlar / flagstones."""
    rng = np.random.default_rng(seed)
    coords = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    u, v = np.meshgrid(coords, coords)
    warp_u = (_fbm([(6, 1.0), (14, 0.5), (28, 0.25)], seed + 11) - 0.5) * warp_amp
    warp_v = (_fbm([(6, 1.0), (14, 0.5), (28, 0.25)], seed + 23) - 0.5) * warp_amp
    uw = (u + warp_u) % 1.0
    vw = (v + warp_v) % 1.0

    row_f = vw * rows
    row_i = np.floor(row_f).astype(np.int32) % rows
    row_local = row_f - np.floor(row_f)

    # Stagger every odd row by half stone + tiny row jitter
    row_shifts = (np.arange(rows) % 2) * 0.5 + (rng.random(rows) - 0.5) * 0.14
    col_f = (uw + row_shifts[row_i] / cols) * cols
    col_i = np.floor(col_f).astype(np.int32) % cols
    col_local = col_f - np.floor(col_f)

    id_table = rng.random((rows, cols), dtype=np.float32)
    stone_id = id_table[row_i, col_i]

    dist_x = np.minimum(col_local, 1.0 - col_local)
    dist_y = np.minimum(row_local, 1.0 - row_local)
    edge_x = np.clip((dist_x - mortar_x) / max(bevel, 1e-4), 0.0, 1.0)
    edge_y = np.clip((dist_y - mortar_y) / max(bevel, 1e-4), 0.0, 1.0)
    smooth_x = edge_x * edge_x * (3.0 - 2.0 * edge_x)
    smooth_y = edge_y * edge_y * (3.0 - 2.0 * edge_y)
    inside = np.minimum(smooth_x, smooth_y)
    return inside, (inside > 0.18).astype(np.float32), stone_id


def _lerp_color(c0: tuple[float, float, float], c1: tuple[float, float, float], t: np.ndarray) -> np.ndarray:
    tt = t[..., None]
    a = np.array(c0, dtype=np.float32)[None, None, :]
    b = np.array(c1, dtype=np.float32)[None, None, :]
    return a + (b - a) * tt


def build_flagstone() -> None:
    # Two-layer organic staggered flagstones with softer weathered seams (less grid-like!)
    inside_a, _, sid_a = _brick_mask(rows=3, cols=3, mortar_x=0.020, mortar_y=0.022, seed=101, bevel=0.055, warp_amp=0.032)
    inside_b, _, sid_b = _brick_mask(rows=6, cols=4, mortar_x=0.018, mortar_y=0.018, seed=117, bevel=0.050, warp_amp=0.028)
    mix_mask = np.clip((_fbm([(3, 0.7), (6, 0.3)], seed=121) - 0.42) * 4.0, 0.0, 1.0)
    inside = inside_a * (1.0 - mix_mask) + inside_b * mix_mask
    sid = sid_a * (1.0 - mix_mask) + sid_b * mix_mask

    grain = _fbm([(8, 0.5), (20, 0.3), (48, 0.2), (96, 0.1)], seed=102)
    cracks = _ridged_fbm([(5, 0.6), (13, 0.3), (28, 0.15)], seed=105)
    crack_dip = np.clip((cracks - 0.78) * 4.6, 0.0, 1.0)
    moss = np.clip((_fbm([(5, 0.7), (12, 0.4), (28, 0.2)], seed=108) - 0.54) * 3.2, 0.0, 1.0) * (1.0 - inside * 0.78)

    height = np.clip(inside * (0.42 + sid * 0.16 + grain * 0.22 - crack_dip * 0.28) + grain * 0.14, 0.0, 1.0)

    # Rich dark-slate indigo flagstones with warm-dust highlights & worn patina
    stone_col = _lerp_color((42, 46, 58), (88, 92, 106), np.clip(sid * 0.42 + grain * 0.58 - crack_dip * 0.42, 0.0, 1.0))
    dust = np.clip((_fbm([(6, 0.6), (16, 0.4)], seed=109) - 0.56) * 2.5, 0.0, 1.0) * inside
    stone_col = stone_col * (1.0 - dust[..., None] * 0.28) + np.array([118, 96, 74])[None, None, :] * (dust[..., None] * 0.28)
    mortar_col = _lerp_color((16, 17, 23), (30, 33, 40), grain)
    moss_col = _lerp_color((28, 52, 34), (60, 92, 54), grain)

    albedo = mortar_col + (stone_col - mortar_col) * np.clip(inside * 1.15, 0.0, 1.0)[..., None]
    albedo = albedo * (1.0 - moss[..., None] * 0.78) + moss_col * (moss[..., None] * 0.78)

    # Crisp wet reflective puddles contrasting matte stone (gorgeous Forward+ torch reflections!)
    puddles = np.clip((_fbm([(3, 0.7), (7, 0.3)], seed=113) - 0.54) * 3.8, 0.0, 1.0)
    rough = np.clip(0.88 - inside * 0.14 + crack_dip * 0.12 - puddles * 0.64 + moss * 0.18 - grain * 0.08, 0.14, 0.96)
    # Darken wet puddle stones slightly for true PBR realism!
    albedo *= (1.0 - puddles[..., None] * 0.28)

    _save_rgb("world_flagstone_albedo.png", albedo)
    _save_gray("world_flagstone_rough.png", rough)
    _save_rgb("world_flagstone_normal.png", _height_to_normal(height, strength=4.2))


def build_dungeon_stone() -> None:
    inside, _, sid = _brick_mask(rows=8, cols=4, mortar_x=0.022, mortar_y=0.036, seed=201, bevel=0.065, warp_amp=0.01)
    grain = _fbm([(10, 0.5), (24, 0.3), (56, 0.2)], seed=202)
    # Vertical damp grime streaks
    streaks = _tile_noise(28, 3, seed=204)
    streaks = np.clip((streaks - 0.42) * 1.8, 0.0, 1.0)
    moss = np.clip((_fbm([(6, 0.6), (16, 0.4)], seed=207) - 0.58) * 2.8, 0.0, 1.0) * (1.0 - inside * 0.55)

    height = np.clip(inside * (0.64 + sid * 0.18 + grain * 0.18) + grain * 0.06, 0.0, 1.0)
    stone_col = _lerp_color((34, 38, 49), (74, 79, 92), np.clip(sid * 0.5 + grain * 0.5, 0.0, 1.0))
    stone_col *= (1.0 - streaks[..., None] * 0.32)
    mortar_col = _lerp_color((11, 13, 18), (22, 24, 31), grain)
    moss_col = _lerp_color((24, 42, 31), (48, 72, 46), grain)

    albedo = mortar_col + (stone_col - mortar_col) * inside[..., None]
    albedo = albedo * (1.0 - moss[..., None] * 0.65) + moss_col * (moss[..., None] * 0.65)
    rough = np.clip(0.88 - inside * 0.14 - streaks * 0.20 + moss * 0.18, 0.38, 0.96)

    _save_rgb("world_dungeon_stone_albedo.png", albedo)
    _save_gray("world_dungeon_stone_rough.png", rough)
    _save_rgb("world_dungeon_stone_normal.png", _height_to_normal(height, strength=7.2))


def build_basalt_rock() -> None:
    f1, edge, cid = _voronoi_tileable(cells=7, seed=301, jitter=0.90)
    ridge = _ridged_fbm([(5, 0.5), (12, 0.3), (26, 0.2), (56, 0.12)], seed=302)
    detail = _fbm([(12, 0.6), (32, 0.3), (64, 0.15)], seed=304)
    # Horizontal geological strata
    ys = np.linspace(0, 1, SIZE, endpoint=False, dtype=np.float32)[:, None]
    strata = np.sin((ys + detail * 0.12) * math.tau * 7.0) * 0.5 + 0.5

    cracks = np.clip(1.0 - edge * 7.0, 0.0, 1.0)
    height = np.clip(0.25 + ridge * 0.48 + (1.0 - f1) * 0.20 + strata * 0.12 - cracks * 0.36, 0.0, 1.0)

    # Deep moody indigo-charcoal basalt framing the cave with crisp slate ridges
    base = _lerp_color((16, 18, 26), (52, 56, 68), np.clip(ridge * 0.65 + strata * 0.25 + cid * 0.15 - cracks * 0.5, 0.0, 1.0))
    # Faint warm iron-oxide flecks on ridge crests
    crest = np.clip((height - 0.68) * 3.0, 0.0, 1.0)
    base = base * (1.0 - crest[..., None] * 0.25) + np.array([76, 68, 66])[None, None, :] * (crest[..., None] * 0.25)
    rough = np.clip(0.92 - ridge * 0.20 - crest * 0.10 + cracks * 0.12, 0.46, 0.98)

    _save_rgb("world_basalt_rock_albedo.png", base)
    _save_gray("world_basalt_rock_rough.png", rough)
    _save_rgb("world_basalt_rock_normal.png", _height_to_normal(height, strength=9.0))


def build_mossy_stone() -> None:
    inside, _, sid = _brick_mask(rows=5, cols=5, mortar_x=0.036, mortar_y=0.036, seed=401, bevel=0.09, warp_amp=0.024)
    grain = _fbm([(8, 0.5), (22, 0.3), (52, 0.2)], seed=402)
    moss_n = _fbm([(4, 0.6), (11, 0.4), (24, 0.25)], seed=405)
    moss = np.clip((moss_n - 0.38) * 2.6, 0.0, 1.0) * (1.0 - inside * 0.45)

    height = np.clip(inside * (0.60 + sid * 0.18 + grain * 0.18) + moss * 0.12, 0.0, 1.0)
    stone_col = _lerp_color((34, 41, 48), (68, 76, 82), np.clip(sid * 0.4 + grain * 0.6, 0.0, 1.0))
    moss_col = _lerp_color((24, 52, 34), (62, 102, 56), np.clip(grain * 0.7 + moss_n * 0.3, 0.0, 1.0))
    mortar_col = np.array([15, 21, 18], dtype=np.float32)[None, None, :]

    albedo = mortar_col + (stone_col - mortar_col) * inside[..., None]
    albedo = albedo * (1.0 - moss[..., None] * 0.85) + moss_col * (moss[..., None] * 0.85)
    rough = np.clip(0.76 - inside * 0.22 + moss * 0.28 - grain * 0.08, 0.28, 0.96)

    _save_rgb("world_mossy_stone_albedo.png", albedo)
    _save_gray("world_mossy_stone_rough.png", rough)
    _save_rgb("world_mossy_stone_normal.png", _height_to_normal(height, strength=6.8))


def build_dark_timber() -> None:
    planks = 6
    coords = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    u, v = np.meshgrid(coords, coords)
    plank_f = v * planks
    plank_i = np.floor(plank_f).astype(np.int32) % planks
    plank_l = plank_f - np.floor(plank_f)
    rng = np.random.default_rng(501)
    p_tone = rng.random(planks, dtype=np.float32)[plank_i]
    p_shift = rng.random(planks, dtype=np.float32)[plank_i]

    edge = np.clip((np.minimum(plank_l, 1.0 - plank_l) - 0.024) / 0.045, 0.0, 1.0)
    grain_long = _tile_noise(6, 56, seed=502)
    ring_warp = _fbm([(4, 0.6), (10, 0.4)], seed=503)
    rings = np.sin((plank_l * 2.5 + p_shift + ring_warp * 0.7) * math.tau * 3.2) * 0.5 + 0.5
    wood = np.clip(grain_long * 0.55 + rings * 0.45, 0.0, 1.0)

    # Vertical cross seams staggered per plank
    seam_u = ((u + p_shift) % 1.0)
    vseam = np.clip((np.minimum(seam_u, 1.0 - seam_u) - 0.006) / 0.012, 0.0, 1.0)
    mask = np.minimum(edge, vseam)

    height = np.clip(mask * (0.68 + wood * 0.24 + p_tone * 0.08), 0.0, 1.0)
    col = _lerp_color((36, 23, 15), (92, 60, 37), np.clip(wood * 0.65 + p_tone * 0.35, 0.0, 1.0))
    col *= (0.28 + 0.72 * mask[..., None])
    rough = np.clip(0.84 - wood * 0.22 + (1.0 - mask) * 0.14, 0.45, 0.96)

    _save_rgb("world_dark_timber_albedo.png", col)
    _save_gray("world_dark_timber_rough.png", rough)
    _save_rgb("world_dark_timber_normal.png", _height_to_normal(height, strength=4.8))


def build_forged_iron() -> None:
    f1, edge, _ = _voronoi_tileable(cells=14, seed=601, jitter=0.88)
    fine = _fbm([(16, 0.5), (40, 0.3), (84, 0.2)], seed=602)
    # Subtle warm bronze/rust wear specks
    rust = np.clip((_fbm([(7, 0.6), (18, 0.4)], seed=605) - 0.66) * 3.0, 0.0, 1.0)
    height = np.clip(0.55 - (1.0 - f1) * 0.18 + fine * 0.16, 0.0, 1.0)

    iron = _lerp_color((34, 37, 45), (86, 90, 102), np.clip(fine * 0.65 + edge * 0.35, 0.0, 1.0))
    rust_col = np.array([112, 66, 40], dtype=np.float32)[None, None, :]
    albedo = iron * (1.0 - rust[..., None] * 0.55) + rust_col * (rust[..., None] * 0.55)
    rough = np.clip(0.32 + (1.0 - edge) * 0.24 + rust * 0.46 + fine * 0.12, 0.20, 0.92)

    _save_rgb("world_forged_iron_albedo.png", albedo)
    _save_gray("world_forged_iron_rough.png", rough)
    _save_rgb("world_forged_iron_normal.png", _height_to_normal(height, strength=4.2))


def build_stone_trim() -> None:
    """Slightly warmer carved stone for arches, pillars, steps & pedestals (clear figure-ground)."""
    inside, _, sid = _brick_mask(rows=2, cols=4, mortar_x=0.016, mortar_y=0.025, seed=701, bevel=0.06, warp_amp=0.006)
    grain = _fbm([(10, 0.5), (26, 0.3), (60, 0.2)], seed=702)
    wear = _ridged_fbm([(8, 0.6), (20, 0.4)], seed=705)
    height = np.clip(inside * (0.68 + sid * 0.10 + grain * 0.14) + wear * 0.08, 0.0, 1.0)

    # Warm charcoal-taupe carved limestone with subtle bronze sheen on raised edges
    col = _lerp_color((58, 57, 62), (112, 106, 98), np.clip(sid * 0.35 + grain * 0.45 + wear * 0.20, 0.0, 1.0))
    col *= (0.35 + 0.65 * inside[..., None])
    rough = np.clip(0.72 - inside * 0.18 - wear * 0.10, 0.36, 0.92)

    _save_rgb("world_stone_trim_albedo.png", col)
    _save_gray("world_stone_trim_rough.png", rough)
    _save_rgb("world_stone_trim_normal.png", _height_to_normal(height, strength=5.8))


def build_crystals_and_embers() -> None:
    # Teal arcane crystal
    f1, edge, cid = _voronoi_tileable(cells=6, seed=801, jitter=0.75)
    facet = np.clip(edge * 2.2, 0.0, 1.0)
    vein = np.clip(1.0 - edge * 8.0, 0.0, 1.0)
    teal_base = _lerp_color((14, 72, 86), (48, 212, 206), np.clip(facet * 0.55 + cid * 0.45, 0.0, 1.0))
    teal_emit = _lerp_color((18, 128, 134), (116, 255, 240), np.clip(vein * 0.75 + (1.0 - f1) * 0.45, 0.0, 1.0))
    _save_rgb("world_crystal_teal_albedo.png", teal_base)
    _save_rgb("world_crystal_teal_emit.png", teal_emit)

    # Amber crystal
    f1a, edga, cida = _voronoi_tileable(cells=6, seed=811, jitter=0.75)
    faceta = np.clip(edga * 2.2, 0.0, 1.0)
    veina = np.clip(1.0 - edga * 8.0, 0.0, 1.0)
    amb_base = _lerp_color((96, 46, 12), (242, 162, 52), np.clip(faceta * 0.55 + cida * 0.45, 0.0, 1.0))
    amb_emit = _lerp_color((140, 72, 16), (255, 224, 118), np.clip(veina * 0.75 + (1.0 - f1a) * 0.45, 0.0, 1.0))
    _save_rgb("world_crystal_amber_albedo.png", amb_base)
    _save_rgb("world_crystal_amber_emit.png", amb_emit)

    # Violet void crystal (faceted amethyst matching teal & amber!)
    f1v, edgv, cidv = _voronoi_tileable(cells=6, seed=817, jitter=0.75)
    facetv = np.clip(edgv * 2.2, 0.0, 1.0)
    veinv = np.clip(1.0 - edgv * 8.0, 0.0, 1.0)
    vio_base = _lerp_color((32, 16, 62), (146, 78, 228), np.clip(facetv * 0.55 + cidv * 0.45, 0.0, 1.0))
    vio_emit = _lerp_color((54, 22, 108), (218, 164, 255), np.clip(veinv * 0.78 + (1.0 - f1v) * 0.40, 0.0, 1.0))
    _save_rgb("world_crystal_violet_albedo.png", vio_base)
    _save_rgb("world_crystal_violet_emit.png", vio_emit)

    # Forge embers (blackened coals with glowing orange-gold magma cracks)
    f1e, edgee, _ = _voronoi_tileable(cells=9, seed=821, jitter=0.88)
    flick = _fbm([(6, 0.6), (16, 0.4)], seed=822)
    glow = np.clip((1.0 - edgee * 4.5) * (0.65 + flick * 0.55), 0.0, 1.0)
    ember_base = _lerp_color((24, 18, 18), (255, 138, 34), glow)
    ember_emit = _lerp_color((16, 4, 2), (255, 198, 72), glow * glow)
    _save_rgb("world_forge_ember_albedo.png", ember_base)
    _save_rgb("world_forge_ember_emit.png", ember_emit)

    # Deep abyssal chasm floor with faint ghostly teal/indigo fissure veins
    ridge = _ridged_fbm([(4, 0.5), (10, 0.35), (22, 0.15)], seed=831)
    vein_c = np.clip((ridge - 0.80) * 5.0, 0.0, 1.0)
    chasm_base = _lerp_color((6, 8, 15), (22, 48, 62), vein_c)
    chasm_emit = _lerp_color((2, 4, 9), (42, 138, 152), vein_c * vein_c)
    _save_rgb("world_chasm_mist_albedo.png", chasm_base)
    _save_rgb("world_chasm_mist_emit.png", chasm_emit)


def build_void_sigil() -> None:
    """Supersampled 1024->512 razor-sharp circular runic floor medallion for Room 6."""
    SS = 1024
    grain = _fbm([(8, 0.5), (20, 0.3), (48, 0.2)], seed=901, size=SS)
    base = _lerp_color((20, 22, 32), (48, 50, 66), grain)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")
    emit = Image.new("RGB", (SS, SS), (0, 0, 0))
    d_col = ImageDraw.Draw(img)
    d_emit = ImageDraw.Draw(emit)

    cx, cy = SS // 2, SS // 2
    rune_stone = (96, 86, 114)
    glow_violet = (146, 88, 245)
    glow_teal = (36, 188, 198)

    for r, w, gc in [(476, 8, glow_violet), (436, 4, glow_teal), (336, 7, glow_violet), (212, 5, glow_teal), (116, 6, glow_violet)]:
        d_col.ellipse([cx - r, cy - r, cx + r, cy + r], outline=rune_stone, width=w + 10)
        d_emit.ellipse([cx - r, cy - r, cx + r, cy + r], outline=gc, width=w)

    for i in range(8):
        ang = i * math.tau / 8.0
        x1, y1 = cx + math.cos(ang) * 116, cy + math.sin(ang) * 116
        x2, y2 = cx + math.cos(ang) * 476, cy + math.sin(ang) * 476
        gc = glow_violet if i % 2 == 0 else glow_teal
        d_col.line([(x1, y1), (x2, y2)], fill=rune_stone, width=10)
        d_emit.line([(x1, y1), (x2, y2)], fill=gc, width=4)

    for rot in (0.0, math.pi / 4.0):
        pts = [(cx + math.cos(rot + i * math.tau / 4.0) * 336, cy + math.sin(rot + i * math.tau / 4.0) * 336) for i in range(4)]
        d_col.polygon(pts, outline=rune_stone, width=10)
        d_emit.polygon(pts, outline=glow_violet, width=4)

    for i in range(24):
        ang = i * math.tau / 24.0
        r0 = 356 if i % 3 == 0 else 368
        r1 = 420 if i % 2 == 0 else 404
        p0 = (cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
        p1 = (cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
        d_col.line([p0, p1], fill=(116, 106, 138), width=8)
        d_emit.line([p0, p1], fill=glow_teal if i % 2 else glow_violet, width=4)
        if i % 3 == 0:
            ma = ang + 0.08
            mp = (cx + math.cos(ma) * 388, cy + math.sin(ma) * 388)
            d_emit.ellipse([mp[0] - 8, mp[1] - 8, mp[0] + 8, mp[1] + 8], fill=(198, 168, 255))

    d_emit.ellipse([cx - 64, cy - 64, cx + 64, cy + 64], fill=(176, 132, 255))
    d_emit.ellipse([cx - 36, cy - 64, cx + 68, cy + 40], fill=(8, 7, 14))
    d_col.ellipse([cx - 38, cy - 64, cx + 68, cy + 40], fill=(14, 12, 22))

    emit_blur = emit.filter(ImageFilter.GaussianBlur(radius=9.0))
    emit_arr = np.clip(np.asarray(emit, dtype=np.float32) * 0.85 + np.asarray(emit_blur, dtype=np.float32) * 0.65, 0, 255).astype(np.uint8)
    img.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(OUT_DIR / "world_void_sigil_albedo.png")
    Image.fromarray(emit_arr, mode="RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(OUT_DIR / "world_void_sigil_emit.png")

    # Swirling runic portal veil texture (so gates look carved & mystical, never flat white!)
    py, px = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32) / SIZE
    dx, dy = (px - 0.5) * 2.0, (py - 0.5) * 2.0
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    swirl = np.sin(ang * 5.0 + rad * 12.0) * 0.5 + 0.5
    rings = np.sin(rad * 18.0) * 0.5 + 0.5
    mist = _fbm([(4, 0.6), (10, 0.4), (24, 0.2)], seed=942)
    pat = np.clip((swirl * 0.45 + rings * 0.25 + mist * 0.55) * (1.15 - rad * 0.45), 0.0, 1.0)
    gate_col = _lerp_color((10, 32, 42), (38, 178, 186), pat)
    gate_emit = _lerp_color((8, 42, 54), (58, 224, 218), pat * pat)
    _save_rgb("world_portal_rune_albedo.png", gate_col)
    _save_rgb("world_portal_rune_emit.png", gate_emit)


def build_carpet_and_banners() -> None:
    """Ornate worn crimson sanctuary rug, tattered linen banners & carved gothic relief stone."""
    coords = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    u, v = np.meshgrid(coords, coords)
    # Fine woven warp/weft fabric micro-bump
    weave = (np.sin(u * math.tau * 96.0) * 0.5 + 0.5) * 0.5 + (np.sin(v * math.tau * 96.0) * 0.5 + 0.5) * 0.5
    wear = _fbm([(5, 0.6), (14, 0.3), (32, 0.15)], seed=951)
    # Ornate nested gold border framing the rug (0..1 UV mapped!)
    dx = np.minimum(u, 1.0 - u)
    dy = np.minimum(v, 1.0 - v)
    edge = np.minimum(dx, dy)
    border_outer = ((edge > 0.05) & (edge < 0.095)).astype(np.float32)
    border_inner = ((edge > 0.12) & (edge < 0.142)).astype(np.float32)
    # Repeating diamond filigree along center runner
    du = np.abs(((u - 0.5) * 2.0))
    dv = np.abs(((v - 0.5) * 6.0) % 1.0 - 0.5) * 2.0
    diamond = np.clip(1.0 - np.abs((du * 1.15 + dv * 0.65) - 0.48) * 14.0, 0.0, 1.0) * (edge > 0.15)
    gold_mask = np.clip(border_outer + border_inner * 0.85 + diamond * 0.9, 0.0, 1.0) * (0.55 + wear * 0.45)

    crimson = _lerp_color((58, 12, 16), (118, 26, 28), np.clip(weave * 0.35 + wear * 0.65, 0.0, 1.0))
    # Darkened dirt/soot staining along worn center
    soot = np.clip((_fbm([(4, 0.7), (10, 0.3)], seed=955) - 0.52) * 2.2, 0.0, 1.0)
    crimson *= (1.0 - soot[..., None] * 0.42)
    gold = _lerp_color((118, 84, 34), (192, 146, 62), np.clip(weave * 0.4 + wear * 0.6, 0.0, 1.0))
    rug_alb = crimson * (1.0 - gold_mask[..., None]) + gold * gold_mask[..., None]
    rug_h = np.clip(weave * 0.45 + gold_mask * 0.38 - soot * 0.18, 0.0, 1.0)
    rug_r = np.clip(0.92 - gold_mask * 0.36 - weave * 0.06, 0.42, 0.98)

    _save_rgb("world_carpet_crimson_albedo.png", rug_alb)
    _save_gray("world_carpet_crimson_rough.png", rug_r)
    _save_rgb("world_carpet_crimson_normal.png", _height_to_normal(rug_h, strength=3.4))

    # Tattered dark-crimson & indigo heraldic banner cloth
    ban_img = Image.new("RGB", (SIZE, SIZE), (44, 16, 22))
    dr = ImageDraw.Draw(ban_img)
    dr.rectangle([28, 16, SIZE - 28, SIZE - 16], outline=(146, 112, 54), width=12)
    dr.polygon([(SIZE // 2, 110), (SIZE // 2 + 78, 220), (SIZE // 2, 330), (SIZE // 2 - 78, 220)], outline=(168, 128, 62), width=10)
    dr.ellipse([SIZE // 2 - 34, 186, SIZE // 2 + 34, 254], outline=(182, 140, 68), width=8)
    ban_arr = np.asarray(ban_img, dtype=np.float32) * (0.68 + weave[..., None] * 0.25 + wear[..., None] * 0.25)
    ban_arr *= (1.0 - soot[..., None] * 0.35)
    _save_rgb("world_banner_cloth_albedo.png", ban_arr)
    _save_gray("world_banner_cloth_rough.png", np.clip(0.90 - weave * 0.10, 0.65, 0.98))
    _save_rgb("world_banner_cloth_normal.png", _height_to_normal(weave * 0.6 + wear * 0.4, strength=2.8))

    # Deeply chiseled decorative gothic relief stone
    inside, _, sid = _brick_mask(rows=4, cols=6, mortar_x=0.025, mortar_y=0.032, seed=961, bevel=0.08, warp_amp=0.008)
    grain = _fbm([(12, 0.5), (28, 0.3), (64, 0.2)], seed=962)
    moss = np.clip((_fbm([(6, 0.7), (16, 0.3)], seed=965) - 0.56) * 3.0, 0.0, 1.0) * (1.0 - inside * 0.6)
    ch_band = (np.sin(v * math.tau * 4.0) > 0.65).astype(np.float32)
    c_alb = _lerp_color((42, 44, 52), (96, 94, 92), np.clip(sid * 0.4 + grain * 0.45 + ch_band * 0.25, 0.0, 1.0))
    c_alb = c_alb * (0.34 + 0.66 * inside[..., None])
    c_alb = c_alb * (1.0 - moss[..., None] * 0.72) + np.array([34, 62, 38])[None, None, :] * (moss[..., None] * 0.72)
    c_h = np.clip(inside * (0.62 + ch_band * 0.20 + grain * 0.18), 0.0, 1.0)
    _save_rgb("world_stone_carved_albedo.png", c_alb)
    _save_gray("world_stone_carved_rough.png", np.clip(0.80 - inside * 0.18 + moss * 0.16, 0.36, 0.96))
    _save_rgb("world_stone_carved_normal.png", _height_to_normal(c_h, strength=7.8))


def main() -> None:
    _ensure_dir()
    print(f"[world_textures] Generating PBR maps in {OUT_DIR} ...")
    build_flagstone()
    build_dungeon_stone()
    build_basalt_rock()
    build_mossy_stone()
    build_dark_timber()
    build_forged_iron()
    build_stone_trim()
    build_crystals_and_embers()
    build_void_sigil()
    build_carpet_and_banners()
    files = sorted(OUT_DIR.glob("world_*.png"))
    print(f"[world_textures] Generated {len(files)} PNG files.")


if __name__ == "__main__":
    main()
