"""Reusable Blender 5.3 PBR material, procedural texture, and mesh helpers.

Compatible with Blender 5.3.1 (no deprecated mat.use_nodes = True,
no mesh.use_auto_smooth, pure numpy seamless PBR textures packed into GLB).
Coordinate convention for Godot 4 glTF export (export_yup=True):
  Blender +X -> Godot +X (Right)
  Blender +Y -> Godot -Z (Forward)
  Blender +Z -> Godot +Y (Up)
"""

from __future__ import annotations

import math
import os
from typing import Callable, Iterable, Sequence

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector


# ---------------------------------------------------------------------------
# Color & math helpers
# ---------------------------------------------------------------------------

def srgb_to_linear_ch(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_to_linear(rgb: Sequence[float]) -> tuple[float, float, float, float]:
    return (
        srgb_to_linear_ch(rgb[0]),
        srgb_to_linear_ch(rgb[1]),
        srgb_to_linear_ch(rgb[2]),
        1.0 if len(rgb) < 4 else float(rgb[3]),
    )


def hex_to_srgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


def _clamp01(arr: np.ndarray) -> np.ndarray:
    return np.clip(arr, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Pure-numpy seamless periodic texture synthesis
# ---------------------------------------------------------------------------

def _periodic_value_noise(size: int, freq_x: int, freq_y: int, rng: np.random.Generator) -> np.ndarray:
    grid = rng.random((freq_y, freq_x), dtype=np.float32)
    ys = np.linspace(0.0, freq_y, size, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, freq_x, size, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    fy = ys - y0
    fx = xs - x0
    # Quintic smoothstep for artifact-free gradients
    sy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    y1 = (y0 + 1) % freq_y
    x1 = (x0 + 1) % freq_x
    v00 = grid[y0[:, None], x0[None, :]]
    v10 = grid[y0[:, None], x1[None, :]]
    v01 = grid[y1[:, None], x0[None, :]]
    v11 = grid[y1[:, None], x1[None, :]]
    a = v00 + (v10 - v00) * sx[None, :]
    b = v01 + (v11 - v01) * sx[None, :]
    return a + (b - a) * sy[:, None]


def _periodic_fbm(size: int, base_fx: int, base_fy: int, octaves: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    total = 0.0
    fx, fy = max(2, base_fx), max(2, base_fy)
    for _ in range(octaves):
        out += _periodic_value_noise(size, min(size, fx), min(size, fy), rng) * amp
        total += amp
        amp *= 0.5
        fx *= 2
        fy *= 2
    return out / max(total, 1e-6)


def _periodic_voronoi(size: int, cells: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (f1_dist, edge_dist = f2 - f1) tiled periodically."""
    rng = np.random.default_rng(seed)
    pts_y = rng.random((cells, cells), dtype=np.float32)
    pts_x = rng.random((cells, cells), dtype=np.float32)
    ys = np.linspace(0.0, cells, size, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, cells, size, endpoint=False, dtype=np.float32)
    gx = xs[None, :]
    gy = ys[:, None]
    cy = np.floor(gy).astype(np.int32)
    cx = np.floor(gx).astype(np.int32)
    f1 = np.full((size, size), 10.0, dtype=np.float32)
    f2 = np.full((size, size), 10.0, dtype=np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ny = (cy + dy) % cells
            nx = (cx + dx) % cells
            px = (cx + dx) + pts_x[ny, nx]
            py = (cy + dy) + pts_y[ny, nx]
            d = np.sqrt((gx - px) ** 2 + (gy - py) ** 2)
            mask1 = d < f1
            f2 = np.where(mask1, f1, np.minimum(f2, d))
            f1 = np.where(mask1, d, f1)
    return _clamp01(f1), _clamp01(f2 - f1)


def _height_to_normal(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """OpenGL (+Y up) tangent-space normal map in [0, 1] RGB."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    # Note image V increases upward in Blender, row 0 is bottom.
    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        nx * inv_len * 0.5 + 0.5,
        ny * inv_len * 0.5 + 0.5,
        nz * inv_len * 0.5 + 0.5,
    ], axis=-1)
    return _clamp01(rgb)


def _numpy_to_blender_image(name: str, rgb_01: np.ndarray, colorspace: str) -> bpy.types.Image:
    h, w, c = rgb_01.shape
    existing = bpy.data.images.get(name)
    if existing is not None:
        bpy.data.images.remove(existing)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=(c == 4), float_buffer=False)
    img.colorspace_settings.name = colorspace
    if c == 3:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[..., :3] = np.clip(rgb_01, 0.0, 1.0)
    else:
        rgba = np.clip(rgb_01, 0.0, 1.0).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def _tint_rgb(base_srgb: Sequence[float], accent_srgb: Sequence[float], mix_mask: np.ndarray) -> np.ndarray:
    b = np.array(base_srgb[:3], dtype=np.float32)[None, None, :]
    a = np.array(accent_srgb[:3], dtype=np.float32)[None, None, :]
    m = _clamp01(mix_mask)[..., None]
    return b * (1.0 - m) + a * m


def _synthesize_maps(
    kind: str,
    base_srgb: Sequence[float],
    accent_srgb: Sequence[float],
    size: int = 256,
    seed: int = 1,
    rough_range: tuple[float, float] = (0.55, 0.85),
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate (albedo_srgb, roughness_gray, normal_rgb) arrays in [0, 1]."""
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[:, None]
    macro = _periodic_fbm(size, 4, 4, 4, seed)
    fine = _periodic_fbm(size, 16, 16, 3, seed + 17)
    r_lo, r_hi = rough_range

    if kind == "cloth_weave":
        warp = 0.5 + 0.5 * np.sin(2.0 * math.pi * u * 36.0)
        weft = 0.5 + 0.5 * np.sin(2.0 * math.pi * v * 36.0)
        checker = ((np.floor(u * 36.0) + np.floor(v * 36.0)) % 2.0)
        weave = np.where(checker > 0.5, warp, weft) * 0.55 + (warp * weft) * 0.25
        folds = _periodic_fbm(size, 3, 6, 4, seed + 5)
        height = _clamp01(0.45 * weave + 0.35 * folds + 0.20 * fine)
        shade = 0.72 + 0.28 * folds - 0.14 * (1.0 - weave)
        albedo = _clamp01(_tint_rgb(base_srgb, accent_srgb, 0.28 * (1.0 - folds) + 0.18 * (1.0 - macro)) * shade[..., None])
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.65 * (1.0 - weave * 0.4) + 0.35 * macro)
        norm = _height_to_normal(height, strength=2.6)

    elif kind == "tattered_cloth":
        streaks = _periodic_fbm(size, 28, 3, 4, seed + 9)
        wear = _periodic_fbm(size, 6, 3, 4, seed + 31)
        warp = 0.5 + 0.5 * np.sin(2.0 * math.pi * u * 28.0 + wear * 1.4)
        weft = 0.5 + 0.5 * np.sin(2.0 * math.pi * v * 28.0)
        height = _clamp01(0.42 * streaks + 0.32 * warp * 0.5 + 0.26 * weft * 0.5)
        albedo = _clamp01(_tint_rgb(base_srgb, accent_srgb, _clamp01(0.55 * streaks + 0.45 * (1.0 - wear))))
        albedo *= (0.78 + 0.30 * wear)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.45 + 0.55 * streaks)
        norm = _height_to_normal(height, strength=3.4)

    elif kind == "leather":
        f1, edge = _periodic_voronoi(size, 18, seed + 3)
        creases = np.exp(-edge * 14.0)
        pebble = _clamp01(1.0 - f1 * 0.9)
        grain = _periodic_fbm(size, 5, 5, 4, seed + 13)
        height = _clamp01(0.48 * pebble - 0.25 * creases + 0.38 * grain)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.50 * creases + 0.45 * (1.0 - grain)))
        albedo *= (0.86 + 0.22 * pebble)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.35 + 0.55 * (1.0 - grain) + 0.25 * creases)
        norm = _height_to_normal(height, strength=3.2)

    elif kind == "hammered_metal":
        f1, edge = _periodic_voronoi(size, 11, seed + 7)
        dimple = _clamp01(f1 * 1.15)
        scratch = _periodic_fbm(size, 42, 4, 2, seed + 29)
        patina = _clamp01((1.0 - dimple) * 0.45 + (1.0 - macro) * 0.65 - 0.22)
        height = _clamp01(0.55 * dimple + 0.22 * scratch + 0.23 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, patina * 0.55)
        albedo *= (0.88 + 0.20 * (1.0 - edge) + 0.08 * (scratch - 0.5))[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.35 + 0.45 * patina + 0.20 * (1.0 - scratch))
        norm = _height_to_normal(height, strength=2.8)

    elif kind == "wood_grain":
        warp = _periodic_fbm(size, 3, 5, 4, seed + 11)
        rings = 0.5 + 0.5 * np.sin(2.0 * math.pi * (u * 7.0 + warp * 2.2))
        fibers = _periodic_fbm(size, 48, 3, 3, seed + 23)
        height = _clamp01(0.52 * rings + 0.30 * fibers + 0.18 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.58 * rings + 0.32 * (1.0 - fibers)))
        albedo *= (0.80 + 0.28 * macro)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.4 + 0.45 * (1.0 - rings) + 0.2 * (1.0 - fibers))
        norm = _height_to_normal(height, strength=3.0)

    elif kind == "stone_moss":
        f1, edge = _periodic_voronoi(size, 7, seed + 19)
        crack = np.exp(-edge * 22.0)
        pitting = _periodic_fbm(size, 14, 14, 4, seed + 41)
        moss_mask = _clamp01((macro - 0.52) * 3.1 + crack * 0.65)
        height = _clamp01(0.48 * pitting - 0.38 * crack + 0.22 * (1.0 - f1 * 0.4))
        albedo = _tint_rgb(base_srgb, accent_srgb, moss_mask * 0.78)
        albedo *= (0.72 + 0.36 * pitting - 0.35 * crack)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.48 + 0.35 * moss_mask + 0.25 * (1.0 - pitting))
        norm = _height_to_normal(height, strength=4.6)

    elif kind == "porcelain":
        _, edge = _periodic_voronoi(size, 6, seed + 37)
        crack = np.exp(-edge * 58.0)
        micro = _periodic_fbm(size, 8, 8, 3, seed + 15)
        height = _clamp01(0.86 - 0.58 * crack + 0.10 * micro)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(crack * 0.92 + (1.0 - macro) * 0.14))
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.20 + 0.70 * crack + 0.15 * (1.0 - micro))
        norm = _height_to_normal(height, strength=3.8)

    elif kind == "burlap":
        # Chunky cross-woven sackcloth
        tu = np.abs(np.sin(math.pi * u * 22.0))
        tv = np.abs(np.sin(math.pi * v * 22.0))
        checker = ((np.floor(u * 22.0) + np.floor(v * 22.0)) % 2.0)
        weave = np.where(checker > 0.5, tu, tv)
        gaps = 1.0 - np.maximum(tu, tv) * 0.85
        height = _clamp01(weave * 0.65 + fine * 0.25 + macro * 0.10 - gaps * 0.25)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(gaps * 0.55 + (1.0 - macro) * 0.35))
        albedo *= (0.76 + 0.32 * weave)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.65 + 0.30 * (1.0 - weave))
        norm = _height_to_normal(height, strength=4.2)

    elif kind == "bone_horn":
        striations = _periodic_fbm(size, 36, 4, 3, seed + 43)
        bands = 0.5 + 0.5 * np.sin(2.0 * math.pi * (v * 9.0 + macro * 0.8))
        height = _clamp01(0.45 * striations + 0.35 * bands + 0.20 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.35 * (1.0 - striations) + 0.45 * v))
        albedo *= (0.82 + 0.26 * bands)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.38 + 0.42 * (1.0 - bands) + 0.2 * striations)
        norm = _height_to_normal(height, strength=3.0)

    elif kind == "void_obsidian":
        swirl = _periodic_fbm(size, 4, 6, 5, seed + 61)
        ribbons = 0.5 + 0.5 * np.sin(2.0 * math.pi * (u * 5.0 + swirl * 2.1 + v * 2.0))
        veins = np.power(np.abs(np.sin(math.pi * (v * 6.0 + swirl * 2.8))), 6.0)
        height = _clamp01(0.48 * swirl + 0.32 * ribbons + 0.20 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.45 * ribbons + 0.50 * (1.0 - veins) * swirl))
        albedo *= (0.80 + 0.36 * ribbons)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.28 + 0.55 * (1.0 - ribbons))
        norm = _height_to_normal(height, strength=3.4)

    elif kind == "gold_coin":
        cu = (u - 0.5) * 2.0
        cv = (v - 0.5) * 2.0
        r = np.sqrt(cu * cu + cv * cv)
        ang = np.arctan2(cv, cu)
        # Embossed outer rim + 8-point star relief
        rim = np.exp(-((r - 0.84) / 0.065) ** 2)
        inner_ring = np.exp(-((r - 0.68) / 0.025) ** 2)
        star_r = 0.22 + 0.32 * (0.5 + 0.5 * np.cos(8.0 * ang)) ** 3.0
        star = _clamp01((star_r - r) * 18.0) * _clamp01((r - 0.08) * 12.0 + 0.6)
        radial_brush = 0.5 + 0.5 * np.sin(ang * 48.0 + fine * 1.5)
        height = _clamp01(0.25 + 0.45 * rim + 0.25 * inner_ring + 0.40 * star + 0.06 * radial_brush)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.45 * (1.0 - height) + 0.22 * (1.0 - macro)))
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.25 + 0.45 * (1.0 - star - rim) + 0.2 * radial_brush)
        norm = _height_to_normal(height, strength=5.0)

    elif kind == "portal_swirl":
        cu = (u - 0.5) * 2.0
        cv = (v - 0.5) * 2.0
        r = np.sqrt(cu * cu + cv * cv)
        ang = np.arctan2(cv, cu)
        swirl1 = 0.5 + 0.5 * np.sin(ang * 4.0 + r * 15.0 + macro * 2.8)
        swirl2 = 0.5 + 0.5 * np.cos(ang * 3.0 - r * 11.0 + fine * 2.0)
        arms = np.power(_clamp01(swirl1 * 0.65 + swirl2 * 0.55), 2.1)
        rune_ring = np.exp(-((r - 0.72) / 0.045) ** 2) * (0.35 + 0.65 * (np.sin(ang * 14.0) > 0.1).astype(np.float32))
        inner_ring = np.exp(-((r - 0.42) / 0.032) ** 2) * 0.75
        core = np.exp(-(r * 2.2) ** 2)
        deep_col = np.array([0.05, 0.08, 0.20], dtype=np.float32)[None, None, :]
        teal_col = np.array([0.12, 0.85, 0.82], dtype=np.float32)[None, None, :]
        violet_col = np.array([0.52, 0.22, 0.92], dtype=np.float32)[None, None, :]
        albedo = deep_col * (1.0 - arms[..., None] * 0.85) + teal_col * (arms * (1.0 - _clamp01(r * 0.9)))[..., None] * 0.9
        albedo += violet_col * (_clamp01(r * 0.95) * (0.45 + 0.55 * swirl1))[..., None] * 0.72
        albedo += np.array([0.35, 0.98, 0.95], dtype=np.float32)[None, None, :] * (rune_ring + inner_ring * 0.6)[..., None]
        albedo += np.array([0.82, 0.94, 1.0], dtype=np.float32)[None, None, :] * (core ** 2.2)[..., None] * 0.75
        edge_fade = _clamp01(1.0 - (r / 0.98) ** 5.0)
        albedo = _clamp01(albedo * (0.30 + 0.70 * edge_fade)[..., None])
        energy = _clamp01(arms + rune_ring + core)
        rough = np.full((size, size), 0.22, dtype=np.float32)
        norm = _height_to_normal(energy, strength=1.4)

    else:
        height = _clamp01(0.6 * macro + 0.4 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(macro))
        rough = r_lo + (r_hi - r_lo) * _clamp01(height)
        norm = _height_to_normal(height, strength=2.0)

    return _clamp01(albedo), _clamp01(rough), _clamp01(norm)


# ---------------------------------------------------------------------------
# Blender 5.3 Material Factory (cached per scene run)
# ---------------------------------------------------------------------------

def _init_principled_material(name: str) -> tuple[bpy.types.Material, bpy.types.Node, bpy.types.NodeTree]:
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing, None, None
    mat = bpy.data.materials.new(name=name)
    # Blender 5.3: mat.node_tree exists natively on new materials; do NOT touch deprecated use_nodes!
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (60, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, bsdf, nt


def make_pbr_mat(
    name: str,
    kind: str,
    base_srgb: Sequence[float] | str,
    accent_srgb: Sequence[float] | str | None = None,
    *,
    metallic: float = 0.0,
    rough_range: tuple[float, float] = (0.55, 0.85),
    coat: float = 0.0,
    sheen: float = 0.0,
    normal_strength: float = 0.9,
    emissive_srgb: Sequence[float] | str | None = None,
    emissive_strength: float = 0.0,
    emissive_from_albedo: bool = False,
    tex_size: int = 256,
    seed: int = 1,
    uv_scale: float = 1.0,
) -> bpy.types.Material:
    mat, bsdf, nt = _init_principled_material(name)
    if bsdf is None:
        return mat

    if isinstance(base_srgb, str):
        base_srgb = hex_to_srgb(base_srgb)
    if accent_srgb is None:
        accent_srgb = (
            max(0.02, base_srgb[0] * 0.58),
            max(0.02, base_srgb[1] * 0.58),
            max(0.02, base_srgb[2] * 0.62),
        )
    elif isinstance(accent_srgb, str):
        accent_srgb = hex_to_srgb(accent_srgb)

    # Guarantee no dielectric pure black so silhouettes catch mood lighting cleanly
    base_srgb = tuple(max(0.05 if metallic < 0.5 else 0.12, c) for c in base_srgb[:3])
    accent_srgb = tuple(max(0.04 if metallic < 0.5 else 0.08, c) for c in accent_srgb[:3])

    alb_arr, rgh_arr, nrm_arr = _synthesize_maps(
        kind, base_srgb, accent_srgb, size=tex_size, seed=seed, rough_range=rough_range
    )
    img_alb = _numpy_to_blender_image(f"T_{name}_BC", alb_arr, "sRGB")
    img_rgh = _numpy_to_blender_image(f"T_{name}_R", np.repeat(rgh_arr[..., None], 3, axis=-1), "Non-Color")
    img_nrm = _numpy_to_blender_image(f"T_{name}_N", nrm_arr, "Non-Color")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-780, 0)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-580, 0)
    mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    n_alb = nt.nodes.new("ShaderNodeTexImage")
    n_alb.image = img_alb
    n_alb.location = (-320, 260)
    nt.links.new(mapping.outputs["Vector"], n_alb.inputs["Vector"])
    nt.links.new(n_alb.outputs["Color"], bsdf.inputs["Base Color"])

    n_rgh = nt.nodes.new("ShaderNodeTexImage")
    n_rgh.image = img_rgh
    n_rgh.location = (-320, -20)
    nt.links.new(mapping.outputs["Vector"], n_rgh.inputs["Vector"])
    nt.links.new(n_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    n_nrm = nt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = img_nrm
    n_nrm.location = (-320, -320)
    nt.links.new(mapping.outputs["Vector"], n_nrm.inputs["Vector"])
    normal_map = nt.nodes.new("ShaderNodeNormalMap")
    normal_map.location = (-60, -320)
    normal_map.inputs["Strength"].default_value = normal_strength
    nt.links.new(n_nrm.outputs["Color"], normal_map.inputs["Color"])
    nt.links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = float(metallic)
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = float(coat)
        bsdf.inputs["Coat Roughness"].default_value = 0.22
    if sheen > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = float(sheen)
    if emissive_from_albedo:
        nt.links.new(n_alb.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = float(emissive_strength or 3.2)
    elif emissive_srgb is not None and emissive_strength > 0.0:
        if isinstance(emissive_srgb, str):
            emissive_srgb = hex_to_srgb(emissive_srgb)
        bsdf.inputs["Emission Color"].default_value = srgb_to_linear(emissive_srgb)
        bsdf.inputs["Emission Strength"].default_value = float(emissive_strength)

    return mat


def make_emissive_mat(
    name: str,
    color_srgb: Sequence[float] | str,
    strength: float = 4.5,
    roughness: float = 0.25,
) -> bpy.types.Material:
    mat, bsdf, _ = _init_principled_material(name)
    if bsdf is None:
        return mat
    if isinstance(color_srgb, str):
        color_srgb = hex_to_srgb(color_srgb)
    lin = srgb_to_linear(color_srgb)
    bsdf.inputs["Base Color"].default_value = lin
    bsdf.inputs["Roughness"].default_value = float(roughness)
    bsdf.inputs["Emission Color"].default_value = lin
    bsdf.inputs["Emission Strength"].default_value = float(strength)
    return mat


# ---------------------------------------------------------------------------
# Procedural BMesh Modeling Kit (clean UVs, multi-material, smooth shading)
# ---------------------------------------------------------------------------

class PartBuilder:
    """Accumulates sculpted multi-material geometry in a single BMesh with UVs."""

    def __init__(self, name: str, materials: Sequence[bpy.types.Material]):
        self.name = name
        self.materials = list(materials)
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")

    def _assign_uv_and_mat(self, faces: Iterable[bmesh.types.BMFace], mat_idx: int, smooth: bool = True):
        for f in faces:
            f.material_index = mat_idx
            f.smooth = smooth

    def _box_project_uv(self, faces: Iterable[bmesh.types.BMFace], scale: float = 1.6):
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * scale, co.y * scale
                elif ax >= ay:
                    u, v = co.y * scale, co.z * scale
                else:
                    u, v = co.x * scale, co.z * scale
                loop[self.uv_layer].uv = (u, v)

    def add_loft(
        self,
        rings: Sequence[Sequence[Vector]],
        mat_idx: int = 0,
        *,
        closed_ring: bool = True,
        cap_start: bool = True,
        cap_end: bool = True,
        smooth: bool = True,
        uv_scale: tuple[float, float] = (1.5, 1.5),
    ) -> list[bmesh.types.BMFace]:
        if len(rings) < 2:
            return []
        v_rings: list[list[bmesh.types.BMVert]] = [
            [self.bm.verts.new(Vector(p)) for p in ring] for ring in rings
        ]
        n_r = len(v_rings)
        n_s = len(v_rings[0])
        created: list[bmesh.types.BMFace] = []
        # Compute cumulative arc height for distortion-free V UVs
        v_acc = [0.0]
        for i in range(1, n_r):
            c0 = sum((p for p in rings[i - 1]), Vector()) / n_s
            c1 = sum((p for p in rings[i]), Vector()) / n_s
            v_acc.append(v_acc[-1] + (c1 - c0).length)
        total_v = max(v_acc[-1], 1e-4)
        for i in range(n_r - 1):
            r0, r1 = v_rings[i], v_rings[i + 1]
            v0 = v_acc[i] / total_v * uv_scale[1]
            v1 = v_acc[i + 1] / total_v * uv_scale[1]
            count = n_s if closed_ring else n_s - 1
            for j in range(count):
                jn = (j + 1) % n_s
                try:
                    f = self.bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                    f.material_index = mat_idx
                    f.smooth = smooth
                    u0 = (j / max(1, count)) * uv_scale[0]
                    u1 = ((j + 1) / max(1, count)) * uv_scale[0]
                    f.loops[0][self.uv_layer].uv = (u0, v0)
                    f.loops[1][self.uv_layer].uv = (u1, v0)
                    f.loops[2][self.uv_layer].uv = (u1, v1)
                    f.loops[3][self.uv_layer].uv = (u0, v1)
                    created.append(f)
                except ValueError:
                    pass
        if closed_ring and cap_start and n_s >= 3:
            try:
                f = self.bm.faces.new(list(reversed(v_rings[0])))
                f.material_index = mat_idx
                f.smooth = smooth
                for idx, loop in enumerate(f.loops):
                    ang = 2.0 * math.pi * idx / n_s
                    loop[self.uv_layer].uv = (0.5 + 0.45 * math.cos(ang), 0.5 + 0.45 * math.sin(ang))
                created.append(f)
            except ValueError:
                pass
        if closed_ring and cap_end and n_s >= 3:
            try:
                f = self.bm.faces.new(v_rings[-1])
                f.material_index = mat_idx
                f.smooth = smooth
                for idx, loop in enumerate(f.loops):
                    ang = 2.0 * math.pi * idx / n_s
                    loop[self.uv_layer].uv = (0.5 + 0.45 * math.cos(ang), 0.5 + 0.45 * math.sin(ang))
                created.append(f)
            except ValueError:
                pass
        return created

    def add_tube(
        self,
        points: Sequence[Sequence[float]],
        radii: Sequence[float] | Sequence[tuple[float, float]],
        mat_idx: int = 0,
        *,
        segments: int = 12,
        twist: float = 0.0,
        cap_start: bool = True,
        cap_end: bool = True,
        smooth: bool = True,
        uv_scale: tuple[float, float] = (1.5, 1.5),
    ) -> list[bmesh.types.BMFace]:
        pts = [Vector(p) for p in points]
        n = len(pts)
        rings: list[list[Vector]] = []
        up_ref = Vector((0.0, 1.0, 0.0))
        prev_u = None
        for i, p in enumerate(pts):
            if i == 0:
                tangent = (pts[1] - pts[0]).normalized()
            elif i == n - 1:
                tangent = (pts[-1] - pts[-2]).normalized()
            else:
                tangent = (pts[i + 1] - pts[i - 1]).normalized()
            if tangent.length < 1e-5:
                tangent = Vector((0.0, 0.0, 1.0))
            if prev_u is None:
                ref = up_ref if abs(tangent.dot(up_ref)) < 0.9 else Vector((1.0, 0.0, 0.0))
                u_ax = tangent.cross(ref).normalized()
            else:
                # Parallel transport frame prevents twisting glitches
                proj = prev_u - tangent * prev_u.dot(tangent)
                if proj.length < 1e-4:
                    ref = up_ref if abs(tangent.dot(up_ref)) < 0.9 else Vector((1.0, 0.0, 0.0))
                    u_ax = tangent.cross(ref).normalized()
                else:
                    u_ax = proj.normalized()
            v_ax = tangent.cross(u_ax).normalized()
            prev_u = u_ax
            rad = radii[i]
            rx, ry = (rad, rad) if isinstance(rad, (int, float)) else (rad[0], rad[1])
            ang_off = twist * (i / max(1, n - 1))
            ring = []
            for s in range(segments):
                a = 2.0 * math.pi * s / segments + ang_off
                ring.append(p + u_ax * (math.cos(a) * rx) + v_ax * (math.sin(a) * ry))
            rings.append(ring)
        return self.add_loft(rings, mat_idx, cap_start=cap_start, cap_end=cap_end, smooth=smooth, uv_scale=uv_scale)

    def add_tattered_shell(
        self,
        center_xy: tuple[float, float],
        z_bottom: float,
        z_top: float,
        radius_fn: Callable[[float, float], float],
        mat_idx: int = 0,
        *,
        segments: int = 24,
        rings: int = 7,
        thickness: float = 0.025,
        tatter_fn: Callable[[float], float] | None = None,
        offset_fn: Callable[[float], tuple[float, float]] | None = None,
        smooth: bool = True,
        uv_scale: tuple[float, float] = (2.0, 2.0),
    ):
        """Double-walled sculpted cloak/coat/hem with optional jagged tattered bottom."""
        cx, cy = center_xy
        outer_rings: list[list[Vector]] = []
        inner_rings: list[list[Vector]] = []
        for ir in range(rings):
            t = ir / (rings - 1)
            ox, oy = offset_fn(t) if offset_fn else (0.0, 0.0)
            o_ring = []
            i_ring = []
            for s in range(segments):
                ang = 2.0 * math.pi * s / segments
                drop = tatter_fn(ang) * (1.0 - t) ** 1.35 if tatter_fn else 0.0
                z = z_bottom + (z_top - z_bottom) * t - drop
                r_out = max(0.015, radius_fn(t, ang))
                r_in = max(0.008, r_out - thickness)
                o_ring.append(Vector((cx + ox + math.cos(ang) * r_out, cy + oy + math.sin(ang) * r_out, z)))
                i_ring.append(Vector((cx + ox + math.cos(ang) * r_in, cy + oy + math.sin(ang) * r_in, z)))
            outer_rings.append(o_ring)
            inner_rings.append(i_ring)
        # Build outer and inner shells directly with BMVerts so rims stitch watertight
        o_vrings = [[self.bm.verts.new(p) for p in r] for r in outer_rings]
        i_vrings = [[self.bm.verts.new(p) for p in r] for r in inner_rings]
        for v_rings, flip_w in ((o_vrings, False), (i_vrings, True)):
            for ir in range(rings - 1):
                r0, r1 = v_rings[ir], v_rings[ir + 1]
                v0 = ir / (rings - 1) * uv_scale[1]
                v1 = (ir + 1) / (rings - 1) * uv_scale[1]
                for s in range(segments):
                    sn = (s + 1) % segments
                    verts = (r0[s], r1[s], r1[sn], r0[sn]) if flip_w else (r0[s], r0[sn], r1[sn], r1[s])
                    try:
                        f = self.bm.faces.new(verts)
                        f.material_index = mat_idx
                        f.smooth = smooth
                        u0 = s / segments * uv_scale[0]
                        u1 = (s + 1) / segments * uv_scale[0]
                        uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)] if flip_w else [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                        for lp, uv in zip(f.loops, uvs):
                            lp[self.uv_layer].uv = uv
                    except ValueError:
                        pass
        for end_idx, flip in ((0, True), (-1, False)):
            r_o = o_vrings[end_idx]
            r_i = i_vrings[end_idx]
            for s in range(segments):
                sn = (s + 1) % segments
                verts = (r_o[s], r_i[s], r_i[sn], r_o[sn]) if flip else (r_o[s], r_o[sn], r_i[sn], r_i[s])
                try:
                    f = self.bm.faces.new(verts)
                    f.material_index = mat_idx
                    f.smooth = False
                    for loop in f.loops:
                        loop[self.uv_layer].uv = (s / segments, float(end_idx == -1))
                except ValueError:
                    pass

    def add_box(
        self,
        size: Sequence[float],
        center: Sequence[float] = (0.0, 0.0, 0.0),
        rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
        mat_idx: int = 0,
        *,
        bevel: float = 0.0,
        bevel_segments: int = 1,
        smooth: bool = False,
        uv_scale: float = 1.6,
    ):
        sx, sy, sz = size
        m = Matrix.Translation(Vector(center)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = res["verts"]
        vert_set = set(verts)
        edges = [e for e in self.bm.edges if e.verts[0] in vert_set and e.verts[1] in vert_set]
        if bevel > 0.0:
            b_res = bmesh.ops.bevel(
                self.bm,
                geom=edges,
                offset=bevel,
                offset_type="OFFSET",
                segments=bevel_segments,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
            vert_set.update(v for v in b_res["verts"] if isinstance(v, bmesh.types.BMVert))
        faces = [f for f in self.bm.faces if all(v in vert_set for v in f.verts)]
        self.bm.normal_update()
        self._assign_uv_and_mat(faces, mat_idx, smooth=smooth)
        self._box_project_uv(faces, scale=uv_scale)
        return faces

    def add_cylinder(
        self,
        radius1: float,
        radius2: float,
        depth: float,
        center: Sequence[float] = (0.0, 0.0, 0.0),
        rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
        mat_idx: int = 0,
        *,
        segments: int = 16,
        cap_ends: bool = True,
        bevel: float = 0.0,
        smooth: bool = True,
        uv_scale: float = 1.8,
    ):
        m = Matrix.Translation(Vector(center)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        res = bmesh.ops.create_cone(
            self.bm,
            cap_ends=cap_ends,
            cap_tris=False,
            segments=segments,
            radius1=radius1,
            radius2=radius2,
            depth=depth,
            matrix=m,
        )
        vert_set = set(res["verts"])
        if bevel > 0.0 and cap_ends:
            edges = [e for e in self.bm.edges if e.verts[0] in vert_set and e.verts[1] in vert_set and len(e.link_faces) == 2]
            rim_edges = [e for e in edges if e.calc_face_angle(0.0) > 0.65]
            if rim_edges:
                b_res = bmesh.ops.bevel(
                    self.bm, geom=rim_edges, offset=bevel, offset_type="OFFSET",
                    segments=1, profile=0.5, affect="EDGES", clamp_overlap=True,
                )
                vert_set.update(v for v in b_res["verts"] if isinstance(v, bmesh.types.BMVert))
        faces = [f for f in self.bm.faces if all(v in vert_set for v in f.verts)]
        self.bm.normal_update()
        self._assign_uv_and_mat(faces, mat_idx, smooth=smooth)
        self._box_project_uv(faces, scale=uv_scale)
        return faces

    def add_sphere(
        self,
        radius: float | Sequence[float],
        center: Sequence[float] = (0.0, 0.0, 0.0),
        rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
        mat_idx: int = 0,
        *,
        u_seg: int = 16,
        v_seg: int = 10,
        smooth: bool = True,
        uv_scale: float = 1.6,
    ):
        sx, sy, sz = (radius, radius, radius) if isinstance(radius, (int, float)) else radius
        m = Matrix.Translation(Vector(center)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=u_seg, v_segments=v_seg, radius=1.0, matrix=m)
        vert_set = set(res["verts"])
        faces = [f for f in self.bm.faces if all(v in vert_set for v in f.verts)]
        self.bm.normal_update()
        self._assign_uv_and_mat(faces, mat_idx, smooth=smooth)
        self._box_project_uv(faces, scale=uv_scale)
        return faces

    def add_torus(
        self,
        major_radius: float,
        minor_radius: float,
        center: Sequence[float] = (0.0, 0.0, 0.0),
        rot_euler: Sequence[float] = (0.0, 0.0, 0.0),
        mat_idx: int = 0,
        *,
        major_seg: int = 24,
        minor_seg: int = 10,
        arc: float = 2.0 * math.pi,
        smooth: bool = True,
    ):
        m = Matrix.Translation(Vector(center)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        closed = abs(arc - 2.0 * math.pi) < 1e-3
        steps = major_seg if closed else major_seg + 1
        rings = []
        for i in range(steps):
            theta = arc * i / major_seg
            ct, st = math.cos(theta), math.sin(theta)
            ring = []
            for j in range(minor_seg):
                phi = 2.0 * math.pi * j / minor_seg
                r = major_radius + minor_radius * math.cos(phi)
                local = Vector((r * ct, r * st, minor_radius * math.sin(phi)))
                ring.append(m @ local)
            rings.append(ring)
        if closed:
            rings.append(rings[0])
        return self.add_loft(rings, mat_idx, cap_start=not closed, cap_end=not closed, smooth=smooth)

    def add_crystal(
        self,
        base: Sequence[float],
        direction: Sequence[float],
        length: float,
        radius: float,
        mat_idx: int = 0,
        *,
        sides: int = 6,
    ):
        d = Vector(direction).normalized()
        b = Vector(base)
        ref = Vector((0.0, 1.0, 0.0)) if abs(d.y) < 0.85 else Vector((1.0, 0.0, 0.0))
        u = d.cross(ref).normalized()
        v = d.cross(u).normalized()
        rings = []
        for frac, rad_mul in ((0.0, 0.88), (0.68, 1.02), (1.0, 0.06)):
            c = b + d * (length * frac)
            ring = []
            for s in range(sides):
                a = 2.0 * math.pi * s / sides + (0.2 if s % 2 else 0.0)
                r = radius * rad_mul * (0.88 + 0.22 * (s % 2))
                ring.append(c + u * (math.cos(a) * r) + v * (math.sin(a) * r))
            rings.append(ring)
        return self.add_loft(rings, mat_idx, cap_start=True, cap_end=True, smooth=False)

    def add_gear(
        self,
        center: Sequence[float],
        rot_euler: Sequence[float],
        outer_r: float,
        inner_r: float,
        thickness: float,
        teeth: int,
        mat_idx: int = 0,
    ):
        self.add_cylinder(inner_r, inner_r, thickness, center, rot_euler, mat_idx, segments=max(12, teeth * 2), smooth=False)
        m = Matrix.Translation(Vector(center)) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
        tooth_len = (outer_r - inner_r) * 1.15
        tooth_w = 2.0 * math.pi * inner_r / teeth * 0.44
        for t in range(teeth):
            ang = 2.0 * math.pi * t / teeth
            tc = m @ Vector((math.cos(ang) * (inner_r + tooth_len * 0.42), math.sin(ang) * (inner_r + tooth_len * 0.42), 0.0))
            rot_m = (Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Rotation(ang, 4, "Z")).to_euler("XYZ")
            self.add_box((tooth_len, tooth_w, thickness * 0.92), tc, rot_m, mat_idx, bevel=0.004, smooth=False)

    def build_object(self, pivot: Sequence[float] = (0.0, 0.0, 0.0), parent: bpy.types.Object | None = None) -> bpy.types.Object:
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        # Shift vertices into local space relative to pivot so object origin sits cleanly at pivot
        pv = Vector(pivot)
        if pv.length > 1e-6:
            bmesh.ops.translate(self.bm, vec=-pv, verts=self.bm.verts)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.materials:
            mesh.materials.append(mat)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
            obj.location = pv - _world_loc(parent)
        else:
            obj.location = pv
        return obj


# ---------------------------------------------------------------------------
# Scene & Export Helpers
# ---------------------------------------------------------------------------

def _world_loc(obj: bpy.types.Object) -> Vector:
    acc = Vector((0.0, 0.0, 0.0))
    cur = obj
    while cur is not None:
        acc += cur.location
        cur = cur.parent
    return acc


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_empty(name: str, location: Sequence[float] = (0.0, 0.0, 0.0), parent: bpy.types.Object | None = None) -> bpy.types.Object:
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "ARROWS"
    emp.empty_display_size = 0.12
    bpy.context.scene.collection.objects.link(emp)
    if parent is not None:
        emp.parent = parent
        emp.location = Vector(location) - _world_loc(parent)
    else:
        emp.location = Vector(location)
    return emp


def _collect_hierarchy(root: bpy.types.Object) -> list[bpy.types.Object]:
    out = [root]
    for child in root.children:
        out.extend(_collect_hierarchy(child))
    return out


def export_godot_glb(out_path: str, root: bpy.types.Object):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    objs = _collect_hierarchy(root)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_extras=True,
    )
    print(f"[GLB] Exported {out_path} ({os.path.getsize(out_path):,} bytes, {len(objs)} nodes)")


def asset_bounds_world(root: bpy.types.Object) -> tuple[Vector, Vector, int]:
    """Compute world-space AABB (min, max) and total triangle count of hierarchy."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    tris = 0
    for obj in _collect_hierarchy(root):
        if obj.type != "MESH" or not obj.data.polygons:
            continue
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            lo.x, lo.y, lo.z = min(lo.x, wc.x), min(lo.y, wc.y), min(lo.z, wc.z)
            hi.x, hi.y, hi.z = max(hi.x, wc.x), max(hi.y, wc.y), max(hi.z, wc.z)
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        ev.to_mesh_clear()
    return lo, hi, tris
