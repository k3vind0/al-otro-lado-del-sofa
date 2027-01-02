"""Build all 12 high-detail stylized-realistic PBR dungeon props in Blender 5.3.

Outputs embedded-texture .glb files into assets/models/props/ (Godot Y-up, grounded at Y=0.0):
  1. prop_cofre.glb             (Ornate iron-banded oak chest, rear-hinged Lid, brass lock, gold glow)
  2. prop_moneda.glb            (Embossed beveled gold sovereign coin with 3D raised rune star)
  3. prop_portal.glb            (Gothic stone arch, glowing rune channels, twin braziers, 0..1 PortalVortex)
  4. prop_maniqui.glb           (Stitched burlap dummy, straw tufts, iron rings, braced timber stand)
  5. prop_portcullis.glb        (4.6m x 3.8m spiked wrought-iron gate + glowing crimson runic lock)
  6. prop_barril_brasa.glb      (Explosive ember barrel: bowed staves, riveted hoops, magma cracks)
  7. prop_caja_madera.glb       (Slatted supply crate: Z-braces, iron L-brackets, brass nails)
  8. prop_resonador_cristal.glb (Octagonal rune pedestal, turquoise crystal spire, floating brass rings)
  9. prop_estatua_eco.glb       (Weathered hooded stone statue holding glowing ember chalice)
 10. prop_mesa_mercader.glb     (Merchant table: crimson cloth, potions, scrolls, scales, lantern)
 11. prop_plataforma_ruina.glb  (3.2m x 3.2m x 0.55m stepped mossy dais + -convcolonly colliders)
 12. prop_detalles_suelo.glb    (4 separate child nodes: Rubble, Mushrooms, Chain, Urns)

Blender 5.3 compliant: NEVER uses deprecated mat.use_nodes = True or mesh.use_auto_smooth.
Run:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python blender/build_props_kit.py
  Add `-- --preview <path.png>` to also render an EEVEE studio contact sheet.
  Add `-- --only prop_cofre prop_portcullis` to rebuild a subset.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path
from typing import Sequence

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
OUT_DIR = PROJECT_ROOT / "assets" / "models" / "props"
DEFAULT_PREVIEW = (
    Path(r"C:\Users\LENOVO\.gemini\antigravity\brain\ca2fd714-71b8-41c4-94b0-e8220ba0ea6a")
    / "preview_props_kit.png"
)

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pbr_craft import (
    PartBuilder,
    _clamp01,
    _height_to_normal,
    _init_principled_material,
    _numpy_to_blender_image,
    _periodic_fbm,
    _periodic_voronoi,
    _tint_rgb,
    asset_bounds_world,
    clear_scene,
    export_godot_glb,
    hex_to_srgb,
    make_emissive_mat,
    make_empty,
    srgb_to_linear,
)


# ---------------------------------------------------------------------------
# Extended 4-Map PBR Texture Synthesis (Albedo + Roughness + Normal + Emission)
# ---------------------------------------------------------------------------

def _synth_prop_maps(
    kind: str,
    base_srgb: Sequence[float],
    accent_srgb: Sequence[float],
    *,
    emissive_srgb: Sequence[float] | None = None,
    size: int = 512,
    seed: int = 1,
    rough_range: tuple[float, float] = (0.45, 0.85),
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]:
    """Return (albedo_srgb, roughness_gray, normal_rgb, emission_srgb_or_None)."""
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[:, None]
    macro = _periodic_fbm(size, 4, 4, 4, seed)
    mid = _periodic_fbm(size, 9, 9, 4, seed + 13)
    fine = _periodic_fbm(size, 24, 24, 3, seed + 29)
    r_lo, r_hi = rough_range
    em_arr: np.ndarray | None = None
    em_col = np.array(emissive_srgb[:3], dtype=np.float32)[None, None, :] if emissive_srgb else None

    if kind == "oak_planks":
        n_planks = 5.0
        pv = (v * n_planks) % 1.0
        pid = np.floor(v * n_planks)
        seam = np.exp(-(np.minimum(pv, 1.0 - pv) / 0.032) ** 2)
        warp = _periodic_fbm(size, 3, 6, 4, seed + 7)
        grain = 0.5 + 0.5 * np.sin(2.0 * math.pi * (pv * 4.5 + warp * 1.9 + pid * 0.37))
        fibers = _periodic_fbm(size, 56, 3, 3, seed + 19)
        plank_var = 0.82 + 0.24 * np.sin(pid * 2.13 + seed) * 0.5 + 0.14 * macro
        height = _clamp01(0.55 * grain + 0.25 * fibers + 0.20 * fine - 0.52 * seam)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.45 * (1.0 - grain) + 0.55 * seam + 0.25 * (1.0 - fibers)))
        albedo *= _clamp01(plank_var * (1.0 - 0.42 * seam))[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.38 + 0.36 * (1.0 - grain) + 0.26 * seam)
        norm = _height_to_normal(height, strength=4.2)

    elif kind == "charred_magma_wood":
        # Dark scorched staves laced with razor-sharp glowing molten volcanic fissures!
        n_staves = 6.0
        pu = (u * n_staves) % 1.0
        seam = np.exp(-(np.minimum(pu, 1.0 - pu) / 0.032) ** 2)
        _, edge = _periodic_voronoi(size, 5, seed + 11)
        crack = np.exp(-((edge / (0.028 + 0.024 * macro)) ** 1.9))
        lava_mask = _clamp01(crack * (0.40 + 0.85 * mid) + seam * 0.42 * np.power(macro, 1.4))
        lava_mask = np.power(lava_mask, 1.85)
        fibers = _periodic_fbm(size, 42, 4, 3, seed + 31)
        height = _clamp01(0.68 + 0.22 * fibers + 0.10 * fine - 0.72 * crack - 0.50 * seam)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.55 * (1.0 - fibers) + 0.45 * (1.0 - macro)))
        lava_col = np.array([1.0, 0.28, 0.03], dtype=np.float32)[None, None, :]
        hot_col = np.array([1.0, 0.78, 0.18], dtype=np.float32)[None, None, :]
        albedo = albedo * (1.0 - lava_mask[..., None] * 0.88) + lava_col * (lava_mask[..., None] * 0.92)
        core = np.power(lava_mask, 2.2)
        albedo = _clamp01(albedo + hot_col * core[..., None] * 0.75)
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.62 + 0.30 * (1.0 - fibers) - 0.48 * lava_mask)
        norm = _height_to_normal(height, strength=5.4)
        em_arr = _clamp01(lava_col * (lava_mask[..., None] * 0.95) + hot_col * (core[..., None] * 1.1))

    elif kind == "wrought_iron":
        f1, edge = _periodic_voronoi(size, 13, seed + 5)
        pit = _clamp01(f1 * 1.25)
        rust = _clamp01((macro - 0.56) * 2.8 + (1.0 - pit) * 0.28)
        scratch = _periodic_fbm(size, 48, 4, 2, seed + 37)
        height = _clamp01(0.48 * pit + 0.24 * scratch + 0.28 * fine - 0.18 * np.exp(-edge * 18.0))
        albedo = _tint_rgb(base_srgb, accent_srgb, rust * 0.65)
        albedo *= (0.85 + 0.18 * (1.0 - edge * 0.5) + 0.10 * (scratch - 0.5))[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.28 + 0.48 * rust + 0.24 * (1.0 - scratch))
        norm = _height_to_normal(height, strength=3.4)

    elif kind == "tarnished_brass":
        f1, edge = _periodic_voronoi(size, 10, seed + 17)
        dimple = _clamp01(f1 * 1.05)
        tarnish = _clamp01((0.52 - macro) * 2.2 + (1.0 - dimple) * 0.35)
        brush = _periodic_fbm(size, 64, 5, 2, seed + 41)
        height = _clamp01(0.50 * dimple + 0.26 * brush + 0.24 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, tarnish * 0.52)
        albedo *= (0.90 + 0.16 * (brush - 0.5) + 0.12 * dimple)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.22 + 0.55 * tarnish + 0.22 * (1.0 - brush))
        norm = _height_to_normal(height, strength=2.4)

    elif kind == "carved_stone_moss":
        f1, edge = _periodic_voronoi(size, 8, seed + 23)
        crack = np.exp(-edge * 26.0)
        chisel = _periodic_fbm(size, 18, 10, 4, seed + 43)
        moss = _clamp01((macro - 0.53) * 3.2 + crack * 0.72)
        height = _clamp01(0.46 * chisel + 0.24 * fine + 0.18 * (1.0 - f1 * 0.45) - 0.44 * crack)
        albedo = _tint_rgb(base_srgb, accent_srgb, moss * 0.76)
        albedo *= (0.74 + 0.34 * chisel - 0.36 * crack)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.46 + 0.34 * moss + 0.26 * (1.0 - chisel))
        norm = _height_to_normal(height, strength=5.2)

    elif kind == "rune_stone":
        # Carved ashlar stone with glowing incised geometric rune channels
        f1, edge = _periodic_voronoi(size, 7, seed + 27)
        crack = np.exp(-edge * 28.0)
        chisel = _periodic_fbm(size, 16, 16, 4, seed + 51)
        band_v = np.exp(-((np.abs(v - 0.5) - 0.22) / 0.022) ** 2)
        # Stepped diamond glyph repeats along U
        gu = ((u * 4.0) % 1.0) - 0.5
        gv = v - 0.5
        diamond = np.exp(-((np.abs(gu) * 1.65 + np.abs(gv) * 1.65 - 0.26) / 0.024) ** 2)
        stem = np.exp(-(gu / 0.022) ** 2) * (np.abs(gv) < 0.28).astype(np.float32)
        ticks = np.exp(-((np.abs(gv) - 0.14) / 0.018) ** 2) * (np.abs(gu) < 0.18).astype(np.float32)
        rune = _clamp01(np.maximum(np.maximum(band_v * 0.85, diamond), np.maximum(stem * 0.9, ticks * 0.8)))
        height = _clamp01(0.55 * chisel + 0.18 * fine - 0.36 * crack - 0.58 * rune)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.32 * (1.0 - macro) + crack * 0.5))
        albedo *= (0.76 + 0.30 * chisel - 0.30 * crack)[..., None]
        if em_col is not None:
            albedo = albedo * (1.0 - rune[..., None] * 0.7) + em_col * (rune[..., None] * 0.95)
            em_arr = _clamp01(em_col * rune[..., None])
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.55 + 0.28 * (1.0 - chisel) - 0.38 * rune)
        norm = _height_to_normal(height, strength=5.0)

    elif kind == "rune_medallion":
        # Circular crimson forged-iron lock medallion with concentric glowing runes
        cu = (u - 0.5) * 2.0
        cv = (v - 0.5) * 2.0
        r = np.sqrt(cu * cu + cv * cv)
        ang = np.arctan2(cv, cu)
        ring_outer = np.exp(-((r - 0.78) / 0.045) ** 2)
        ring_inner = np.exp(-((r - 0.50) / 0.036) ** 2)
        spokes = np.power(np.abs(np.cos(ang * 4.0)), 14.0) * (r > 0.22) * (r < 0.80)
        glyphs = (np.sin(ang * 12.0) > 0.25).astype(np.float32) * np.exp(-((r - 0.64) / 0.055) ** 2)
        eye = np.exp(-((np.abs(cu) * 1.45 + np.abs(cv) * 0.95) / 0.26) ** 2)
        rune = _clamp01(np.maximum(np.maximum(ring_outer, ring_inner * 0.9), np.maximum(np.maximum(spokes * 0.75, glyphs * 0.95), eye)))
        height = _clamp01(0.52 + 0.20 * macro + 0.14 * fine - 0.42 * rune)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.45 * (1.0 - macro)))
        if em_col is not None:
            albedo = albedo * (1.0 - rune[..., None] * 0.75) + em_col * rune[..., None]
            em_arr = _clamp01(em_col * rune[..., None])
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.50 - 0.30 * rune + 0.25 * (1.0 - fine))
        norm = _height_to_normal(height, strength=4.6)

    elif kind == "gold_sovereign":
        cu = (u - 0.5) * 2.0
        cv = (v - 0.5) * 2.0
        r = np.sqrt(cu * cu + cv * cv)
        ang = np.arctan2(cv, cu)
        rim = np.exp(-((r - 0.87) / 0.055) ** 2)
        beads = np.exp(-((r - 0.76) / 0.032) ** 2) * (0.45 + 0.55 * np.cos(ang * 24.0))
        inner_ring = np.exp(-((r - 0.62) / 0.025) ** 2)
        star_r = 0.18 + 0.34 * np.power(0.5 + 0.5 * np.cos(8.0 * ang), 3.0)
        star = _clamp01((star_r - r) * 20.0)
        core_dot = np.exp(-(r / 0.11) ** 2)
        brush = 0.5 + 0.5 * np.sin(ang * 56.0 + fine * 1.4)
        relief = _clamp01(0.22 + 0.48 * rim + 0.24 * beads + 0.22 * inner_ring + 0.42 * star + 0.16 * core_dot + 0.04 * brush)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.55 * (1.0 - relief) + 0.18 * (1.0 - macro)))
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.18 + 0.55 * (1.0 - star - rim - beads * 0.5) + 0.16 * brush)
        norm = _height_to_normal(relief, strength=5.6)
        if em_col is not None:
            glow_mask = _clamp01(inner_ring * 0.6 + core_dot * 0.9 + star * 0.25)
            em_arr = _clamp01(em_col * glow_mask[..., None])

    elif kind == "portal_vortex":
        # Rich swirling teal + indigo + arcane violet galaxy vortex with rune ring
        cu = (u - 0.5) * 2.0
        cv = (v - 0.5) * 2.0
        r = np.sqrt(cu * cu + cv * cv)
        ang = np.arctan2(cv, cu)
        s1 = 0.5 + 0.5 * np.sin(ang * 4.0 + r * 16.0 + macro * 3.0)
        s2 = 0.5 + 0.5 * np.cos(ang * 3.0 - r * 12.0 + mid * 2.2)
        arms = np.power(_clamp01(s1 * 0.62 + s2 * 0.58), 2.0)
        rune_ring = np.exp(-((r - 0.74) / 0.042) ** 2) * (0.30 + 0.70 * (np.sin(ang * 16.0) > 0.05).astype(np.float32))
        mid_ring = np.exp(-((r - 0.48) / 0.028) ** 2) * 0.80
        core = np.exp(-(r * 2.35) ** 2)
        deep = np.array([0.04, 0.07, 0.20], dtype=np.float32)[None, None, :]
        teal = np.array([0.12, 0.92, 0.88], dtype=np.float32)[None, None, :]
        violet = np.array([0.56, 0.22, 0.96], dtype=np.float32)[None, None, :]
        white = np.array([0.85, 0.97, 1.0], dtype=np.float32)[None, None, :]
        albedo = deep * (1.0 - arms[..., None] * 0.8) + teal * (arms * (1.0 - _clamp01(r * 0.82)))[..., None] * 0.95
        albedo += violet * (_clamp01(r * 0.92) * (0.45 + 0.55 * s1))[..., None] * 0.78
        albedo += teal * (rune_ring + mid_ring * 0.65)[..., None] * 0.9
        albedo += white * np.power(core, 2.0)[..., None] * 0.85
        edge_fade = _clamp01(1.0 - np.power(np.clip(r / 0.99, 0.0, 1.0), 4.8))
        albedo = _clamp01(albedo * (0.28 + 0.72 * edge_fade)[..., None])
        em_arr = _clamp01(albedo * (0.78 + 0.55 * (rune_ring + core))[..., None])
        energy = _clamp01(arms + rune_ring + core)
        rough = np.full((size, size), 0.22, dtype=np.float32)
        norm = _height_to_normal(energy, strength=1.8)

    elif kind == "storm_crystal":
        # Faceted translucent-feel turquoise storm crystal with internal energy veins
        veins = np.power(np.abs(np.sin(2.0 * math.pi * (u * 3.0 + macro * 1.6 + v * 2.0))), 8.0)
        striations = 0.5 + 0.5 * np.sin(2.0 * math.pi * (v * 18.0 + fine * 1.2))
        grad = _clamp01(0.35 + 0.65 * v)
        height = _clamp01(0.50 + 0.25 * veins + 0.14 * striations + 0.11 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.55 * grad + 0.45 * veins))
        albedo *= (0.82 + 0.24 * mid)[..., None]
        if em_col is not None:
            glow = _clamp01(0.32 + 0.45 * grad + 0.55 * veins)
            em_arr = _clamp01(em_col * glow[..., None])
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.15 + 0.55 * (1.0 - grad) + 0.25 * (1.0 - striations))
        norm = _height_to_normal(height, strength=2.6)

    elif kind == "crimson_damask":
        # Woven merchant cloth with gold trim stripes near top & bottom borders
        warp = 0.5 + 0.5 * np.sin(2.0 * math.pi * u * 44.0)
        weft = 0.5 + 0.5 * np.sin(2.0 * math.pi * v * 44.0)
        weave = warp * 0.5 + weft * 0.5
        du = ((u * 5.0) % 1.0) - 0.5
        dv = ((v * 5.0) % 1.0) - 0.5
        motif = np.exp(-((np.abs(du) + np.abs(dv) - 0.24) / 0.04) ** 2)
        border = np.exp(-((np.minimum(v, 1.0 - v) - 0.08) / 0.025) ** 2)
        border2 = np.exp(-((np.minimum(v, 1.0 - v) - 0.14) / 0.012) ** 2)
        gold_mask = _clamp01(border + border2 * 0.8 + motif * 0.28)
        height = _clamp01(0.42 * weave + 0.30 * gold_mask + 0.28 * mid)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.35 * (1.0 - macro) + 0.18 * (1.0 - weave)))
        gold_col = np.array([0.86, 0.67, 0.24], dtype=np.float32)[None, None, :]
        albedo = albedo * (1.0 - gold_mask[..., None] * 0.88) + gold_col * (gold_mask[..., None] * 0.92)
        albedo *= (0.80 + 0.24 * macro)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.75 - 0.48 * gold_mask + 0.18 * (1.0 - weave))
        norm = _height_to_normal(height, strength=3.4)

    elif kind == "dais_inlay":
        # Radial compass stone slab inlay for top of jumpable ruin dais
        cu = (u - 0.5) * 2.0
        cv = (v - 0.5) * 2.0
        r = np.sqrt(cu * cu + cv * cv)
        ang = np.arctan2(cv, cu)
        ring1 = np.exp(-((r - 0.72) / 0.032) ** 2)
        ring2 = np.exp(-((r - 0.46) / 0.024) ** 2)
        rays = np.power(np.abs(np.cos(ang * 4.0)), 22.0) * (r < 0.74).astype(np.float32) * (r > 0.12).astype(np.float32)
        inlay = _clamp01(np.maximum(np.maximum(ring1, ring2 * 0.85), rays * 0.9))
        f1, edge = _periodic_voronoi(size, 9, seed + 19)
        crack = np.exp(-edge * 26.0)
        moss = _clamp01((macro - 0.56) * 2.9 + crack * 0.55) * _clamp01(r - 0.35)
        height = _clamp01(0.55 * mid + 0.18 * fine - 0.38 * crack - 0.35 * inlay)
        albedo = _tint_rgb(base_srgb, accent_srgb, moss * 0.75)
        albedo *= (0.76 + 0.30 * mid - 0.32 * crack)[..., None]
        inlay_col = np.array([0.72, 0.58, 0.30], dtype=np.float32)[None, None, :]
        albedo = albedo * (1.0 - inlay[..., None] * 0.65) + inlay_col * (inlay[..., None] * 0.65)
        if em_col is not None:
            em_arr = _clamp01(em_col * (inlay * (0.4 + 0.6 * mid))[..., None])
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.52 + 0.32 * moss - 0.25 * inlay)
        norm = _height_to_normal(height, strength=4.8)

    elif kind == "biolum_cap":
        # Glowing spotted mushroom cap
        f1, _ = _periodic_voronoi(size, 9, seed + 61)
        spots = np.exp(-((f1 / 0.19) ** 2.6))
        gills = 0.5 + 0.5 * np.sin(2.0 * math.pi * u * 18.0)
        height = _clamp01(0.55 + 0.28 * spots + 0.17 * gills * 0.4)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(spots * 0.85 + 0.20 * macro))
        if em_col is not None:
            glow = _clamp01(0.35 + 0.65 * spots)
            em_arr = _clamp01(em_col * glow[..., None])
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.30 + 0.50 * (1.0 - spots))
        norm = _height_to_normal(height, strength=3.0)

    elif kind == "terracotta":
        # Ancient banded clay amphora with soot darkening
        bands = np.exp(-((np.abs(v - 0.52) - 0.08) / 0.022) ** 2) + np.exp(-((np.abs(v - 0.52) - 0.16) / 0.015) ** 2) * 0.7
        bands = _clamp01(bands)
        _, edge = _periodic_voronoi(size, 6, seed + 33)
        crack = np.exp(-edge * 34.0) * (macro > 0.46).astype(np.float32)
        height = _clamp01(0.58 + 0.20 * mid + 0.14 * fine + 0.10 * bands - 0.52 * crack)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(0.45 * bands + 0.42 * (1.0 - macro)))
        albedo *= (0.78 + 0.26 * mid - 0.40 * crack)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.55 + 0.30 * (1.0 - bands) + 0.25 * crack)
        norm = _height_to_normal(height, strength=4.0)

    elif kind == "burlap_stitched":
        tu = np.abs(np.sin(math.pi * u * 26.0))
        tv = np.abs(np.sin(math.pi * v * 26.0))
        checker = ((np.floor(u * 26.0) + np.floor(v * 26.0)) % 2.0)
        weave = np.where(checker > 0.5, tu, tv)
        gaps = 1.0 - np.maximum(tu, tv) * 0.85
        height = _clamp01(weave * 0.62 + fine * 0.24 + macro * 0.14 - gaps * 0.24)
        albedo = _tint_rgb(base_srgb, accent_srgb, _clamp01(gaps * 0.50 + (1.0 - macro) * 0.38))
        albedo *= (0.76 + 0.30 * weave)[..., None]
        rough = r_lo + (r_hi - r_lo) * _clamp01(0.68 + 0.28 * (1.0 - weave))
        norm = _height_to_normal(height, strength=4.5)

    else:
        height = _clamp01(0.55 * macro + 0.25 * mid + 0.20 * fine)
        albedo = _tint_rgb(base_srgb, accent_srgb, macro)
        rough = r_lo + (r_hi - r_lo) * height
        norm = _height_to_normal(height, strength=2.6)

    return _clamp01(albedo), _clamp01(rough), _clamp01(norm), em_arr


def make_prop_mat(
    name: str,
    kind: str,
    base_srgb: str | Sequence[float],
    accent_srgb: str | Sequence[float] | None = None,
    *,
    metallic: float = 0.0,
    rough_range: tuple[float, float] = (0.45, 0.85),
    coat: float = 0.0,
    sheen: float = 0.0,
    normal_strength: float = 1.0,
    emissive_srgb: str | Sequence[float] | None = None,
    emissive_strength: float = 0.0,
    tex_size: int = 512,
    seed: int = 1,
    uv_scale: float = 1.0,
    double_sided: bool = False,
) -> bpy.types.Material:
    mat, bsdf, nt = _init_principled_material(name)
    if bsdf is None:
        return mat

    if isinstance(base_srgb, str):
        base_srgb = hex_to_srgb(base_srgb)
    if accent_srgb is None:
        accent_srgb = tuple(max(0.03, c * 0.56) for c in base_srgb[:3])
    elif isinstance(accent_srgb, str):
        accent_srgb = hex_to_srgb(accent_srgb)
    if isinstance(emissive_srgb, str):
        emissive_srgb = hex_to_srgb(emissive_srgb)

    base_srgb = tuple(max(0.05 if metallic < 0.5 else 0.14, c) for c in base_srgb[:3])
    accent_srgb = tuple(max(0.04 if metallic < 0.5 else 0.09, c) for c in accent_srgb[:3])

    alb_arr, rgh_arr, nrm_arr, em_arr = _synth_prop_maps(
        kind,
        base_srgb,
        accent_srgb,
        emissive_srgb=emissive_srgb,
        size=tex_size,
        seed=seed,
        rough_range=rough_range,
    )
    img_alb = _numpy_to_blender_image(f"T_{name}_BC", alb_arr, "sRGB")
    img_rgh = _numpy_to_blender_image(f"T_{name}_R", np.repeat(rgh_arr[..., None], 3, axis=-1), "Non-Color")
    img_nrm = _numpy_to_blender_image(f"T_{name}_N", nrm_arr, "Non-Color")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-820, 0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-610, 0)
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    n_alb = nt.nodes.new("ShaderNodeTexImage")
    n_alb.image = img_alb
    n_alb.location = (-340, 280)
    nt.links.new(mp.outputs["Vector"], n_alb.inputs["Vector"])
    nt.links.new(n_alb.outputs["Color"], bsdf.inputs["Base Color"])

    n_rgh = nt.nodes.new("ShaderNodeTexImage")
    n_rgh.image = img_rgh
    n_rgh.location = (-340, 0)
    nt.links.new(mp.outputs["Vector"], n_rgh.inputs["Vector"])
    nt.links.new(n_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    n_nrm = nt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = img_nrm
    n_nrm.location = (-340, -300)
    nt.links.new(mp.outputs["Vector"], n_nrm.inputs["Vector"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.location = (-70, -300)
    nmap.inputs["Strength"].default_value = normal_strength
    nt.links.new(n_nrm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Metallic"].default_value = float(metallic)
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = float(coat)
        bsdf.inputs["Coat Roughness"].default_value = 0.16
    if sheen > 0.0 and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = float(sheen)

    if em_arr is not None and emissive_strength > 0.0:
        img_em = _numpy_to_blender_image(f"T_{name}_E", em_arr, "sRGB")
        n_em = nt.nodes.new("ShaderNodeTexImage")
        n_em.image = img_em
        n_em.location = (-340, -580)
        nt.links.new(mp.outputs["Vector"], n_em.inputs["Vector"])
        nt.links.new(n_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = float(emissive_strength)
    elif emissive_srgb is not None and emissive_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = srgb_to_linear(emissive_srgb)
        bsdf.inputs["Emission Strength"].default_value = float(emissive_strength)

    if double_sided:
        mat.use_backface_culling = False
    return mat


# ---------------------------------------------------------------------------
# Small Geometry Helpers (rivets, quad UV 0..1, unit bevel box)
# ---------------------------------------------------------------------------

def _add_rivet(pb: PartBuilder, pos: Sequence[float], radius: float, mat_idx: int, rot_euler: Sequence[float] = (0, 0, 0)):
    pb.add_box((radius * 1.45, radius * 1.45, radius * 0.85), pos, rot_euler, mat_idx, bevel=0.0, smooth=False)


def _add_unit_uv_quad(
    pb: PartBuilder,
    corners: Sequence[Sequence[float]],
    mat_idx: int,
    *,
    smooth: bool = False,
):
    """Add a single clean quad with exact 0..1 UVs (BL, BR, TR, TL)."""
    verts = [pb.bm.verts.new(Vector(c)) for c in corners]
    f = pb.bm.faces.new(verts)
    f.material_index = mat_idx
    f.smooth = smooth
    for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[pb.uv_layer].uv = uv
    return f


def _ground_object_to_z0(root: bpy.types.Object):
    """Ensure lowest vertex of visual hierarchy sits cleanly at Blender Z = 0.0 (Godot Y = 0.0)."""
    bpy.context.view_layer.update()
    lo, _, _ = asset_bounds_world(root)
    if abs(lo.z) > 1e-4:
        root.location.z -= lo.z
        bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# Shared material constructors (fresh per clear_scene())
# ---------------------------------------------------------------------------

def _m_oak(name="M_DarkOak", base="#5a3922", acc="#2f1c10", size=512, seed=101):
    return make_prop_mat(name, "oak_planks", base, acc, rough_range=(0.56, 0.84), normal_strength=1.15, tex_size=size, seed=seed)


def _m_iron(name="M_WroughtIron", base="#3a3d45", acc="#5a3a28", size=256, seed=107):
    return make_prop_mat(name, "wrought_iron", base, acc, metallic=0.88, rough_range=(0.34, 0.62), normal_strength=1.05, tex_size=size, seed=seed)


def _m_brass(name="M_AntiqueBrass", base="#c99c45", acc="#6d5022", size=256, seed=113):
    return make_prop_mat(name, "tarnished_brass", base, acc, metallic=0.92, rough_range=(0.24, 0.48), normal_strength=0.9, tex_size=size, seed=seed)


def _m_stone(name="M_MossStone", base="#5b5f66", acc="#354d32", size=512, seed=127):
    return make_prop_mat(name, "carved_stone_moss", base, acc, rough_range=(0.62, 0.90), normal_strength=1.25, tex_size=size, seed=seed)


# ---------------------------------------------------------------------------
# 1. prop_cofre.glb — Ornate iron-banded dark-oak treasure chest
# Front faces Blender -Y (Godot +Z). Rear hinge Lid pivoted at (0, +0.34, 0.44)
# so Godot rotation_degrees:x = -105 swings lid UP and BACKWARD over -Z!
# ---------------------------------------------------------------------------

def build_prop_cofre() -> bpy.types.Object:
    clear_scene()
    m_oak = _m_oak("M_ChestOak", "#643e24", "#2c190d", size=512, seed=201)
    m_iron = _m_iron("M_ChestIron", "#363a44", "#5c3b26", size=256, seed=203)
    m_brass = _m_brass("M_ChestBrass", "#d4a644", "#715120", size=256, seed=205)
    m_gold = make_prop_mat("M_ChestGold", "gold_sovereign", "#f6c648", "#9c6818", metallic=0.95, rough_range=(0.18, 0.36), tex_size=256, seed=207)
    m_glow = make_emissive_mat("M_ChestWarmGlow", "#ffca52", strength=4.6, roughness=0.2)
    m_ruby = make_emissive_mat("M_ChestRuby", "#e03658", strength=2.4, roughness=0.14)
    mats = [m_oak, m_iron, m_brass, m_gold, m_glow, m_ruby]

    root = make_empty("prop_cofre")
    base = PartBuilder("Base", mats)

    # Four chunky corner plinth feet grounded at Z=0
    for sx in (-0.49, 0.49):
        for sy in (-0.28, 0.28):
            base.add_box((0.16, 0.14, 0.06), (sx, sy, 0.03), (0, 0, 0), 1, bevel=0.012)

    # Hollow oak body walls (W=1.12, D=0.68, Z=0.05..0.44)
    base.add_box((1.12, 0.68, 0.07), (0.0, 0.0, 0.085), (0, 0, 0), 0, bevel=0.010)
    base.add_box((1.12, 0.07, 0.37), (0.0, 0.305, 0.255), (0, 0, 0), 0, bevel=0.010)
    base.add_box((1.12, 0.07, 0.37), (0.0, -0.305, 0.255), (0, 0, 0), 0, bevel=0.010)
    base.add_box((0.07, 0.56, 0.37), (-0.525, 0.0, 0.255), (0, 0, 0), 0, bevel=0.010)
    base.add_box((0.07, 0.56, 0.37), (0.525, 0.0, 0.255), (0, 0, 0), 0, bevel=0.010)

    # Lower trim rim & upper iron collar molding
    base.add_box((1.16, 0.72, 0.045), (0.0, 0.0, 0.095), (0, 0, 0), 1, bevel=0.008)
    base.add_box((1.16, 0.72, 0.038), (0.0, 0.0, 0.422), (0, 0, 0), 1, bevel=0.007)

    # 4 vertical wrought-iron straps + brass corner rivets
    for sx in (-0.535, -0.24, 0.24, 0.535):
        base.add_box((0.068, 0.715, 0.38), (sx, 0.0, 0.255), (0, 0, 0), 1, bevel=0.007)
        for rz in (0.14, 0.26, 0.38):
            _add_rivet(base, (sx, -0.362, rz), 0.018, 2, (math.pi / 2, 0, 0))
            _add_rivet(base, (sx, 0.362, rz), 0.018, 2, (-math.pi / 2, 0, 0))

    # Front (-Y = Godot +Z) ornate brass lockplate + dark recessed slot + key boss
    base.add_box((0.20, 0.038, 0.16), (0.0, -0.358, 0.34), (0, 0, 0), 2, bevel=0.008)
    base.add_box((0.14, 0.022, 0.10), (0.0, -0.376, 0.34), (0, 0, 0), 1, bevel=0.004)
    base.add_cylinder(0.022, 0.022, 0.03, (0.0, -0.384, 0.355), (math.pi / 2, 0, 0), 2, segments=8)
    base.add_box((0.018, 0.03, 0.042), (0.0, -0.385, 0.325), (0, 0, 0), 4, bevel=0.002)
    for rx in (-0.075, 0.075):
        for rz in (0.285, 0.395):
            _add_rivet(base, (rx, -0.378, rz), 0.013, 2, (math.pi / 2, 0, 0))

    # Rear (+Y = Godot -Z) heavy forged barrel hinges
    for hx in (-0.24, 0.24):
        base.add_cylinder(0.028, 0.028, 0.14, (hx, 0.355, 0.44), (0, math.pi / 2, 0), 2, segments=10)

    # Side iron carrying rings mounted on brass plates
    for sx, sign in ((-0.575, -1.0), (0.575, 1.0)):
        base.add_box((0.032, 0.14, 0.09), (sx, 0.0, 0.26), (0, 0, 0), 2, bevel=0.0)
        base.add_torus(0.068, 0.016, (sx + sign * 0.028, 0.0, 0.21), (0, math.pi / 2, 0), 1, major_seg=10, minor_seg=4)

    # Warm glowing gold treasure mound inside hollow chest + gems
    base.add_sphere((0.44, 0.22, 0.15), (0.0, 0.0, 0.31), (0, 0, 0), 4, u_seg=8, v_seg=5)
    for i, (gx, gy, gz, rad) in enumerate((
        (-0.22, -0.08, 0.39, 0.06), (-0.05, 0.04, 0.42, 0.07), (0.14, -0.06, 0.40, 0.065),
        (0.28, 0.08, 0.38, 0.055), (-0.30, 0.08, 0.37, 0.055), (0.04, -0.14, 0.38, 0.05),
    )):
        base.add_cylinder(rad, rad, 0.018, (gx, gy, gz), (0.25 * (i % 3 - 1), 0.3, i * 0.6), 3, segments=8)
    base.add_crystal((0.02, -0.02, 0.39), (0.2, -0.1, 1.0), 0.11, 0.048, 5, sides=6)

    base.build_object((0.0, 0.0, 0.0), parent=root)

    # Separate Lid node pivoted cleanly at REAR HINGE (0.0, +0.34, 0.44)
    lid = PartBuilder("Lid", mats)
    n_arc = 10
    outer_r_y, outer_r_z = 0.345, 0.315
    inner_r_y, inner_r_z = 0.295, 0.265
    o_rings = []
    i_rings = []
    for x in (-0.56, 0.56):
        o_rings.append([Vector((x, math.cos(math.pi * i / n_arc) * outer_r_y, 0.44 + math.sin(math.pi * i / n_arc) * outer_r_z)) for i in range(n_arc + 1)])
        i_rings.append([Vector((x, math.cos(math.pi * i / n_arc) * inner_r_y, 0.44 + math.sin(math.pi * i / n_arc) * inner_r_z)) for i in range(n_arc + 1)])
    lid.add_loft(o_rings, 0, closed_ring=False, cap_start=False, cap_end=False, smooth=True)
    # Bottom inner oak sealing cap so open lid looks thick & solid
    lid.add_loft(list(reversed(i_rings)), 0, closed_ring=False, cap_start=False, cap_end=False, smooth=True)
    for sx, flip in ((-0.555, True), (0.555, False)):
        c_v = lid.bm.verts.new(Vector((sx, 0.0, 0.44)))
        pts = [lid.bm.verts.new(Vector((sx, math.cos(math.pi * i / n_arc) * outer_r_y, 0.44 + math.sin(math.pi * i / n_arc) * outer_r_z))) for i in range(n_arc + 1)]
        for i in range(n_arc):
            tri = (c_v, pts[i + 1], pts[i]) if flip else (c_v, pts[i], pts[i + 1])
            f = lid.bm.faces.new(tri)
            f.material_index = 0
            f.smooth = False
            for lp in f.loops:
                lp[lid.uv_layer].uv = (0.5 + lp.vert.co.y * 1.3, (lp.vert.co.z - 0.44) * 2.0)
    # Bottom lip plates sealing rim thickness
    for sy in (-0.32, 0.32):
        lid.add_box((1.12, 0.055, 0.025), (0.0, sy, 0.44), (0, 0, 0), 1, bevel=0.004)

    # 4 arched wrought-iron lid straps + raised brass rivets
    for sx in (-0.535, -0.24, 0.24, 0.535):
        s_rings = []
        for x0 in (sx - 0.036, sx + 0.036):
            s_rings.append([Vector((x0, math.cos(math.pi * i / n_arc) * (outer_r_y + 0.018), 0.44 + math.sin(math.pi * i / n_arc) * (outer_r_z + 0.018))) for i in range(n_arc + 1)])
        lid.add_loft(s_rings, 1, closed_ring=False, cap_start=False, cap_end=False, smooth=False)
        for ang_deg in (18, 60, 90, 120, 162):
            a = math.radians(ang_deg)
            ry = math.cos(a) * (outer_r_y + 0.022)
            rz = 0.44 + math.sin(a) * (outer_r_z + 0.022)
            _add_rivet(lid, (sx, ry, rz), 0.016, 2, (a - math.pi / 2, 0, 0))

    # Front overhanging brass hasp latch at -Y (Godot +Z)
    lid.add_box((0.088, 0.032, 0.14), (0.0, -0.365, 0.425), (0, 0, 0), 2, bevel=0.006)
    lid.add_cylinder(0.024, 0.024, 0.028, (0.0, -0.376, 0.375), (math.pi / 2, 0, 0), 2, segments=8)
    # Subtle warm gold light strip peeking beneath lid lip
    lid.add_box((0.92, 0.02, 0.016), (0.0, -0.338, 0.445), (0, 0, 0), 4)

    lid.build_object((0.0, 0.34, 0.44), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 2. prop_moneda.glb — Detailed beveled embossed gold sovereign coin
# ---------------------------------------------------------------------------

def build_prop_moneda() -> bpy.types.Object:
    clear_scene()
    m_gold = make_prop_mat(
        "M_CoinGold", "gold_sovereign", "#f8c848", "#9c6718",
        metallic=0.96, rough_range=(0.14, 0.34), normal_strength=1.35,
        emissive_srgb="#ffcf4a", emissive_strength=0.45, tex_size=512, seed=211,
    )
    m_rim = _m_brass("M_CoinRim", "#e8b43c", "#8c5c16", size=256, seed=213)
    m_rune = make_emissive_mat("M_CoinCore", "#ffe47a", strength=2.0, roughness=0.22)
    mats = [m_gold, m_rim, m_rune]

    root = make_empty("prop_moneda")
    pb = PartBuilder("Mesh", mats)
    cz = 0.205
    r_outer = 0.20
    thick = 0.056

    # Main chamfered coin disc standing upright (faces +-Y -> Godot +-Z)
    pb.add_cylinder(r_outer, r_outer, thick, (0.0, 0.0, cz), (math.pi / 2, 0, 0), 0, segments=22, bevel=0.012, smooth=True)
    # Assign planar front/back UVs 0..1 on faces aligned with Y so 512px star relief texture centers PERFECTLY!
    for f in pb.bm.faces:
        if abs(f.normal.y) > 0.65:
            for lp in f.loops:
                co = lp.vert.co
                u = 0.5 + co.x / (r_outer * 2.02)
                v = 0.5 + (co.z - cz) / (r_outer * 2.02)
                lp[pb.uv_layer].uv = (u, v)

    # Milled edge coin notches (16 crisp teeth around rim)
    for i in range(16):
        a = 2.0 * math.pi * i / 16.0
        px = math.cos(a) * (r_outer - 0.002)
        pz = cz + math.sin(a) * (r_outer - 0.002)
        pb.add_box((0.012, thick * 0.72, 0.014), (px, 0.0, pz), (0.0, -a, 0.0), 1, bevel=0.0, smooth=False)

    # Raised 3D double collar ring & embossed 8-point sovereign star on BOTH faces
    for side in (-1.0, 1.0):
        fy = side * (thick * 0.505)
        pb.add_torus(r_outer * 0.84, 0.011, (0.0, fy, cz), (math.pi / 2, 0, 0), 1, major_seg=18, minor_seg=4)
        pb.add_torus(r_outer * 0.62, 0.006, (0.0, fy, cz), (math.pi / 2, 0, 0), 1, major_seg=16, minor_seg=4)
        # 4 long cardinal rune spikes + 4 diagonal shorter spikes
        for i in range(8):
            a = i * math.pi / 4.0
            ln = 0.115 if i % 2 == 0 else 0.072
            wd = 0.022 if i % 2 == 0 else 0.016
            sx = math.cos(a) * (ln * 0.48)
            sz = cz + math.sin(a) * (ln * 0.48)
            pb.add_box((ln, 0.016, wd), (sx, fy + side * 0.003, sz), (0.0, -a, 0.0), 1, bevel=0.0)
        pb.add_cylinder(0.032, 0.022, 0.022, (0.0, fy + side * 0.005, cz), (math.pi / 2 * side, 0, 0), 2, segments=6)

    pb.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 3. prop_portal.glb — Tall gothic stone arch, twin braziers & 0..1 PortalVortex
# ---------------------------------------------------------------------------

def build_prop_portal() -> bpy.types.Object:
    clear_scene()
    m_stone = _m_stone("M_PortalStone", "#565a64", "#2f4730", size=512, seed=221)
    m_rune_stone = make_prop_mat(
        "M_PortalRuneStone", "rune_stone", "#4c505a", "#2b2f38",
        rough_range=(0.56, 0.85), normal_strength=1.35,
        emissive_srgb="#44ded6", emissive_strength=2.8, tex_size=512, seed=223,
    )
    m_iron = _m_iron("M_PortalIron", "#343840", "#553827", size=256, seed=225)
    m_ember = make_emissive_mat("M_PortalEmber", "#ff7c28", strength=5.0, roughness=0.35)
    m_vortex = make_prop_mat(
        "M_PortalVortex", "portal_vortex", "#26d4cc", "#6b38e6",
        rough_range=(0.18, 0.28), normal_strength=0.6,
        emissive_srgb="#3ee8e0", emissive_strength=3.6, tex_size=512, seed=229,
        double_sided=True,
    )
    m_cyan = make_emissive_mat("M_PortalKeyRune", "#52f0ea", strength=4.2, roughness=0.2)
    mats = [m_stone, m_rune_stone, m_iron, m_ember, m_cyan]

    root = make_empty("prop_portal")
    pb = PartBuilder("Arch", mats)

    # Stepped carved gothic threshold plinth (grounded cleanly at Z=0)
    pb.add_box((2.98, 0.96, 0.14), (0.0, 0.0, 0.07), (0, 0, 0), 0, bevel=0.022)
    pb.add_box((2.58, 0.78, 0.12), (0.0, 0.0, 0.20), (0, 0, 0), 0, bevel=0.018)

    # Flanking main gothic stone pillars with rune-carved inset panels & capitals
    for sx in (-0.98, 0.98):
        pb.add_box((0.52, 0.62, 0.28), (sx, 0.0, 0.34), (0, 0, 0), 0, bevel=0.022)
        pb.add_box((0.40, 0.50, 1.48), (sx, 0.0, 1.22), (0, 0, 0), 0, bevel=0.018)
        # Carved glowing rune stone panels facing BOTH front and back
        pb.add_box((0.22, 0.54, 1.22), (sx, 0.0, 1.22), (0, 0, 0), 1, bevel=0.008)
        # Fluted outer buttress rib
        pb.add_box((0.14, 0.36, 1.24), (sx * 1.22, 0.0, 1.12), (0, 0, 0), 0, bevel=0.014)
        # Moulded capital collar
        pb.add_box((0.54, 0.64, 0.16), (sx, 0.0, 1.98), (0, 0, 0), 0, bevel=0.020)

    # Interlocking pointed gothic voussoir arch stones (11 blocks!) + carved keystone
    n_v = 11
    arch_cz = 1.84
    arch_rx, arch_rz = 0.88, 0.88
    for i in range(n_v):
        t = i / (n_v - 1)
        a = math.pi * (0.06 + 0.88 * t)
        # Slight pointed gothic apex boost
        apex_boost = 0.14 * (1.0 - abs(t - 0.5) * 2.0) ** 1.6
        px = math.cos(a) * arch_rx
        pz = arch_cz + math.sin(a) * arch_rz + apex_boost
        is_key = (i == n_v // 2)
        bw = 0.34 if is_key else 0.25 + (0.03 if i % 2 else 0.0)
        bh = 0.38 if is_key else 0.30
        bd = 0.60 if is_key else 0.52 + (0.04 if i % 2 == 0 else -0.02)
        rot_y = (a - math.pi / 2.0) * 0.92
        pb.add_box((bw, bd, bh), (px, 0.0, pz), (0.0, rot_y, 0.0), 0, bevel=0.018)
        if is_key:
            # Emissive keystone sigil visible on front & back
            pb.add_crystal((0.0, -0.32, pz), (0.0, -1.0, 0.0), 0.06, 0.09, 4, sides=4)
            pb.add_crystal((0.0, 0.32, pz), (0.0, 1.0, 0.0), 0.06, 0.09, 4, sides=4)
        elif i in (2, 4, 6, 8):
            pb.add_box((0.07, 0.55, 0.11), (px * 0.95, 0.0, pz - 0.02), (0.0, rot_y, 0.0), 4, bevel=0.005)

    # Twin side stone-and-iron braziers seated squarely on plinth wings
    for sx in (-1.30, 1.30):
        # Tapered stone pedestal
        pb.add_cylinder(0.22, 0.17, 0.62, (sx, 0.0, 0.44), (0, 0, 0), 0, segments=8, bevel=0.015, smooth=False)
        pb.add_cylinder(0.24, 0.22, 0.10, (sx, 0.0, 0.78), (0, 0, 0), 2, segments=8, bevel=0.01)
        # Flared wrought-iron fire bowl
        pb.add_cylinder(0.18, 0.29, 0.24, (sx, 0.0, 0.94), (0, 0, 0), 2, segments=8, bevel=0.01, smooth=False)
        # 4 iron cage prongs around glowing ember coal bed
        for p in range(4):
            ang = p * math.pi / 2.0 + math.pi / 4.0
            pb.add_box((0.036, 0.036, 0.22), (sx + math.cos(ang) * 0.24, math.sin(ang) * 0.24, 1.09), (0, 0, ang), 2, bevel=0.005)
        pb.add_sphere((0.21, 0.21, 0.11), (sx, 0.0, 1.04), (0, 0, 0), 3, u_seg=10, v_seg=6)
        pb.add_crystal((sx, 0.0, 1.06), (0.05, 0.0, 1.0), 0.22, 0.09, 3, sides=5)

    pb.build_object((0.0, 0.0, 0.0), parent=root)

    # Clean arch-fitted 0..1 UV swirling portal plane (zero corner bleed past gothic stones!)
    vortex = PartBuilder("PortalVortex", [m_vortex])
    v_pts = [
        (-0.76, 0.0, 0.25),
        (0.76, 0.0, 0.25),
        (0.76, 0.0, 1.88),
        (0.58, 0.0, 2.34),
        (0.28, 0.0, 2.60),
        (0.00, 0.0, 2.69),
        (-0.28, 0.0, 2.60),
        (-0.58, 0.0, 2.34),
        (-0.76, 0.0, 1.88),
    ]
    v_verts = [vortex.bm.verts.new(Vector(p)) for p in v_pts]
    vf = vortex.bm.faces.new(v_verts)
    vf.material_index = 0
    vf.smooth = False
    for lp in vf.loops:
        co = lp.vert.co
        lp[vortex.uv_layer].uv = ((co.x + 0.76) / 1.52, (co.z - 0.25) / 2.44)
    vortex.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 4. prop_maniqui.glb — Stitched burlap training dummy with straw tufts
# ---------------------------------------------------------------------------

def build_prop_maniqui() -> bpy.types.Object:
    clear_scene()
    m_wood = _m_oak("M_DummyWood", "#6b472b", "#382314", size=256, seed=241)
    m_burlap = make_prop_mat("M_DummyBurlap", "burlap_stitched", "#7c6242", "#453320", rough_range=(0.78, 0.96), sheen=0.45, normal_strength=1.45, tex_size=512, seed=243)
    m_straw = make_prop_mat("M_DummyStraw", "oak_planks", "#d2ae52", "#8e6e2c", rough_range=(0.70, 0.92), normal_strength=1.0, tex_size=256, seed=245)
    m_iron = _m_iron("M_DummyIron", "#3f434c", "#623d26", size=256, seed=247)
    m_rope = make_prop_mat("M_DummyRope", "burlap_stitched", "#947349", "#4f3a20", rough_range=(0.82, 0.98), normal_strength=1.2, tex_size=256, seed=249)
    m_patch = make_prop_mat("M_DummyPatch", "crimson_damask", "#7d2b2b", "#451515", rough_range=(0.72, 0.94), normal_strength=0.95, tex_size=256, seed=251)
    mats = [m_wood, m_burlap, m_straw, m_iron, m_rope, m_patch]

    root = make_empty("prop_maniqui")
    pb = PartBuilder("Mesh", mats)

    # Weighted octagonal timber plinth + iron rim band (grounded at Z=0)
    pb.add_cylinder(0.46, 0.43, 0.085, (0, 0, 0.0425), (0, 0, 0), 0, segments=8, bevel=0.012, smooth=False)
    pb.add_torus(0.435, 0.020, (0, 0, 0.045), (0, 0, 0), 3, major_seg=10, minor_seg=4)

    # Thick central timber stake + 4 diagonal knee-brace struts
    pb.add_cylinder(0.072, 0.064, 1.56, (0, 0, 0.84), (0, 0, 0), 0, segments=8, bevel=0.0, smooth=False)
    for i in range(4):
        a = i * math.pi / 2.0 + math.pi / 4.0
        mx, my = math.cos(a) * 0.19, math.sin(a) * 0.19
        pb.add_box((0.062, 0.062, 0.42), (mx, my, 0.21), (math.sin(a) * 0.62, -math.cos(a) * 0.62, a), 0, bevel=0.0)

    # Stitched burlap stuffed torso (cinched waist organic loft)
    rings = []
    for z, rx, ry in (
        (0.68, 0.15, 0.13),
        (0.76, 0.24, 0.19),
        (0.89, 0.21, 0.17),
        (1.06, 0.27, 0.21),
        (1.22, 0.29, 0.22),
        (1.33, 0.17, 0.14),
    ):
        rings.append([Vector((math.cos(2 * math.pi * s / 12) * rx, math.sin(2 * math.pi * s / 12) * ry, z)) for s in range(12)])
    pb.add_loft(rings, 1, cap_start=True, cap_end=True, smooth=True, uv_scale=(2.0, 2.0))

    # Waist & neck coiled hemp rope ties
    pb.add_torus(0.20, 0.024, (0, 0, 0.89), (0, 0, 0), 4, major_seg=12, minor_seg=4)
    pb.add_torus(0.115, 0.022, (0, 0, 1.345), (0, 0, 0), 4, major_seg=10, minor_seg=4)

    # Front stitched target patch (-Y = Godot +Z) + crossed rope stitches
    pb.add_box((0.20, 0.028, 0.18), (0.04, -0.205, 1.12), (0, 0.12, 0), 5, bevel=0.0)
    pb.add_box((0.14, 0.022, 0.022), (0.04, -0.222, 1.12), (0, 0.78, 0), 4)
    pb.add_box((0.14, 0.022, 0.022), (0.04, -0.222, 1.12), (0, -0.78, 0), 4)

    # Horizontal timber crossbeam shoulders + wrapped sleeve stubs + iron shoulder rings
    pb.add_box((1.06, 0.088, 0.088), (0, 0, 1.24), (0, 0, 0), 0, bevel=0.010)
    for sx, sign in ((-0.36, -1.0), (0.36, 1.0)):
        pb.add_cylinder(0.082, 0.072, 0.22, (sx, 0, 1.24), (0, math.pi / 2, 0), 1, segments=8, bevel=0.0)
        pb.add_torus(0.078, 0.016, (sx + sign * 0.10, 0, 1.24), (0, math.pi / 2, 0), 3, major_seg=10, minor_seg=4)
        pb.add_torus(0.074, 0.015, (sx - sign * 0.09, 0, 1.24), (0, math.pi / 2, 0), 4, major_seg=10, minor_seg=4)
        # Hanging iron ring near arm tips
        pb.add_torus(0.058, 0.012, (sign * 0.50, 0, 1.18), (math.pi / 2, 0, 0), 3, major_seg=10, minor_seg=4)

    # Stitched burlap head sack (slightly tilted) + iron headband + stitched X eyes
    pb.add_sphere((0.175, 0.165, 0.205), (0.01, 0.0, 1.54), (0.04, 0.08, 0), 1, u_seg=10, v_seg=7)
    pb.add_torus(0.165, 0.018, (0.01, 0.0, 1.62), (0.04, 0.08, 0), 3, major_seg=12, minor_seg=4)
    for ex in (-0.055, 0.075):
        pb.add_box((0.046, 0.018, 0.013), (ex, -0.158, 1.555), (0, 0.72, 0), 3)
        pb.add_box((0.046, 0.018, 0.013), (ex, -0.158, 1.555), (0, -0.72, 0), 3)

    # Golden straw tufts bursting from bottom hem, sleeves, and neck!
    for i in range(8):
        a = 2.0 * math.pi * i / 8.0
        pb.add_crystal((math.cos(a) * 0.15, math.sin(a) * 0.13, 0.72), (math.cos(a) * 0.55, math.sin(a) * 0.55, -0.85), 0.16, 0.028, 2, sides=4)
    for sign in (-1.0, 1.0):
        for off in (-0.035, 0.035):
            pb.add_crystal((sign * 0.45, off, 1.24 + abs(off) * 0.4), (sign * 0.9, off * 2.0, -0.25), 0.12, 0.022, 2, sides=4)
    for a in (0.4, 2.2, 4.1, 5.4):
        pb.add_crystal((math.cos(a) * 0.11, math.sin(a) * 0.09, 1.33), (math.cos(a) * 0.7, math.sin(a) * 0.7, 0.4), 0.10, 0.020, 2, sides=4)

    pb.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 5. prop_portcullis.glb — Heavy 4.6m x 3.8m spiked iron & runic dungeon gate
# ---------------------------------------------------------------------------

def build_prop_portcullis() -> bpy.types.Object:
    clear_scene()
    m_iron = _m_iron("M_GateIron", "#2e323b", "#5c3424", size=512, seed=261)
    m_brass = _m_brass("M_GateBrass", "#b98d3c", "#5d431d", size=256, seed=263)
    m_medallion = make_prop_mat(
        "M_GateRuneLock", "rune_medallion", "#362024", "#1f1518",
        metallic=0.65, rough_range=(0.28, 0.56), normal_strength=1.35,
        emissive_srgb="#ff2d24", emissive_strength=5.2, tex_size=512, seed=265,
    )
    m_crimson = make_emissive_mat("M_GateCrimsonGlow", "#ff362a", strength=4.8, roughness=0.22)
    mats = [m_iron, m_brass, m_medallion, m_crimson]

    root = make_empty("prop_portcullis")
    pb = PartBuilder("Gate", mats)

    # Outer frame guide rails spanning EXACT width 4.60m (X=-2.30..+2.30), height 3.80m (Z=0..3.80)
    for sx in (-2.22, 2.22):
        pb.add_box((0.16, 0.34, 3.80), (sx, 0.0, 1.90), (0, 0, 0), 0, bevel=0.0)
        for rz in (0.48, 1.82, 2.94, 3.60):
            _add_rivet(pb, (sx, -0.175, rz), 0.028, 1, (math.pi / 2, 0, 0))
            _add_rivet(pb, (sx, 0.175, rz), 0.028, 1, (-math.pi / 2, 0, 0))

    # Top heavy header beam + hoist rings + angled gusset brackets
    pb.add_box((4.60, 0.38, 0.24), (0.0, 0.0, 3.68), (0, 0, 0), 0, bevel=0.0)
    for hx in (-1.38, 1.38):
        pb.add_torus(0.11, 0.025, (hx, 0.0, 3.52), (math.pi / 2, 0, 0), 1, major_seg=10, minor_seg=4)
    for sx, sgn in ((-1.96, 1.0), (1.96, -1.0)):
        pb.add_box((0.46, 0.18, 0.12), (sx, 0.0, 3.38), (0.0, sgn * 0.72, 0.0), 0, bevel=0.0)

    # 3 heavy horizontal cross-braces
    for hz in (0.48, 1.82, 2.94):
        pb.add_box((4.48, 0.24, 0.15), (0.0, 0.0, hz), (0, 0, 0), 0, bevel=0.0)

    # 9 vertical hammered-iron bars with forged bottom spearhead spikes grounded at Z=0.0
    for i in range(9):
        bx = -1.80 + i * 0.45
        pb.add_box((0.115, 0.115, 3.34), (bx, 0.0, 1.96), (0, 0, 0), 0, bevel=0.0)
        # Sharp menacing forged spearhead pointing DOWN cleanly to Z=0.0!
        pb.add_cylinder(0.010, 0.092, 0.30, (bx, 0.0, 0.15), (0, 0, math.pi / 4), 0, segments=4, smooth=False)
        # Decorative collar rings near bottom rail
        pb.add_box((0.16, 0.16, 0.065), (bx, 0.0, 0.32), (0, 0, 0), 1, bevel=0.0)
        for hz in (0.48, 1.82, 2.94):
            _add_rivet(pb, (bx, -0.128, hz), 0.025, 1, (math.pi / 2, 0, 0))
            _add_rivet(pb, (bx, 0.128, hz), 0.025, 1, (-math.pi / 2, 0, 0))

    # Central glowing crimson runic lock medallion (visible on BOTH front & back!)
    pb.add_cylinder(0.56, 0.54, 0.28, (0.0, 0.0, 1.82), (math.pi / 2, 0, 0), 0, segments=8, bevel=0.0, smooth=False)
    pb.add_torus(0.52, 0.048, (0.0, -0.145, 1.82), (math.pi / 2, 0, 0), 1, major_seg=12, minor_seg=4)
    pb.add_torus(0.52, 0.048, (0.0, 0.145, 1.82), (math.pi / 2, 0, 0), 1, major_seg=12, minor_seg=4)
    for side in (-1.0, 1.0):
        fy = side * 0.152
        pb.add_cylinder(0.45, 0.45, 0.04, (0.0, fy, 1.82), (math.pi / 2, 0, 0), 2, segments=12, smooth=True)
        # Planar 0..1 UVs on outward medallion disc faces so crimson rune sigil centers crisply!
        for f in pb.bm.faces:
            if abs(f.normal.y) > 0.8 and abs(f.calc_center_median().y - fy) < 0.05 and f.material_index == 2:
                for lp in f.loops:
                    co = lp.vert.co
                    lp[pb.uv_layer].uv = (0.5 + co.x / 0.92, 0.5 + (co.z - 1.82) / 0.92)
    # 4 iron lock teeth jutting radially around the medallion
    for a in (0.0, math.pi / 2.0, math.pi, 1.5 * math.pi):
        pb.add_box((0.20, 0.26, 0.10), (math.cos(a) * 0.59, 0.0, 1.82 + math.sin(a) * 0.59), (0, -a, 0), 1, bevel=0.0)
    # Crimson center crystal stud on both sides
    pb.add_crystal((0.0, -0.175, 1.82), (0.0, -1.0, 0.0), 0.09, 0.11, 3, sides=4)
    pb.add_crystal((0.0, 0.175, 1.82), (0.0, 1.0, 0.0), 0.09, 0.11, 3, sides=4)

    pb.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 6. prop_barril_brasa.glb — Interactive explosive ember barrel
# ---------------------------------------------------------------------------

def build_prop_barril_brasa() -> bpy.types.Object:
    clear_scene()
    m_stave = make_prop_mat(
        "M_BarrelMagmaWood", "charred_magma_wood", "#261811", "#120c09",
        rough_range=(0.56, 0.92), normal_strength=1.55,
        emissive_srgb="#ff440c", emissive_strength=5.6, tex_size=512, seed=271,
    )
    m_iron = _m_iron("M_BarrelIron", "#2d3038", "#593524", size=256, seed=273)
    m_brass = _m_brass("M_BarrelBrass", "#cc9c42", "#6e4e1e", size=256, seed=275)
    m_magma = make_emissive_mat("M_BarrelCore", "#ff6d1a", strength=5.8, roughness=0.25)
    mats = [m_stave, m_iron, m_brass, m_magma]

    root = make_empty("prop_barril_brasa")
    pb = PartBuilder("Barrel", mats)

    # Inner glowing volcanic core cylinder peeking through stave seams!
    pb.add_cylinder(0.285, 0.285, 0.86, (0.0, 0.0, 0.46), (0, 0, 0), 3, segments=14, smooth=True)

    # 12 individual bowed curved wooden staves (subtle gaps reveal glowing magma seams!)
    n_staves = 12
    for i in range(n_staves):
        ang = 2.0 * math.pi * i / n_staves
        ca, sa = math.cos(ang), math.sin(ang)
        s_rings = []
        for t, r_mid, w_fac in ((0.0, 0.305, 0.88), (0.25, 0.352, 0.96), (0.5, 0.372, 1.0), (0.75, 0.352, 0.96), (1.0, 0.305, 0.88)):
            z = 0.015 + t * 0.93
            half_arc = (math.pi / n_staves) * 0.86 * w_fac
            # Outer & inner curved stave cross-section (4 vertices = crisp plank!)
            r_in = r_mid - 0.042
            tx, ty = -sa, ca
            c_l = math.cos(-half_arc) * r_mid
            o_l = Vector((ca * c_l + tx * math.sin(-half_arc) * r_mid, sa * c_l + ty * math.sin(-half_arc) * r_mid, z))
            o_r = Vector((ca * c_l + tx * math.sin(half_arc) * r_mid, sa * c_l + ty * math.sin(half_arc) * r_mid, z))
            i_r = Vector((ca * (r_in) + tx * math.sin(half_arc) * r_in, sa * (r_in) + ty * math.sin(half_arc) * r_in, z))
            i_l = Vector((ca * (r_in) + tx * math.sin(-half_arc) * r_in, sa * (r_in) + ty * math.sin(-half_arc) * r_in, z))
            s_rings.append([o_l, o_r, i_r, i_l])
        pb.add_loft(s_rings, 0, closed_ring=True, cap_start=True, cap_end=True, smooth=False, uv_scale=(1.0, 1.0))

    # Recessed charred-magma top lid + bung plug + iron top rim chime
    pb.add_cylinder(0.28, 0.28, 0.055, (0.0, 0.0, 0.865), (0, 0, 0), 0, segments=14, smooth=False)
    pb.add_cylinder(0.048, 0.040, 0.045, (0.11, -0.06, 0.905), (0, 0, 0), 2, segments=8)
    # Glowing ember cracks/crystals venting faintly from top lid
    pb.add_crystal((-0.09, 0.07, 0.89), (-0.1, 0.1, 1.0), 0.10, 0.042, 3, sides=4)

    # 3 heavy riveted hammered-iron barrel hoops
    for hz, hr in ((0.14, 0.340), (0.48, 0.382), (0.81, 0.342)):
        pb.add_torus(hr, 0.024, (0.0, 0.0, hz), (0, 0, 0), 1, major_seg=22, minor_seg=6)
        for ri in range(6):
            ra = 2.0 * math.pi * ri / 6.0 + (0.25 if hz > 0.4 else 0.0)
            _add_rivet(pb, (math.cos(ra) * (hr + 0.022), math.sin(ra) * (hr + 0.022), hz), 0.017, 2, (0, math.pi / 2, ra))

    # Side iron carry handles bolted to mid hoop
    for sign in (-1.0, 1.0):
        pb.add_torus(0.058, 0.013, (sign * 0.405, 0.0, 0.48), (0, math.pi / 2, 0), 1, major_seg=10, minor_seg=5)

    pb.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 7. prop_caja_madera.glb — Destructible slatted wooden supply crate
# ---------------------------------------------------------------------------

def build_prop_caja_madera() -> bpy.types.Object:
    clear_scene()
    m_plank = _m_oak("M_CratePlank", "#7c512d", "#442a16", size=512, seed=281)
    m_frame = _m_oak("M_CrateFrame", "#5c391e", "#2d1a0d", size=256, seed=283)
    m_iron = _m_iron("M_CrateIron", "#363a42", "#5d3b26", size=256, seed=285)
    m_brass = _m_brass("M_CrateNail", "#d9ad4c", "#74521f", size=256, seed=287)
    mats = [m_plank, m_frame, m_iron, m_brass]

    root = make_empty("prop_caja_madera")
    pb = PartBuilder("Crate", mats)

    # Inner recessed slatted plank cube (0.80m inside 0.90m outer frame)
    pb.add_box((0.80, 0.80, 0.80), (0.0, 0.0, 0.45), (0, 0, 0), 0, bevel=0.008)

    # 12 outer frame edge rails (rich deep recess around all 6 faces!)
    s = 0.415
    t = 0.075
    for sx in (-s, s):
        for sy in (-s, s):
            pb.add_box((t, t, 0.90), (sx, sy, 0.45), (0, 0, 0), 1, bevel=0.008)
    for sz in (0.04, 0.86):
        for sy in (-s, s):
            pb.add_box((0.90, t, t), (0.0, sy, sz), (0, 0, 0), 1, bevel=0.008)
        for sx in (-s, s):
            pb.add_box((t, 0.90, t), (sx, 0.0, sz), (0, 0, 0), 1, bevel=0.008)

    # Diagonal Z-braces on all 4 vertical sides + top lid
    for side in (-1.0, 1.0):
        # Front/back (-Y, +Y)
        pb.add_box((1.02, 0.052, 0.088), (0.0, side * 0.418, 0.45), (0.0, side * 0.785, 0.0), 1, bevel=0.007)
        # Left/right (-X, +X)
        pb.add_box((0.052, 1.02, 0.088), (side * 0.418, 0.0, 0.45), (side * 0.785, 0.0, 0.0), 1, bevel=0.007)
    # Top diagonal brace
    pb.add_box((1.02, 0.088, 0.052), (0.0, 0.0, 0.865), (0.0, 0.0, 0.785), 1, bevel=0.007)

    # 8 hammered-iron L-corner reinforcement brackets (outer span ~0.92m)
    for sx in (-0.405, 0.405):
        for sy in (-0.405, 0.405):
            for sz in (0.064, 0.836):
                pb.add_box((0.115, 0.115, 0.115), (sx, sy, sz), (0, 0, 0), 2, bevel=0.006)

    # Tiny raised brass nails studding brackets & diagonal braces
    for sx in (-0.34, 0.34):
        for sz in (0.04, 0.86):
            _add_rivet(pb, (sx, -0.456, sz), 0.015, 3, (math.pi / 2, 0, 0))
            _add_rivet(pb, (sx, 0.456, sz), 0.015, 3, (-math.pi / 2, 0, 0))
    for sy in (-0.34, 0.34):
        for sz in (0.04, 0.86):
            _add_rivet(pb, (-0.456, sy, sz), 0.015, 3, (0, -math.pi / 2, 0))
            _add_rivet(pb, (0.456, sy, sz), 0.015, 3, (0, math.pi / 2, 0))
    for sx, sy in ((-0.34, -0.34), (0.34, -0.34), (-0.34, 0.34), (0.34, 0.34)):
        _add_rivet(pb, (sx, sy, 0.902), 0.015, 3, (0, 0, 0))

    pb.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 8. prop_resonador_cristal.glb — Octagonal rune pedestal, storm crystal & rings
# Separate child nodes: Pedestal, CrystalCore, CrystalRings (for Godot spin!)
# ---------------------------------------------------------------------------

def build_prop_resonador_cristal() -> bpy.types.Object:
    clear_scene()
    m_stone = _m_stone("M_ResStone", "#4d5360", "#2d4434", size=512, seed=291)
    m_rune = make_prop_mat(
        "M_ResRuneStone", "rune_stone", "#464c5a", "#262c38",
        rough_range=(0.54, 0.82), normal_strength=1.35,
        emissive_srgb="#2ae6d8", emissive_strength=3.8, tex_size=512, seed=293,
    )
    m_brass = _m_brass("M_ResBrass", "#d4a446", "#6a4c1d", size=256, seed=295)
    m_crystal = make_prop_mat(
        "M_StormCrystal", "storm_crystal", "#1bb8c8", "#8ef8ff",
        rough_range=(0.10, 0.32), coat=0.75, normal_strength=0.95,
        emissive_srgb="#38f4e8", emissive_strength=4.8, tex_size=512, seed=297,
    )
    m_spark = make_emissive_mat("M_ResSpark", "#a8fff8", strength=6.2, roughness=0.1)
    mats = [m_stone, m_rune, m_brass, m_crystal, m_spark]

    root = make_empty("prop_resonador_cristal")

    # Static carved octagonal pedestal
    ped = PartBuilder("Pedestal", mats)
    ped.add_cylinder(0.64, 0.58, 0.14, (0, 0, 0.07), (0, 0, 0), 0, segments=8, bevel=0.018, smooth=False)
    ped.add_cylinder(0.50, 0.44, 0.52, (0, 0, 0.40), (0, 0, 0), 1, segments=8, bevel=0.016, smooth=False)
    ped.add_cylinder(0.46, 0.54, 0.14, (0, 0, 0.72), (0, 0, 0), 0, segments=8, bevel=0.016, smooth=False)
    ped.add_torus(0.49, 0.025, (0, 0, 0.78), (0, 0, 0), 2, major_seg=16, minor_seg=6)
    # 4 curved brass claw prongs cradling the crystal collar
    for i in range(4):
        a = i * math.pi / 2.0 + math.pi / 4.0
        ca, sa = math.cos(a), math.sin(a)
        ped.add_tube(
            [
                (ca * 0.44, sa * 0.44, 0.74),
                (ca * 0.48, sa * 0.48, 0.94),
                (ca * 0.34, sa * 0.34, 1.12),
                (ca * 0.24, sa * 0.24, 1.18),
            ],
            [0.042, 0.036, 0.028, 0.014],
            2,
            segments=6,
            smooth=False,
        )
    # Rock collar base seating crystals seamlessly
    ped.add_cylinder(0.32, 0.26, 0.12, (0, 0, 0.83), (0, 0, 0), 0, segments=8, bevel=0.015, smooth=False)
    ped.build_object((0, 0, 0), parent=root)

    # Tall faceted glowing turquoise storm crystal + 4 angled base cluster shards
    core = PartBuilder("CrystalCore", mats)
    core.add_crystal((0.0, 0.0, 0.86), (0.04, -0.02, 1.0), 1.38, 0.21, 3, sides=6)
    for dx, dy, ln, rad in (
        (0.18, 0.12, 0.62, 0.095),
        (-0.17, 0.13, 0.54, 0.088),
        (-0.15, -0.17, 0.58, 0.090),
        (0.16, -0.15, 0.48, 0.082),
    ):
        core.add_crystal((dx * 0.7, dy * 0.7, 0.86), (dx * 1.8, dy * 1.8, 1.0), ln, rad, 3, sides=6)
    core.build_object((0.0, 0.0, 1.48), parent=root)

    # Floating concentric brass conductor rings + copper spark coils (Godot rotates this node!)
    rings = PartBuilder("CrystalRings", mats)
    rings.add_torus(0.50, 0.024, (0, 0, 1.48), (0.48, 0.26, 0.0), 2, major_seg=28, minor_seg=6)
    rings.add_torus(0.64, 0.020, (0, 0, 1.48), (-0.42, 0.52, 0.35), 2, major_seg=32, minor_seg=6)
    # 4 copper conductor nodes & inward spark pins on inner ring
    rm1 = Matrix.Translation((0, 0, 1.48)) @ Euler((0.48, 0.26, 0.0), "XYZ").to_matrix().to_4x4()
    for i in range(4):
        a = i * math.pi / 2.0
        p_out = rm1 @ Vector((math.cos(a) * 0.50, math.sin(a) * 0.50, 0.0))
        p_in = rm1 @ Vector((math.cos(a) * 0.41, math.sin(a) * 0.41, 0.0))
        rings.add_sphere(0.044, p_out, (0, 0, 0), 2, u_seg=8, v_seg=6)
        rings.add_sphere(0.028, p_in, (0, 0, 0), 4, u_seg=8, v_seg=5)
    # 3 spark nodes on outer ring
    rm2 = Matrix.Translation((0, 0, 1.48)) @ Euler((-0.42, 0.52, 0.35), "XYZ").to_matrix().to_4x4()
    for i in range(3):
        a = 2.0 * math.pi * i / 3.0 + 0.5
        p_out = rm2 @ Vector((math.cos(a) * 0.64, math.sin(a) * 0.64, 0.0))
        rings.add_sphere(0.036, p_out, (0, 0, 0), 4, u_seg=8, v_seg=5)
    rings.build_object((0.0, 0.0, 1.48), parent=root)

    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 9. prop_estatua_eco.glb — Weathered hooded ancient statue w/ ember chalice
# Front faces Blender -Y (Godot +Z).
# ---------------------------------------------------------------------------

def build_prop_estatua_eco() -> bpy.types.Object:
    clear_scene()
    m_stone = _m_stone("M_StatueStone", "#4d5259", "#283f26", size=512, seed=301)
    m_moss = _m_stone("M_StatueMoss", "#465a3c", "#2d3b26", size=256, seed=303)
    m_brass = _m_brass("M_StatueChalice", "#c4943f", "#61441c", size=256, seed=305)
    m_ember = make_emissive_mat("M_StatueEmber", "#ff9e2c", strength=5.4, roughness=0.22)
    m_rune = make_prop_mat(
        "M_StatueRune", "rune_stone", "#5c5f66", "#2f333a",
        rough_range=(0.56, 0.88), normal_strength=1.2,
        emissive_srgb="#ff9e2c", emissive_strength=2.8, tex_size=256, seed=307,
    )
    mats = [m_stone, m_moss, m_brass, m_ember, m_rune]

    root = make_empty("prop_estatua_eco")
    pb = PartBuilder("Statue", mats)

    # Stepped mossy plinth (Z = 0..0.52m)
    pb.add_box((1.24, 1.24, 0.16), (0, 0, 0.08), (0, 0, 0), 0, bevel=0.024)
    pb.add_box((0.98, 0.98, 0.26), (0, 0, 0.29), (0, 0, 0), 0, bevel=0.020)
    pb.add_box((1.06, 1.06, 0.10), (0, 0, 0.47), (0, 0, 0), 0, bevel=0.018)
    # Glowing carved rune plaque on front (-Y)
    pb.add_box((0.46, 0.05, 0.20), (0.0, -0.50, 0.29), (0, 0, 0), 4, bevel=0.008)
    # Moss patches & offering candles seated on plinth corners
    for mx, my, mr in ((-0.46, -0.44, 0.12), (0.48, -0.36, 0.10), (0.42, 0.42, 0.13), (-0.44, 0.38, 0.11)):
        pb.add_sphere((mr, mr * 0.85, 0.045), (mx, my, 0.165), (0, 0, 0.5), 1, u_seg=8, v_seg=5, smooth=False)
    for cx in (-0.36, 0.36):
        pb.add_cylinder(0.036, 0.034, 0.12, (cx, -0.40, 0.58), (0, 0, 0), 0, segments=8)
        pb.add_sphere(0.024, (cx, -0.40, 0.655), (0, 0, 0), 3, u_seg=6, v_seg=5)

    # Sculpted fluted robe body with subtle drapery waves
    robe_rings = []
    for t, z, rx, ry in (
        (0.0, 0.52, 0.42, 0.36),
        (0.25, 0.86, 0.36, 0.30),
        (0.55, 1.28, 0.30, 0.26),
        (0.82, 1.66, 0.34, 0.26),
        (1.0, 1.90, 0.23, 0.19),
    ):
        ring = []
        for s in range(18):
            a = 2.0 * math.pi * s / 18.0
            fold = 1.0 + 0.095 * math.sin(a * 6.0) * (1.0 - t * 0.45)
            ring.append(Vector((math.cos(a) * rx * fold, math.sin(a) * ry * fold, z)))
        robe_rings.append(ring)
    pb.add_loft(robe_rings, 0, cap_start=True, cap_end=True, smooth=True, uv_scale=(2.4, 2.0))

    # Draped carved shoulder mantle + front stole tabard
    pb.add_cylinder(0.39, 0.25, 0.26, (0.0, 0.01, 1.80), (0.04, 0, 0), 0, segments=14, bevel=0.015, smooth=True)
    pb.add_box((0.20, 0.075, 1.08), (0.0, -0.255, 1.18), (-0.08, 0, 0), 4, bevel=0.010)

    # Sculpted double-walled pointed hood + dark stone recessed mask
    hood_rings = []
    for z, rx, ry, oy in (
        (1.90, 0.22, 0.22, 0.00),
        (2.08, 0.24, 0.25, -0.02),
        (2.26, 0.20, 0.22, 0.04),
        (2.44, 0.11, 0.13, 0.10),
        (2.55, 0.03, 0.04, 0.17),
    ):
        hood_rings.append([Vector((math.cos(2 * math.pi * s / 14) * rx, oy + math.sin(2 * math.pi * s / 14) * ry, z)) for s in range(14)])
    pb.add_loft(hood_rings, 0, cap_start=True, cap_end=True, smooth=True)
    # Recessed dark face slit glowing softly with amber echo light
    pb.add_sphere((0.125, 0.08, 0.135), (0.0, -0.155, 2.11), (0, 0, 0), 1, u_seg=10, v_seg=8)
    pb.add_box((0.13, 0.025, 0.026), (0.0, -0.22, 2.13), (0, 0, 0), 3, bevel=0.003)

    # Draped stone sleeve forearms reaching forward to cradle the chalice
    for sign in (-1.0, 1.0):
        pb.add_tube(
            [
                (sign * 0.31, 0.02, 1.72),
                (sign * 0.30, -0.22, 1.48),
                (sign * 0.16, -0.44, 1.44),
            ],
            [0.125, 0.110, 0.082],
            0,
            segments=10,
            smooth=True,
        )

    # Ornate brass chalice brimming with glowing amber ember flame!
    chal_x, chal_y, chal_z = 0.0, -0.46, 1.40
    pb.add_cylinder(0.115, 0.045, 0.06, (chal_x, chal_y, chal_z), (0, 0, 0), 2, segments=12, bevel=0.006)
    pb.add_cylinder(0.036, 0.042, 0.11, (chal_x, chal_y, chal_z + 0.08), (0, 0, 0), 2, segments=10)
    pb.add_cylinder(0.068, 0.165, 0.14, (chal_x, chal_y, chal_z + 0.19), (0, 0, 0), 2, segments=14, bevel=0.008)
    pb.add_torus(0.158, 0.015, (chal_x, chal_y, chal_z + 0.26), (0, 0, 0), 2, major_seg=14, minor_seg=5)
    # Sculpted glowing ember flame + tiny hovering spark
    pb.add_sphere((0.12, 0.12, 0.065), (chal_x, chal_y, chal_z + 0.26), (0, 0, 0), 3, u_seg=10, v_seg=5)
    pb.add_crystal((chal_x, chal_y, chal_z + 0.26), (0.04, -0.04, 1.0), 0.25, 0.085, 3, sides=6)
    pb.add_sphere(0.032, (chal_x, chal_y, chal_z + 0.56), (0, 0, 0), 3, u_seg=8, v_seg=5)

    pb.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 10. prop_mesa_mercader.glb — Wandering merchant table (cloth, potions, scales, lantern)
# Front faces Blender -Y (Godot +Z).
# ---------------------------------------------------------------------------

def build_prop_mesa_mercader() -> bpy.types.Object:
    clear_scene()
    m_oak = _m_oak("M_TableOak", "#623d24", "#311d0f", size=512, seed=311)
    m_cloth = make_prop_mat("M_MerchantCloth", "crimson_damask", "#641018", "#2d070c", rough_range=(0.74, 0.96), sheen=0.55, normal_strength=1.35, tex_size=512, seed=313)
    m_brass = _m_brass("M_MerchantBrass", "#d4a546", "#6b4c1d", size=256, seed=315)
    m_iron = _m_iron("M_MerchantIron", "#363a42", "#593725", size=256, seed=317)
    m_parch = make_prop_mat("M_ScrollParchment", "burlap_stitched", "#d8c499", "#9b845b", rough_range=(0.78, 0.96), normal_strength=0.65, tex_size=256, seed=319)
    m_ruby = make_emissive_mat("M_PotionRuby", "#ff3b58", strength=3.8, roughness=0.14)
    m_blue = make_emissive_mat("M_PotionBlue", "#36b8ff", strength=3.8, roughness=0.14)
    m_green = make_emissive_mat("M_PotionEmerald", "#3de88c", strength=3.6, roughness=0.14)
    m_gold = make_prop_mat("M_TableGold", "gold_sovereign", "#f4c442", "#9e6a1a", metallic=0.95, rough_range=(0.18, 0.34), tex_size=256, seed=321)
    m_amber = make_emissive_mat("M_TableLantern", "#ffbb44", strength=5.4, roughness=0.18)
    mats = [m_oak, m_cloth, m_brass, m_iron, m_parch, m_ruby, m_blue, m_green, m_gold, m_amber]

    root = make_empty("prop_mesa_mercader")
    pb = PartBuilder("MerchantTable", mats)

    top_z = 0.84
    # Thick beveled oak tabletop (2.14m x 0.96m) + apron skirt
    pb.add_box((2.14, 0.96, 0.085), (0.0, 0.0, top_z - 0.0425), (0, 0, 0), 0, bevel=0.012)
    pb.add_box((1.92, 0.78, 0.11), (0.0, 0.0, top_z - 0.13), (0, 0, 0), 0, bevel=0.0)

    # 4 turned legs + iron foot ferrules grounded at Z=0 + H-stretcher beam
    for sx in (-0.90, 0.90):
        for sy in (-0.34, 0.34):
            pb.add_cylinder(0.056, 0.056, 0.09, (sx, sy, 0.045), (0, 0, 0), 3, segments=6, bevel=0.0)
            pb.add_cylinder(0.048, 0.064, 0.69, (sx, sy, 0.43), (0, 0, 0), 0, segments=6, bevel=0.0)
        pb.add_box((0.068, 0.68, 0.068), (sx, 0.0, 0.22), (0, 0, 0), 0, bevel=0.0)
    pb.add_box((1.80, 0.08, 0.068), (0.0, 0.0, 0.22), (0, 0, 0), 0, bevel=0.0)

    # Draped woven crimson damask cloth runner hanging smoothly down front & back
    c_rings = []
    for y, z in (
        (-0.505, 0.42), (-0.495, 0.65), (-0.478, 0.855),
        (-0.22, 0.856), (0.22, 0.856),
        (0.478, 0.855), (0.495, 0.65), (0.505, 0.42),
    ):
        ring = []
        for s in range(7):
            x = -0.58 + s * (1.16 / 6.0)
            wave = 0.012 * math.sin(s * 1.9) * (1.0 if z < 0.84 else 0.0)
            ring.append(Vector((x, y + wave, z)))
        c_rings.append(ring)
    pb.add_loft(c_rings, 1, closed_ring=False, cap_start=False, cap_end=False, smooth=True, uv_scale=(1.0, 1.0))
    # Give cloth golden tassels along both draped bottom hems
    for side_y in (-0.505, 0.505):
        for tx in (-0.50, -0.25, 0.0, 0.25, 0.50):
            pb.add_cylinder(0.018, 0.008, 0.065, (tx, side_y, 0.39), (0, 0, 0), 2, segments=5)

    # --- Tabletop wares (seated cleanly at Z = 0.84..0.856) ---
    # 1. Three glowing potion flasks (ruby HP, cerulean mana, emerald elixir)
    for fx, fy, rad, col_i, h_body in (
        (-0.78, -0.16, 0.092, 5, 0.16),
        (-0.56, 0.04, 0.075, 6, 0.14),
        (-0.68, 0.22, 0.068, 7, 0.19),
    ):
        pb.add_sphere((rad, rad, rad * 0.88), (fx, fy, top_z + rad * 0.85), (0, 0, 0), col_i, u_seg=8, v_seg=5)
        pb.add_cylinder(rad * 0.34, rad * 0.38, h_body * 0.55, (fx, fy, top_z + rad * 1.65), (0, 0, 0), col_i, segments=6)
        pb.add_torus(rad * 0.38, 0.012, (fx, fy, top_z + rad * 1.98), (0, 0, 0), 2, major_seg=8, minor_seg=4)
        pb.add_cylinder(rad * 0.26, rad * 0.28, 0.048, (fx, fy, top_z + rad * 2.15), (0, 0, 0), 0, segments=6)

    # 2. Stacked rolled parchment scrolls tied with crimson ribbon
    for sx, sy, sz, rot_z in (
        (-0.22, -0.22, 0.892, 0.18),
        (-0.19, -0.12, 0.892, 0.12),
        (-0.20, -0.17, 0.942, 0.24),
    ):
        pb.add_cylinder(0.036, 0.036, 0.32, (sx, sy, sz), (0.0, math.pi / 2, rot_z), 4, segments=8)
        pb.add_torus(0.038, 0.008, (sx, sy, sz), (0.0, math.pi / 2, rot_z), 1, major_seg=8, minor_seg=4)

    # 3. Ornate brass balance scales (center-right)
    sc_x, sc_y = 0.22, -0.02
    sc_z = top_z + 0.016
    pb.add_cylinder(0.11, 0.072, 0.045, (sc_x, sc_y, sc_z + 0.022), (0, 0, 0), 2, segments=8, bevel=0.0)
    pb.add_cylinder(0.016, 0.013, 0.44, (sc_x, sc_y, sc_z + 0.26), (0, 0, 0), 2, segments=6)
    pb.add_box((0.46, 0.022, 0.022), (sc_x, sc_y, sc_z + 0.47), (0, 0.08, 0), 2, bevel=0.0)
    for sign, dz in ((-1.0, 0.018), (1.0, -0.018)):
        px = sc_x + sign * 0.21
        py = sc_y
        pz = sc_z + 0.26 + dz
        pb.add_cylinder(0.006, 0.006, 0.21, (px, py, pz + 0.105), (0, 0, 0), 2, segments=4)
        pb.add_cylinder(0.076, 0.095, 0.024, (px, py, pz), (0, 0, 0), 2, segments=8)
    pb.add_box((0.055, 0.032, 0.024), (sc_x + 0.21, sc_y, sc_z + 0.266), (0, 0, 0.3), 8, bevel=0.0)

    # 4. Small wooden coin tray + stacked gold coins
    pb.add_box((0.28, 0.20, 0.026), (0.64, -0.18, top_z + 0.013), (0, 0, -0.22), 0, bevel=0.0)
    for cx, cy, n in ((0.58, -0.16, 3), (0.66, -0.21, 2), (0.71, -0.13, 2)):
        for k in range(n):
            pb.add_cylinder(0.036, 0.036, 0.012, (cx, cy, top_z + 0.032 + k * 0.013), (0, 0, 0), 8, segments=8)

    # 5. Curved wrought-iron arch bracket & hanging amber lantern on right edge
    pb.add_box((0.12, 0.12, 0.04), (0.94, 0.18, top_z + 0.02), (0, 0, 0), 3, bevel=0.0)
    pb.add_tube(
        [(0.94, 0.18, top_z + 0.04), (0.94, 0.18, 1.48), (0.90, 0.10, 1.78), (0.76, -0.04, 1.88), (0.66, -0.08, 1.80)],
        [0.024, 0.022, 0.020, 0.018, 0.015],
        3,
        segments=5,
    )
    lx, ly, lz = 0.66, -0.08, 1.56
    pb.add_cylinder(0.009, 0.009, 0.16, (lx, ly, lz + 0.16), (0, 0, 0), 3, segments=5)
    pb.add_cylinder(0.115, 0.038, 0.068, (lx, ly, lz + 0.08), (0, 0, 0), 3, segments=6, smooth=False)
    pb.add_cylinder(0.082, 0.082, 0.15, (lx, ly, lz - 0.02), (0, 0, 0), 9, segments=6, smooth=False)
    pb.add_cylinder(0.095, 0.072, 0.042, (lx, ly, lz - 0.11), (0, 0, 0), 3, segments=6, smooth=False)

    pb.build_object((0.0, 0.0, 0.0), parent=root)
    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 11. prop_plataforma_ruina.glb — 3.2m x 3.2m x 0.55m jumpable dais + colliders
# Includes two clean convex colliders (-convcolonly) so Espacio jump climbs easily!
# ---------------------------------------------------------------------------

def build_prop_plataforma_ruina() -> bpy.types.Object:
    clear_scene()
    m_stone = _m_stone("M_DaisStone", "#5b6068", "#355032", size=512, seed=331)
    m_moss = _m_stone("M_DaisMoss", "#43593a", "#2b3b24", size=256, seed=333)
    m_inlay = make_prop_mat(
        "M_DaisInlay", "dais_inlay", "#595e66", "#354d30",
        rough_range=(0.56, 0.88), normal_strength=1.35,
        emissive_srgb="#48d8cc", emissive_strength=0.95, tex_size=512, seed=335,
    )
    mats = [m_stone, m_moss, m_inlay]

    root = make_empty("prop_plataforma_ruina")
    pb = PartBuilder("Dais", mats)

    # Lower tier 3.20m x 3.20m x 0.275m core + beveled perimeter flagstones
    pb.add_box((3.10, 3.10, 0.265), (0.0, 0.0, 0.1325), (0, 0, 0), 0, bevel=0.022)
    for i in range(4):
        off = -1.20 + i * 0.80
        pb.add_box((0.76, 0.34, 0.275), (off, -1.43, 0.1375), (0, 0, 0), 0, bevel=0.022)
        pb.add_box((0.76, 0.34, 0.275), (off, 1.43, 0.1375), (0, 0, 0), 0, bevel=0.022)
        pb.add_box((0.34, 0.76, 0.275), (-1.43, off, 0.1375), (0, 0, 0), 0, bevel=0.022)
        pb.add_box((0.34, 0.76, 0.275), (1.43, off, 0.1375), (0, 0, 0), 0, bevel=0.022)

    # Upper dais tier 2.56m x 2.56m (Z = 0.275..0.550m)
    pb.add_box((2.46, 2.46, 0.265), (0.0, 0.0, 0.408), (0, 0, 0), 0, bevel=0.020)
    for i in range(3):
        off = -0.82 + i * 0.82
        pb.add_box((0.79, 0.28, 0.275), (off, -1.14, 0.4125), (0, 0, 0), 0, bevel=0.020)
        pb.add_box((0.79, 0.28, 0.275), (off, 1.14, 0.4125), (0, 0, 0), 0, bevel=0.020)
        pb.add_box((0.28, 0.79, 0.275), (-1.14, off, 0.4125), (0, 0, 0), 0, bevel=0.020)
        pb.add_box((0.28, 0.79, 0.275), (1.14, off, 0.4125), (0, 0, 0), 0, bevel=0.020)

    # Top playable radial carved compass inlay slab flush at Z = 0.550m
    _add_unit_uv_quad(
        pb,
        [(-1.05, -1.05, 0.551), (1.05, -1.05, 0.551), (1.05, 1.05, 0.551), (-1.05, 1.05, 0.551)],
        mat_idx=2,
        smooth=False,
    )

    # Short weathered corner plinth nubs & mossy cushions seated on lower step corners
    for sx in (-1.38, 1.38):
        for sy in (-1.38, 1.38):
            pb.add_box((0.30, 0.30, 0.14), (sx, sy, 0.34), (0, 0, 0.04 * sx), 0, bevel=0.020)
            pb.add_sphere((0.18, 0.15, 0.05), (sx * 0.88, sy * 0.88, 0.29), (0, 0, 0.5), 1, u_seg=8, v_seg=4, smooth=False)

    pb.build_object((0.0, 0.0, 0.0), parent=root)

    # Exact walkable stepped convex colliders for Godot (-convcolonly!)
    col_low = PartBuilder("Col_StepLow-convcolonly", [m_stone])
    col_low.add_box((3.20, 3.20, 0.275), (0.0, 0.0, 0.1375), (0, 0, 0), 0)
    col_low.build_object((0.0, 0.0, 0.0), parent=root)

    col_top = PartBuilder("Col_StepTop-convcolonly", [m_stone])
    col_top.add_box((2.56, 2.56, 0.550), (0.0, 0.0, 0.275), (0, 0, 0), 0)
    col_top.build_object((0.0, 0.0, 0.0), parent=root)

    _ground_object_to_z0(root)
    return root


# ---------------------------------------------------------------------------
# 12. prop_detalles_suelo.glb — 4 named scatter child nodes (each grounded Y=0!)
# Children: Rubble, Mushrooms, Chain, Urns
# ---------------------------------------------------------------------------

def build_prop_detalles_suelo() -> bpy.types.Object:
    clear_scene()
    m_stone = _m_stone("M_DetailStone", "#4e535c", "#324c30", size=512, seed=341)
    m_mush_stem = make_prop_mat("M_MushStem", "burlap_stitched", "#c2bca6", "#7a7866", rough_range=(0.68, 0.90), normal_strength=0.9, tex_size=256, seed=343)
    m_mush_cap = make_prop_mat(
        "M_MushCap", "biolum_cap", "#1e9ca8", "#8afff5",
        rough_range=(0.30, 0.62), normal_strength=1.0,
        emissive_srgb="#3cf5e6", emissive_strength=4.5, tex_size=256, seed=345,
    )
    m_chain = _m_iron("M_ChainRust", "#38363a", "#6e3d22", size=256, seed=347)
    m_urn = make_prop_mat("M_AmphoraClay", "terracotta", "#8c5238", "#4d2a1d", rough_range=(0.62, 0.90), normal_strength=1.25, tex_size=512, seed=349)
    mats = [m_stone, m_mush_stem, m_mush_cap, m_chain, m_urn]

    root = make_empty("prop_detalles_suelo")

    # Child 1: Rubble (mossy rocks + snapped masonry brick + pebbles)
    rubble = PartBuilder("Rubble", mats)
    for rx, ry, rz, sx, sy, sz, rot in (
        (-0.18, 0.04, 0.14, 0.24, 0.19, 0.16, (0.2, 0.4, 0.3)),
        (0.16, -0.10, 0.10, 0.18, 0.15, 0.12, (-0.3, 0.1, 1.1)),
        (0.05, 0.20, 0.07, 0.14, 0.11, 0.08, (0.1, -0.2, 0.7)),
        (-0.28, -0.18, 0.05, 0.09, 0.08, 0.06, (0.3, 0.2, 0.1)),
        (0.28, 0.12, 0.04, 0.08, 0.07, 0.05, (-0.2, 0.4, 0.9)),
    ):
        rubble.add_sphere((sx, sy, sz), (rx, ry, rz), rot, 0, u_seg=7, v_seg=5, smooth=False)
    rubble.add_box((0.30, 0.15, 0.11), (0.04, 0.02, 0.055), (0.05, -0.06, 0.48), 0, bevel=0.015)
    rubble.add_box((0.16, 0.12, 0.09), (-0.08, -0.22, 0.045), (0.0, 0.12, -0.35), 0, bevel=0.012)
    r_obj = rubble.build_object((0.0, 0.0, 0.0), parent=root)
    r_lo = min(v.co.z for v in r_obj.data.vertices)
    for v in r_obj.data.vertices:
        v.co.z -= r_lo
    r_obj.location = Vector((-1.45, 0.0, 0.0))

    # Child 2: Mushrooms (mossy rock tuft + 5 curved bioluminescent cave mushrooms)
    mush = PartBuilder("Mushrooms", mats)
    mush.add_sphere((0.28, 0.25, 0.08), (0.0, 0.0, 0.06), (0, 0, 0.3), 0, u_seg=8, v_seg=4, smooth=False)
    for mx, my, mh, r_cap, tx, ty in (
        (0.0, 0.0, 0.44, 0.165, 0.12, -0.08),
        (-0.15, 0.08, 0.32, 0.118, -0.24, 0.10),
        (0.16, -0.06, 0.28, 0.108, 0.22, -0.14),
        (-0.07, -0.14, 0.20, 0.078, -0.14, -0.22),
        (0.10, 0.13, 0.18, 0.072, 0.18, 0.20),
    ):
        top_x = mx + tx * mh
        top_y = my + ty * mh
        mush.add_tube(
            [(mx, my, 0.05), (mx + tx * mh * 0.35, my + ty * mh * 0.35, mh * 0.55), (top_x, top_y, mh)],
            [r_cap * 0.24, r_cap * 0.17, r_cap * 0.15],
            1,
            segments=7,
            smooth=True,
        )
        mush.add_cylinder(r_cap, r_cap * 0.24, r_cap * 0.55, (top_x, top_y, mh + r_cap * 0.14), (ty * 0.9, -tx * 0.9, 0.0), 2, segments=10, smooth=True)
    m_obj = mush.build_object((0.0, 0.0, 0.0), parent=root)
    m_lo = min(v.co.z for v in m_obj.data.vertices)
    for v in m_obj.data.vertices:
        v.co.z -= m_lo
    m_obj.location = Vector((-0.48, 0.0, 0.0))

    # Child 3: Chain (hanging rusted iron chain, bottom shackle grounded at Z=0, total ~2.12m tall)
    chain = PartBuilder("Chain", mats)
    chain.add_torus(0.085, 0.022, (0.0, 0.0, 0.10), (math.pi / 2, 0, 0), 3, major_seg=12, minor_seg=5)
    for i in range(9):
        lz = 0.28 + i * 0.195
        rot_z = (math.pi / 2) if (i % 2 == 1) else 0.0
        # Oval forged link via scaled torus vertices
        link_rings = []
        for s in range(12):
            th = 2.0 * math.pi * s / 12.0
            rx_c, rz_c = math.cos(th) * 0.068, math.sin(th) * 0.118
            ring = []
            for j in range(5):
                ph = 2.0 * math.pi * j / 5.0
                r_maj = 1.0 + (0.022 * math.cos(ph)) / 0.08
                lx = rx_c * r_maj
                ly = 0.022 * math.sin(ph)
                lz_l = rz_c * r_maj
                cx = lx * math.cos(rot_z) - ly * math.sin(rot_z)
                cy = lx * math.sin(rot_z) + ly * math.cos(rot_z)
                ring.append(Vector((cx, cy, lz + lz_l)))
            link_rings.append(ring)
        link_rings.append(link_rings[0])
        chain.add_loft(link_rings, 3, cap_start=False, cap_end=False, smooth=True)
    # Ceiling anchor bracket collar at top
    chain.add_box((0.20, 0.20, 0.06), (0.0, 0.0, 2.05), (0, 0, 0), 3, bevel=0.008)
    c_obj = chain.build_object((0.0, 0.0, 0.0), parent=root)
    c_lo = min(v.co.z for v in c_obj.data.vertices)
    for v in c_obj.data.vertices:
        v.co.z -= c_lo
    c_obj.location = Vector((0.48, 0.0, 0.0))

    # Child 4: Urns (tall upright twin-handled amphora + smaller tipped cracked urn)
    urns = PartBuilder("Urns", mats)
    # Upright amphora
    u_rings = []
    for z, rad in (
        (0.0, 0.11), (0.08, 0.14), (0.28, 0.23), (0.48, 0.21),
        (0.60, 0.095), (0.72, 0.105), (0.76, 0.145),
    ):
        u_rings.append([Vector((-0.14 + math.cos(2 * math.pi * s / 12) * rad, math.sin(2 * math.pi * s / 12) * rad, z)) for s in range(12)])
    urns.add_loft(u_rings, 4, cap_start=True, cap_end=True, smooth=True, uv_scale=(2.0, 1.0))
    for sign in (-1.0, 1.0):
        urns.add_tube(
            [(-0.14 + sign * 0.10, 0.0, 0.68), (-0.14 + sign * 0.24, 0.0, 0.60), (-0.14 + sign * 0.20, 0.0, 0.44)],
            [0.022, 0.020, 0.024],
            4,
            segments=6,
        )
    # Smaller tipped urn resting cleanly on ground beside it
    rot_m = Matrix.Translation((0.26, -0.06, 0.165)) @ Euler((1.18, 0.35, -0.45), "XYZ").to_matrix().to_4x4()
    t_rings = []
    for z, rad in ((-0.18, 0.08), (-0.04, 0.155), (0.10, 0.14), (0.20, 0.072), (0.26, 0.098)):
        t_rings.append([rot_m @ Vector((math.cos(2 * math.pi * s / 10) * rad, math.sin(2 * math.pi * s / 10) * rad, z)) for s in range(10)])
    urns.add_loft(t_rings, 4, cap_start=True, cap_end=True, smooth=True)
    u_obj = urns.build_object((0.0, 0.0, 0.0), parent=root)
    u_lo = min(v.co.z for v in u_obj.data.vertices)
    for v in u_obj.data.vertices:
        v.co.z -= u_lo
    u_obj.location = Vector((1.45, 0.0, 0.0))

    return root


# ---------------------------------------------------------------------------
# Registry & Studio EEVEE Contact Sheet Renderer
# ---------------------------------------------------------------------------

BUILDERS = [
    ("prop_cofre", build_prop_cofre),
    ("prop_moneda", build_prop_moneda),
    ("prop_portal", build_prop_portal),
    ("prop_maniqui", build_prop_maniqui),
    ("prop_portcullis", build_prop_portcullis),
    ("prop_barril_brasa", build_prop_barril_brasa),
    ("prop_caja_madera", build_prop_caja_madera),
    ("prop_resonador_cristal", build_prop_resonador_cristal),
    ("prop_estatua_eco", build_prop_estatua_eco),
    ("prop_mesa_mercader", build_prop_mesa_mercader),
    ("prop_plataforma_ruina", build_prop_plataforma_ruina),
    ("prop_detalles_suelo", build_prop_detalles_suelo),
]


def render_contact_sheet(out_png: Path, exported_paths: list[Path]):
    """Import all 12 exported GLBs into a clean dark-stone studio grid and render EEVEE sheet."""
    clear_scene()
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1440
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.view_settings.exposure = 0.05

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.025, 0.028, 0.040, 1.0)
        bg.inputs["Strength"].default_value = 0.25

    # Deep dark slate studio floor so contact shadows & emissive bounce POP!
    floor_m = bpy.data.materials.new("StudioFloor")
    fbsdf = floor_m.node_tree.nodes.get("Principled BSDF")
    fbsdf.inputs["Base Color"].default_value = (0.032, 0.035, 0.044, 1.0)
    fbsdf.inputs["Roughness"].default_value = 0.62
    fpb = PartBuilder("StudioFloor", [floor_m])
    fpb.add_box((36.0, 28.0, 0.2), (0.0, 0.0, -0.1), (0, 0, 0), 0)
    fpb.build_object()

    # Deliberate non-occluding studio grid: TALL props in BACK row, MEDIUM in MID, LOW/WIDE in FRONT!
    placements = {
        # Back row (Y = +5.8)
        "prop_portcullis": (-6.6, 5.8, 0.78),
        "prop_portal": (-1.5, 5.8, 1.0),
        "prop_estatua_eco": (2.9, 5.8, 1.0),
        "prop_resonador_cristal": (6.6, 5.8, 1.0),
        # Middle row (Y = +0.5)
        "prop_cofre": (-6.2, 0.5, 1.35),
        "prop_moneda": (-2.4, 0.5, 3.1),
        "prop_maniqui": (1.4, 0.5, 1.0),
        "prop_barril_brasa": (4.6, 0.5, 1.25),
        "prop_caja_madera": (7.3, 0.5, 1.15),
        # Front row (Y = -4.6)
        "prop_mesa_mercader": (-5.8, -4.6, 1.15),
        "prop_plataforma_ruina": (-0.6, -4.6, 0.90),
        "prop_detalles_suelo": (5.4, -4.6, 1.05),
    }
    for glb in exported_paths:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        added = [o for o in bpy.data.objects if o not in before]
        for o in added:
            if o.name.endswith("-convcolonly"):
                o.hide_render = True
        top_roots = [o for o in added if o.parent is None]
        px, py, scale_mul = placements.get(glb.stem, (0.0, 0.0, 1.0))
        for tr in top_roots:
            tr.location.x += px
            tr.location.y += py
            tr.scale *= scale_mul

    # Dramatic warm-key / cool-fill / rim studio lighting (lets emissives & bevels SHINE!)
    def add_area(name, loc, rot, color, energy, size):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.color = color
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = rot
        scene.collection.objects.link(lo)

    add_area("Key", (-9.5, -13.0, 10.5), (0.90, 0.0, -0.52), (1.0, 0.86, 0.68), 3800.0, 7.0)
    add_area("Fill", (12.0, -9.0, 7.0), (1.02, 0.0, 0.72), (0.50, 0.72, 1.0), 1400.0, 9.0)
    add_area("Rim", (0.0, 15.0, 9.5), (-1.05, 0.0, 0.0), (0.72, 0.56, 1.0), 3400.0, 14.0)

    # Wide front-3/4 elevated camera framing ALL 12 props with generous margins
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 38.0
    cam = bpy.data.objects.new("Cam", cam_d)
    cam.location = (0.0, -21.8, 11.4)
    direction = Vector((0.0, 0.4, 0.8)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam

    out_png.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] Rendered {out_png} ({out_png.stat().st_size:,} bytes)")


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--preview", type=str, default=str(DEFAULT_PREVIEW))
    ap.add_argument("--no-preview", action="store_true")
    return ap.parse_args(argv)


def _safe_export_glb(out_path: str, root: bpy.types.Object):
    """Export to a temp file and atomically replace to avoid transient Windows scan locks."""
    import time
    tmp_path = out_path + ".tmp.glb"
    export_godot_glb(tmp_path, root)
    for attempt in range(5):
        try:
            os.replace(tmp_path, out_path)
            return
        except PermissionError:
            time.sleep(0.35 * (attempt + 1))
    os.replace(tmp_path, out_path)


def main() -> int:
    args = parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    only_set = set(args.only) if args.only else None
    exported: list[Path] = []
    for name, fn in BUILDERS:
        if only_set and name not in only_set:
            continue
        root = fn()
        lo, hi, tris = asset_bounds_world(root)
        out_path = OUT_DIR / f"{name}.glb"
        _safe_export_glb(str(out_path), root)
        print(
            f"[STAT] {name:<24s} tris={tris:5d} "
            f"Blender_size=({hi.x - lo.x:.2f},{hi.y - lo.y:.2f},{hi.z - lo.z:.2f}) "
            f"Z=[{lo.z:.3f},{hi.z:.3f}]"
        )
        exported.append(out_path)

    if not args.no_preview:
        all_glbs = [OUT_DIR / f"{name}.glb" for name, _ in BUILDERS if (OUT_DIR / f"{name}.glb").exists()]
        render_contact_sheet(Path(args.preview), all_glbs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
