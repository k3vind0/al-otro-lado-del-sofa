"""Build all 22 v3 Studio-Quality 3D assets (13 chars + 9 weapons) in Blender 5.3.

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 \
      --python blender/build_characters.py -- --preview-dir <dir>

NOTE: Does NOT touch assets/models/props/ (owned by prop-details-3d in v3).
Convention (Blender Z-up, +Y forward -> Godot Y-up, -Z forward):
  Characters stand EXACTLY on Z=0.0 facing +Y; right hand is +X; WeaponMount is child of ArmR.
  Weapons have grip at (0,0,0), barrel pointing along +Y (Godot -Z), sight rail on +Z (Godot +Y).
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from pbr_craft import (
    PartBuilder,
    asset_bounds_world,
    clear_scene as pbr_clear_scene,
    export_godot_glb,
    make_emissive_mat,
    make_empty,
    make_pbr_mat,
)

_AUTO_CLEAR = True


def clear_scene():
    if _AUTO_CLEAR:
        pbr_clear_scene()


# ---------------------------------------------------------------------------
# Shared Studio PBR Material Library (384-512px packed BC + MR + Normal)
# ---------------------------------------------------------------------------

def _mat_void_face():
    return make_pbr_mat("M_VoidFace", "void_obsidian", "#1a1824", "#100f18", rough_range=(0.76, 0.94), seed=91)


def _mat_brass():
    return make_pbr_mat("M_Brass", "hammered_metal", "#d1a652", "#6e4f20", metallic=0.94, rough_range=(0.20, 0.44), seed=12)


def _mat_copper():
    return make_pbr_mat("M_Copper", "hammered_metal", "#c9744d", "#5c311f", metallic=0.93, rough_range=(0.22, 0.46), seed=24)


def _mat_iron():
    return make_pbr_mat("M_DarkIron", "hammered_metal", "#525864", "#242830", metallic=0.90, rough_range=(0.28, 0.56), seed=33)


def _mat_silver():
    return make_pbr_mat("M_Silver", "hammered_metal", "#ccd4de", "#6e7885", metallic=0.96, rough_range=(0.15, 0.34), seed=44)


def _mat_black_silver():
    return make_pbr_mat("M_BlackSilver", "hammered_metal", "#636a7a", "#2a2e3d", metallic=0.94, rough_range=(0.18, 0.38), seed=55)


def _mat_walnut():
    return make_pbr_mat("M_Walnut", "wood_grain", "#613e28", "#2d1a10", rough_range=(0.44, 0.74), seed=61)


def _mat_mahogany():
    return make_pbr_mat("M_Mahogany", "wood_grain", "#702f28", "#341412", rough_range=(0.42, 0.70), seed=67)


def _mat_leather():
    return make_pbr_mat("M_Leather", "leather", "#473226", "#211610", rough_range=(0.42, 0.72), seed=73)


def _mat_boot():
    return make_pbr_mat("M_BootSlate", "leather", "#312d35", "#19171c", rough_range=(0.48, 0.76), seed=77)


def _mat_bone():
    return make_pbr_mat("M_Bone", "bone_horn", "#d6cab0", "#6c5f48", rough_range=(0.42, 0.72), seed=82)


def _mat_rope():
    return make_pbr_mat("M_Rope", "tattered_cloth", "#9b8157", "#524129", rough_range=(0.82, 0.96), seed=88)


# ---------------------------------------------------------------------------
# Sub-component Builders
# ---------------------------------------------------------------------------

def _add_boot_leg(
    pb: PartBuilder, side: float, hip_z: float, trouser_mat: int, boot_mat: int,
    buckle_mat: int | None = None, width_scale: float = 1.0, knee_pad: bool = False,
):
    x = side * 0.105 * width_scale
    pb.add_tube(
        [(x, 0.0, hip_z + 0.04), (x * 1.02, 0.015, hip_z * 0.56), (x * 1.04, 0.00, 0.20)],
        [(0.072 * width_scale, 0.076), (0.061 * width_scale, 0.065), (0.054 * width_scale, 0.058)],
        trouser_mat, segments=14,
    )
    if knee_pad:
        pb.add_sphere((0.048 * width_scale, 0.032, 0.055), (x * 1.02, 0.060, hip_z * 0.58), (0, 0, 0), boot_mat, u_seg=10, v_seg=8)
    # Turned boot cuff + vertical lace ridge + thick lug sole EXACTLY at Z=0.0
    pb.add_cylinder(0.060 * width_scale, 0.066 * width_scale, 0.055, (x * 1.04, 0.0, 0.20), (0, 0, 0), boot_mat, segments=14, bevel=0.008)
    pb.add_tube(
        [(x * 1.04, 0.0, 0.19), (x * 1.04, 0.01, 0.10), (x * 1.04, 0.025, 0.054)],
        [(0.057 * width_scale, 0.059), (0.053 * width_scale, 0.060), (0.055 * width_scale, 0.066)],
        boot_mat, segments=14,
    )
    pb.add_box((0.104 * width_scale, 0.188, 0.064), (x * 1.04, 0.056, 0.048), (0, 0, 0), boot_mat, bevel=0.018, bevel_segments=2, smooth=True)
    # Lugged sole & heel grounded strictly at Z=0.0
    pb.add_box((0.112 * width_scale, 0.198, 0.026), (x * 1.04, 0.056, 0.013), (0, 0, 0), boot_mat, bevel=0.005, smooth=False)
    if buckle_mat is not None:
        pb.add_box((0.028, 0.018, 0.028), (x * 1.04 + side * 0.055 * width_scale, 0.02, 0.185), (0, 0, 0), buckle_mat, bevel=0.004)
        pb.add_box((0.018, 0.016, 0.018), (x * 1.04, 0.062, 0.135), (0, 0, 0), buckle_mat, bevel=0.003)


def _add_hood(
    pb: PartBuilder, center: tuple[float, float, float], scale: float,
    cloak_mat: int, face_mat: int, eye_mat: int, *,
    point_back: float = 0.22, point_up: float = 0.15,
    eye_slit: bool = False, eye_spacing: float = 0.050, eye_z_off: float = 0.0, eye_scale: float = 1.0,
    trim_mat: int | None = None,
):
    cx, cy, cz = center
    pb.add_sphere((0.116 * scale, 0.114 * scale, 0.132 * scale), (cx, cy + 0.015 * scale, cz), (0, 0, 0), face_mat, u_seg=16, v_seg=12)
    ey = cy + 0.120 * scale
    ez = cz + 0.012 * scale + eye_z_off
    for side in (-1.0, 1.0):
        ex = cx + side * eye_spacing * scale
        if eye_slit:
            pb.add_box((0.034 * scale * eye_scale, 0.013 * scale, 0.011 * scale * eye_scale), (ex, ey, ez), (0, side * 0.18, -side * 0.12), eye_mat, bevel=0.002, smooth=True)
        else:
            pb.add_sphere((0.015 * scale * eye_scale, 0.010 * scale, 0.017 * scale * eye_scale), (ex, ey, ez), (0, 0, 0), eye_mat, u_seg=10, v_seg=8)
    profile = [
        (0.0, -0.22 - point_back, 0.03 + point_up, 0.024, 0.022),
        (0.0, -0.17 - point_back * 0.52, 0.06 + point_up * 0.52, 0.082, 0.088),
        (0.0, -0.09, 0.05, 0.144, 0.158),
        (0.0, 0.00, 0.03, 0.170, 0.180),
        (0.0, 0.08, 0.02, 0.168, 0.176),
        (0.0, 0.150, 0.00, 0.150, 0.154),
    ]
    n_s = 22
    rings = []
    for idx, (ox, oy, oz, rx, rz) in enumerate(profile):
        ring = []
        for s in range(n_s):
            a = 2.0 * math.pi * s / n_s
            crease = 0.008 * math.cos(a * 5.0) * (1.0 - idx / 6.0)
            px = cx + ox + math.cos(a) * (rx + crease) * scale
            pz = cz + oz + math.sin(a) * (rz + crease) * scale
            py = cy + oy * scale
            if idx == len(profile) - 1:
                peak = max(0.0, math.sin(a))
                py += (0.048 * peak - 0.015 * (1.0 - peak)) * scale
                pz -= 0.024 * (1.0 - peak) * scale
            if math.sin(a) < -0.55 and idx >= 2:
                pz = max(pz, cz - 0.14 * scale)
            ring.append(Vector((px, py, pz)))
        rings.append(ring)
    last = rings[-1]
    rings.append([Vector((cx + (p.x - cx) * 0.84, p.y - 0.04 * scale, cz + (p.z - cz) * 0.82)) for p in last])
    rings.append([Vector((cx + (p.x - cx) * 0.72, p.y - 0.13 * scale, cz + (p.z - cz) * 0.72)) for p in last])
    pb.add_loft(rings, cloak_mat, cap_start=True, cap_end=False, smooth=True, uv_scale=(2.2, 1.8))
    if trim_mat is not None:
        pb.add_torus(0.156 * scale, 0.010 * scale, (cx, cy + 0.145 * scale, cz + 0.005 * scale), (math.pi / 2 + 0.18, 0, 0), trim_mat, major_seg=22, minor_seg=6, arc=math.pi * 1.4)


def _add_lantern(pb: PartBuilder, pos: tuple[float, float, float], metal_mat: int, glow_mat: int, scale: float = 1.0, spikes: bool = False):
    x, y, z = pos
    pb.add_torus(0.024 * scale, 0.005 * scale, (x, y, z + 0.092 * scale), (math.pi / 2, 0, 0), metal_mat, major_seg=12, minor_seg=6)
    pb.add_cylinder(0.058 * scale, 0.020 * scale, 0.044 * scale, (x, y, z + 0.060 * scale), (0, 0, 0), metal_mat, segments=8, bevel=0.003, smooth=False)
    pb.add_cylinder(0.036 * scale, 0.032 * scale, 0.088 * scale, (x, y, z), (0, 0, 0), glow_mat, segments=10, smooth=True)
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        bx = x + math.cos(ang) * 0.046 * scale
        by = y + math.sin(ang) * 0.046 * scale
        pb.add_cylinder(0.006 * scale, 0.006 * scale, 0.096 * scale, (bx, by, z), (0, 0, 0), metal_mat, segments=6, smooth=False)
        if spikes:
            pb.add_crystal((bx, by, z - 0.05 * scale), (math.cos(ang) * 0.3, math.sin(ang) * 0.3, -1.0), 0.048 * scale, 0.009 * scale, metal_mat, sides=4)
    pb.add_cylinder(0.048 * scale, 0.054 * scale, 0.022 * scale, (x, y, z - 0.050 * scale), (0, 0, 0), metal_mat, segments=8, bevel=0.003, smooth=False)


# ---------------------------------------------------------------------------
# 1. HEROES & NPCs (7 articulated characters)
# ---------------------------------------------------------------------------

def build_hero_nilo() -> bpy.types.Object:
    clear_scene()
    m_coat = make_pbr_mat("M_NiloCoat", "cloth_weave", "#c9983a", "#78501a", rough_range=(0.62, 0.88), sheen=0.45, seed=101)
    m_scarf = make_pbr_mat("M_NiloScarf", "tattered_cloth", "#3b414d", "#1f232c", rough_range=(0.76, 0.95), sheen=0.55, seed=102)
    m_boots = _mat_boot()
    m_brass = _mat_brass()
    m_leather = _mat_leather()
    m_rope = _mat_rope()
    m_face = _mat_void_face()
    m_eye = make_emissive_mat("M_NiloEye", "#fff0c8", strength=3.4)
    m_lantern = make_emissive_mat("M_NiloLantern", "#ffae3d", strength=4.2)
    mats = [m_coat, m_scarf, m_boots, m_brass, m_leather, m_rope, m_face, m_eye, m_lantern]

    root = make_empty("hero_nilo")

    body = PartBuilder("Body", mats)
    # Sculpted pleated ochre raincoat with storm collar
    body.add_tattered_shell(
        (0.0, 0.0), 0.34, 0.86,
        lambda t, a: (0.25 - 0.095 * t + 0.024 * math.cos(a * 6.0) * (1.0 - t)) * (1.10 if abs(math.cos(a)) > 0.45 else 0.90),
        0, segments=28, rings=9, thickness=0.026,
        tatter_fn=lambda a: 0.020 * (0.5 + 0.5 * math.sin(a * 5.0)),
    )
    # Upturned storm lapel collar
    body.add_tattered_shell((0.0, 0.0), 0.78, 0.90, lambda t, a: 0.165 + 0.03 * t, 0, segments=22, rings=4, thickness=0.016)
    # Front rain flap & brass buttons
    body.add_box((0.056, 0.028, 0.44), (0.0, 0.172, 0.59), (-0.12, 0, 0), 0, bevel=0.008, smooth=True)
    for bz in (0.46, 0.55, 0.64, 0.73):
        body.add_cylinder(0.016, 0.016, 0.018, (0.0, 0.194 - (bz - 0.46) * 0.12, bz), (math.pi / 2, 0, 0), 3, segments=12)
    # Heavy leather belt + brass buckle + crossbody satchel + COILED CLIMBING ROPE at right-back hip!
    body.add_cylinder(0.176, 0.186, 0.050, (0.0, 0.0, 0.58), (0, 0, 0), 4, segments=20, bevel=0.006)
    body.add_box((0.064, 0.034, 0.056), (0.0, 0.180, 0.58), (0, 0, 0), 3, bevel=0.006)
    body.add_torus(0.168, 0.016, (0.0, 0.01, 0.64), (0.10, 0.68, 0.0), 4, major_seg=24, minor_seg=8)
    body.add_box((0.082, 0.135, 0.125), (-0.215, -0.05, 0.45), (0.06, 0.22, 0.1), 4, bevel=0.014, smooth=True)
    body.add_box((0.026, 0.042, 0.032), (-0.252, -0.04, 0.45), (0, 0.2, 0), 3, bevel=0.004)
    # Coiled rope hung at rear-right hip
    body.add_rope_coil((0.185, -0.145, 0.50), (0.15, math.pi / 2, -0.35), 0.072, 0.012, 3, 5)
    # Detailed waist brass cage-lantern hanging visible at left-front hip!
    body.add_chain((-0.18, 0.16, 0.57), (-0.19, 0.18, 0.51), 3, 0.010, 0.003, 3)
    _add_lantern(body, (-0.19, 0.18, 0.44), 3, 8, scale=1.22)
    # Thick charcoal knit scarf wrapped around neck + twin trailing fringed tails
    body.add_torus(0.148, 0.048, (0.0, 0.0, 0.85), (0.08, 0.0, 0.0), 1, major_seg=24, minor_seg=10)
    body.add_tube([(0.05, -0.14, 0.84), (0.10, -0.23, 0.68), (0.12, -0.30, 0.47)], [(0.046, 0.018), (0.058, 0.016), (0.066, 0.014)], 1, segments=12)
    body.add_tube([(-0.04, -0.14, 0.82), (-0.09, -0.21, 0.68), (-0.12, -0.25, 0.54)], [(0.040, 0.016), (0.048, 0.015), (0.054, 0.012)], 1, segments=12)
    body.build_object((0.0, 0.0, 0.56), parent=root)

    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.01, 0.99), 1.08, 0, 6, 7, point_back=0.23, point_up=0.14, eye_scale=0.92, trim_mat=3)
    head.build_object((0.0, 0.0, 0.86), parent=root)

    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.16, 0.0, 0.78), (-0.23, 0.02, 0.62), (-0.25, 0.07, 0.49)], [(0.066, 0.068), (0.058, 0.060), (0.066, 0.068)], 0, segments=14)
    arm_l.add_torus(0.062, 0.010, (-0.248, 0.062, 0.505), (0.35, 0, 0), 3, major_seg=14, minor_seg=6)
    arm_l.add_sphere(0.042, (-0.25, 0.088, 0.46), (0, 0, 0), 2, u_seg=12, v_seg=8)
    arm_l.build_object((-0.16, 0.0, 0.78), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.16, 0.0, 0.78), (0.24, 0.06, 0.64), (0.26, 0.19, 0.59)], [(0.066, 0.068), (0.058, 0.060), (0.066, 0.068)], 0, segments=14)
    arm_r.add_sphere(0.044, (0.26, 0.225, 0.59), (0, 0, 0), 2, u_seg=12, v_seg=8)
    arm_r_obj = arm_r.build_object((0.16, 0.0, 0.78), parent=root)
    make_empty("WeaponMount", (0.26, 0.26, 0.60), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.36, 1, 2, 3, knee_pad=True)
    leg_l.build_object((-0.105, 0.0, 0.36), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.36, 1, 2, 3, knee_pad=True)
    leg_r.build_object((0.105, 0.0, 0.36), parent=root)
    return root


def build_hero_sera() -> bpy.types.Object:
    clear_scene()
    m_coat = make_pbr_mat("M_SeraCoat", "gold_embroidery", "#36405b", "#1e2438", rough_range=(0.60, 0.86), sheen=0.45, seed=111)
    m_scarf = make_pbr_mat("M_SeraScarf", "tattered_cloth", "#a62b30", "#521316", rough_range=(0.74, 0.94), sheen=0.55, seed=112)
    m_mask = make_pbr_mat("M_SeraMask", "porcelain", "#e3dacb", "#c49a3a", rough_range=(0.14, 0.38), coat=0.72, tex_size=512, seed=113)
    m_bronze = _mat_copper()
    m_leather = _mat_leather()
    m_boots = _mat_boot()
    m_silver = _mat_silver()
    m_face = _mat_void_face()
    m_eye = make_emissive_mat("M_SeraEye", "#ffa726", strength=3.8)
    mats = [m_coat, m_scarf, m_mask, m_bronze, m_leather, m_boots, m_silver, m_face, m_eye]

    root = make_empty("hero_sera")

    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.28, 0.85,
        lambda t, a: (0.24 - 0.095 * t + 0.022 * math.cos(a * 6.0) * (1.0 - t)) * (1.08 if abs(math.cos(a)) > 0.45 else 0.88),
        0, segments=28, rings=9, thickness=0.024,
        tatter_fn=lambda a: 0.044 * max(0.0, math.cos(a * 3.0)) + 0.012,
    )
    body.add_tattered_shell(
        (0.0, -0.01), 0.68, 0.86,
        lambda t, a: (0.235 - 0.08 * t) * (1.08 if abs(math.cos(a)) > 0.4 else 0.90),
        0, segments=24, rings=6, thickness=0.018,
        tatter_fn=lambda a: 0.028 * (0.5 + 0.5 * math.sin(a * 7.0)),
    )
    # Riveted light bronze shoulder pauldrons
    for side in (-1.0, 1.0):
        body.add_sphere((0.088, 0.098, 0.056), (side * 0.20, 0.0, 0.81), (0, side * 0.35, 0), 3, u_seg=12, v_seg=8)
    body.add_cylinder(0.028, 0.028, 0.022, (0.0, 0.17, 0.79), (math.pi / 2, 0, 0), 3, segments=12)
    body.add_cylinder(0.168, 0.174, 0.054, (0.0, 0.0, 0.56), (0, 0, 0), 4, segments=20)
    body.add_box((0.058, 0.032, 0.054), (0.0, 0.172, 0.56), (0, 0, 0), 3, bevel=0.005)
    body.add_torus(0.172, 0.016, (0.0, 0.01, 0.66), (0.08, -0.66, 0.0), 4, major_seg=22, minor_seg=7)
    # Twin hip daggers with silver hilts!
    for side in (-1.0, 1.0):
        body.add_cylinder(0.012, 0.024, 0.26, (side * 0.195, -0.05, 0.44), (0.55, -side * 0.28, 0.0), 4, segments=8)
        body.add_box((0.056, 0.020, 0.018), (side * 0.17, 0.02, 0.545), (0.55, -side * 0.28, 0.0), 6, bevel=0.003)
        body.add_cylinder(0.010, 0.010, 0.075, (side * 0.155, 0.045, 0.58), (0.55, -side * 0.28, 0.0), 3, segments=8)
    # Layered tattered crimson scarf flowing behind left shoulder
    body.add_torus(0.138, 0.042, (0.0, 0.0, 0.85), (0.08, 0, 0), 1, major_seg=22, minor_seg=10)
    body.add_tube([(-0.07, -0.11, 0.84), (-0.19, -0.24, 0.72), (-0.25, -0.37, 0.54), (-0.21, -0.46, 0.36)], [(0.056, 0.016), (0.078, 0.014), (0.068, 0.012), (0.028, 0.008)], 1, segments=12)
    body.add_tube([(0.06, -0.12, 0.83), (0.13, -0.25, 0.67), (0.18, -0.33, 0.48)], [(0.044, 0.015), (0.052, 0.012), (0.026, 0.008)], 1, segments=12)
    body.build_object((0.0, 0.0, 0.56), parent=root)

    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, -0.01, 0.99), 1.02, 0, 7, 8, point_back=0.26, point_up=0.16, eye_slit=True, eye_spacing=0.046, eye_z_off=0.01)
    # Sculpted heart-tapered porcelain mask with golden hairline crack
    head.add_sphere((0.104, 0.062, 0.132), (0.0, 0.095, 0.985), (-0.08, 0, 0), 2, u_seg=20, v_seg=14)
    for side in (-1.0, 1.0):
        head.add_box((0.038, 0.015, 0.011), (side * 0.046, 0.150, 1.008), (0, side * 0.22, -side * 0.16), 8, bevel=0.002)
    head.add_torus(0.084, 0.012, (0.0, 0.115, 1.09), (1.35, 0, 0), 3, major_seg=18, minor_seg=6, arc=math.pi)
    head.build_object((0.0, 0.0, 0.86), parent=root)

    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.16, 0.0, 0.78), (-0.23, 0.01, 0.61), (-0.24, 0.08, 0.47)], [(0.056, 0.058), (0.046, 0.048), (0.048, 0.050)], 0, segments=14)
    arm_l.add_cylinder(0.049, 0.044, 0.095, (-0.238, 0.06, 0.51), (0.35, 0.0, 0.0), 3, segments=12, bevel=0.005)
    arm_l.add_sphere(0.036, (-0.245, 0.10, 0.44), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_l.build_object((-0.16, 0.0, 0.78), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.16, 0.0, 0.78), (0.23, 0.06, 0.65), (0.25, 0.19, 0.60)], [(0.056, 0.058), (0.046, 0.048), (0.048, 0.050)], 0, segments=14)
    arm_r.add_cylinder(0.049, 0.044, 0.095, (0.244, 0.15, 0.615), (1.1, 0.0, -0.1), 3, segments=12, bevel=0.005)
    arm_r.add_sphere(0.038, (0.25, 0.225, 0.60), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_r_obj = arm_r.build_object((0.16, 0.0, 0.78), parent=root)
    make_empty("WeaponMount", (0.25, 0.26, 0.61), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.36, 0, 5, 3, width_scale=0.92, knee_pad=True)
    leg_l.build_object((-0.098, 0.0, 0.36), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.36, 0, 5, 3, width_scale=0.92, knee_pad=True)
    leg_r.build_object((0.098, 0.0, 0.36), parent=root)
    return root


def build_hero_bram() -> bpy.types.Object:
    clear_scene()
    m_coat = make_pbr_mat("M_BramCoat", "leather", "#583d2b", "#2a1c13", rough_range=(0.44, 0.74), seed=121)
    m_brass = _mat_brass()
    m_copper = _mat_copper()
    m_iron = _mat_iron()
    m_boots = _mat_boot()
    m_cloth = make_pbr_mat("M_BramMask", "cloth_weave", "#363840", "#1c1e24", rough_range=(0.76, 0.94), seed=122)
    m_visor = make_emissive_mat("M_BramVisor", "#22b8cf", strength=2.6, roughness=0.08)
    m_ember = make_emissive_mat("M_BramEmber", "#ff681c", strength=3.6)
    mats = [m_coat, m_brass, m_copper, m_iron, m_boots, m_cloth, m_visor, m_ember]

    root = make_empty("hero_bram")

    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.34, 0.86,
        lambda t, a: (0.26 - 0.06 * math.sin(t * math.pi) - 0.04 * t + 0.018 * math.cos(a * 4.0) * (1.0 - t)) * (1.14 if abs(math.cos(a)) > 0.4 else 0.88),
        0, segments=26, rings=9, thickness=0.030,
    )
    # Cross-harness straps + riveted brass pauldrons
    for side in (-1.0, 1.0):
        body.add_sphere((0.12, 0.12, 0.082), (side * 0.22, 0.0, 0.82), (0, side * 0.38, 0), 0, u_seg=14, v_seg=8)
        body.add_sphere((0.095, 0.095, 0.036), (side * 0.24, 0.0, 0.84), (0, side * 0.42, 0), 1, u_seg=12, v_seg=6)
        body.add_torus(0.208, 0.019, (0.0, 0.0, 0.72), (0.08, side * 0.56, 0.0), 0, major_seg=22, minor_seg=7)
    body.add_cylinder(0.226, 0.236, 0.068, (0.0, 0.0, 0.56), (0, 0, 0), 3, segments=20, bevel=0.008)
    body.add_box((0.092, 0.040, 0.072), (0.0, 0.232, 0.56), (0, 0, 0), 1, bevel=0.008)
    body.add_torus(0.165, 0.048, (0.0, -0.01, 0.87), (0.06, 0, 0), 0, major_seg=22, minor_seg=10)
    # Mechanical boiler backpack: 3 interlocking brass/copper gears, ember cylinder, pressure gauge, copper pipe!
    body.add_box((0.32, 0.19, 0.36), (0.0, -0.25, 0.67), (0, 0, 0), 3, bevel=0.024, smooth=False)
    body.add_cylinder(0.064, 0.064, 0.25, (-0.08, -0.35, 0.67), (0, 0, 0), 7, segments=16)
    for cz in (0.55, 0.67, 0.79):
        body.add_torus(0.068, 0.011, (-0.08, -0.35, cz), (0, 0, 0), 1, major_seg=16, minor_seg=6)
    # Curved copper steam pipe connecting tank to exhaust
    body.add_tube([(-0.08, -0.35, 0.80), (-0.16, -0.32, 0.86), (-0.18, -0.22, 0.90)], [0.016, 0.016, 0.016], 2, segments=8)
    body.add_cylinder(0.032, 0.042, 0.34, (-0.18, -0.22, 1.00), (-0.10, -0.18, 0), 2, segments=12, bevel=0.005)
    body.add_torus(0.044, 0.010, (-0.21, -0.24, 1.17), (-0.10, -0.18, 0), 1, major_seg=12, minor_seg=6)
    body.add_sphere(0.030, (-0.21, -0.24, 1.18), (0, 0, 0), 7, u_seg=10, v_seg=8)
    # 3 interlocking gears peeking cleanly past right silhouette
    body.add_gear((0.16, -0.29, 0.79), (math.pi / 2, 0.15, 0), 0.118, 0.084, 0.026, 10, 1)
    body.add_gear((0.20, -0.33, 0.63), (math.pi / 2, 0.3, 0), 0.085, 0.058, 0.024, 8, 2)
    body.add_gear((0.08, -0.37, 0.56), (math.pi / 2, 0.0, 0), 0.068, 0.046, 0.022, 7, 1)
    # Circular brass pressure gauge dial on chest strap!
    body.add_cylinder(0.040, 0.040, 0.024, (-0.12, 0.215, 0.73), (math.pi / 2 - 0.2, 0, -0.2), 1, segments=14, bevel=0.004)
    body.add_cylinder(0.030, 0.030, 0.028, (-0.12, 0.220, 0.73), (math.pi / 2 - 0.2, 0, -0.2), 6, segments=12)
    body.build_object((0.0, 0.0, 0.56), parent=root)

    head = PartBuilder("Head", mats)
    head.add_sphere((0.146, 0.150, 0.156), (0.0, 0.0, 1.03), (0, 0, 0), 0, u_seg=20, v_seg=14)
    for side in (-1.0, 1.0):
        head.add_box((0.048, 0.11, 0.13), (side * 0.135, -0.01, 0.97), (0, side * 0.12, 0), 0, bevel=0.012, smooth=True)
        head.add_cylinder(0.024, 0.024, 0.022, (side * 0.16, 0.0, 0.98), (0, math.pi / 2, 0), 1, segments=10)
    head.add_box((0.048, 0.26, 0.048), (0.0, -0.01, 1.175), (0.08, 0, 0), 0, bevel=0.010, smooth=True)
    head.add_box((0.165, 0.11, 0.105), (0.0, 0.095, 0.945), (0.18, 0, 0), 5, bevel=0.022, smooth=True)
    head.add_cylinder(0.026, 0.030, 0.035, (0.0, 0.152, 0.93), (math.pi / 2, 0, 0), 1, segments=12)
    head.add_torus(0.148, 0.022, (0.0, 0.0, 1.045), (0.05, 0, 0), 5, major_seg=24, minor_seg=8)
    for side in (-1.0, 1.0):
        head.add_cylinder(0.056, 0.062, 0.072, (side * 0.060, 0.142, 1.042), (math.pi / 2, 0, side * 0.14), 1, segments=18, bevel=0.008)
        head.add_torus(0.046, 0.011, (side * 0.060, 0.174, 1.042), (math.pi / 2, 0, side * 0.14), 3, major_seg=18, minor_seg=6)
        head.add_cylinder(0.039, 0.039, 0.014, (side * 0.060, 0.168, 1.042), (math.pi / 2, 0, side * 0.14), 6, segments=16)
    head.add_box((0.042, 0.042, 0.026), (0.0, 0.148, 1.046), (0, 0, 0), 1, bevel=0.005)
    head.build_object((0.0, 0.0, 0.87), parent=root)

    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.20, 0.0, 0.79), (-0.28, 0.02, 0.62), (-0.29, 0.08, 0.49)], [(0.076, 0.078), (0.068, 0.070), (0.072, 0.074)], 0, segments=14)
    arm_l.add_cylinder(0.068, 0.062, 0.075, (-0.286, 0.055, 0.525), (0.38, 0, 0), 1, segments=14, bevel=0.006)
    arm_l.add_sphere(0.048, (-0.29, 0.095, 0.455), (0, 0, 0), 4, u_seg=10, v_seg=8)
    arm_l.build_object((-0.20, 0.0, 0.79), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.20, 0.0, 0.79), (0.28, 0.07, 0.65), (0.30, 0.21, 0.60)], [(0.076, 0.078), (0.068, 0.070), (0.072, 0.074)], 0, segments=14)
    arm_r.add_cylinder(0.068, 0.062, 0.075, (0.294, 0.17, 0.615), (1.12, 0, -0.08), 1, segments=14, bevel=0.006)
    arm_r.add_sphere(0.048, (0.30, 0.245, 0.60), (0, 0, 0), 4, u_seg=10, v_seg=8)
    arm_r_obj = arm_r.build_object((0.20, 0.0, 0.79), parent=root)
    make_empty("WeaponMount", (0.30, 0.28, 0.61), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.36, 5, 4, 1, width_scale=1.18, knee_pad=True)
    leg_l.build_object((-0.124, 0.0, 0.36), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.36, 5, 4, 1, width_scale=1.18, knee_pad=True)
    leg_r.build_object((0.124, 0.0, 0.36), parent=root)
    return root


def build_npc_marek() -> bpy.types.Object:
    clear_scene()
    m_tunic = make_pbr_mat("M_MarekTunic", "cloth_weave", "#363338", "#1d1b20", rough_range=(0.76, 0.94), seed=131)
    m_apron = make_pbr_mat("M_MarekApron", "leather", "#763f24", "#361a0e", rough_range=(0.46, 0.76), seed=132)
    m_iron = _mat_iron()
    m_brass = _mat_brass()
    m_wood = _mat_walnut()
    m_boots = _mat_boot()
    m_ember = make_emissive_mat("M_MarekEmber", "#ff8024", strength=4.2)
    mats = [m_tunic, m_apron, m_iron, m_brass, m_wood, m_boots, m_ember]

    root = make_empty("npc_marek")

    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.42, 1.05,
        lambda t, a: ((0.24 - 0.02 * math.sin(t * math.pi) + 0.03 * t) * (1.0 - 0.24 * max(0.0, (t - 0.78) / 0.22))) * (1.20 if abs(math.cos(a)) > 0.35 else 0.85),
        0, segments=24, rings=9, thickness=0.030,
    )
    body.add_box((0.30, 0.042, 0.30), (0.0, 0.245, 0.86), (0.0, 0, 0), 1, bevel=0.014, smooth=True)
    body.add_box((0.36, 0.046, 0.38), (0.0, 0.252, 0.56), (0.0, 0, 0), 1, bevel=0.016, smooth=True)
    for rx in (-0.12, 0.12):
        body.add_box((0.045, 0.04, 0.16), (rx, 0.21, 1.01), (0.35, 0, 0), 1, bevel=0.006)
        body.add_cylinder(0.016, 0.016, 0.02, (rx, 0.268, 0.96), (math.pi / 2, 0, 0), 3, segments=8)
    # Tool pocket holding mini forged tongs!
    body.add_box((0.20, 0.04, 0.13), (0.0, 0.278, 0.62), (0, 0, 0), 1, bevel=0.012, smooth=True)
    body.add_cylinder(0.010, 0.010, 0.16, (-0.05, 0.285, 0.72), (0.05, -0.18, 0), 2, segments=6)
    body.add_cylinder(0.010, 0.010, 0.16, (-0.02, 0.285, 0.72), (0.05, 0.14, 0), 2, segments=6)
    for side in (-1.0, 1.0):
        body.add_sphere((0.138, 0.138, 0.098), (side * 0.27, 0.0, 1.02), (0, side * 0.42, 0), 2, u_seg=14, v_seg=10)
        body.add_torus(0.108, 0.015, (side * 0.27, 0.0, 1.00), (0, side * 0.42, 0), 3, major_seg=16, minor_seg=6)
    body.add_cylinder(0.245, 0.255, 0.070, (0.0, 0.0, 0.72), (0, 0, 0), 1, segments=20)
    body.add_box((0.095, 0.042, 0.076), (0.0, 0.278, 0.72), (0, 0, 0), 3, bevel=0.008)
    body.build_object((0.0, 0.0, 0.72), parent=root)

    head = PartBuilder("Head", mats)
    head.add_cylinder(0.155, 0.130, 0.28, (0.0, 0.0, 1.24), (0, 0, 0), 2, segments=8, bevel=0.022, smooth=False)
    head.add_cylinder(0.135, 0.045, 0.14, (0.0, -0.01, 1.43), (0.08, 0, 0), 2, segments=8, bevel=0.012, smooth=False)
    head.add_box((0.28, 0.18, 0.062), (0.0, 0.105, 1.31), (0.24, 0, 0), 2, bevel=0.012, smooth=False)
    head.add_box((0.055, 0.28, 0.09), (0.0, 0.0, 1.41), (0, 0, 0), 3, bevel=0.010, smooth=False)
    head.add_box((0.18, 0.028, 0.032), (0.0, 0.142, 1.245), (0, 0, 0), 6, bevel=0.004)
    head.add_box((0.21, 0.105, 0.135), (0.0, 0.105, 1.13), (0.14, 0, 0), 1, bevel=0.018, smooth=True)
    # Braided beard/neck-guard strips
    for bx in (-0.06, 0.0, 0.06):
        head.add_cylinder(0.020, 0.014, 0.12, (bx, 0.16, 1.07), (0.15, 0, 0), 5, segments=8)
    head.build_object((0.0, 0.0, 1.08), parent=root)

    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.26, 0.0, 0.99), (-0.34, 0.02, 0.78), (-0.33, 0.08, 0.59)], [(0.086, 0.088), (0.072, 0.074), (0.070, 0.072)], 0, segments=14)
    arm_l.add_cylinder(0.072, 0.068, 0.14, (-0.335, 0.05, 0.65), (0.32, 0, 0), 1, segments=12, bevel=0.006)
    arm_l.add_sphere(0.056, (-0.33, 0.10, 0.55), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_l.build_object((-0.26, 0.0, 0.99), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.26, 0.0, 0.99), (0.35, 0.05, 0.79), (0.36, 0.14, 0.60)], [(0.086, 0.088), (0.072, 0.074), (0.070, 0.072)], 0, segments=14)
    arm_r.add_cylinder(0.072, 0.068, 0.14, (0.355, 0.10, 0.67), (0.42, 0, 0), 1, segments=12, bevel=0.006)
    arm_r.add_sphere(0.056, (0.36, 0.155, 0.56), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_r.add_cylinder(0.025, 0.027, 0.78, (0.39, 0.16, 0.44), (0.14, -0.08, 0.0), 4, segments=12)
    arm_r.add_box((0.14, 0.25, 0.15), (0.42, 0.20, 0.12), (0.14, -0.08, 0.0), 2, bevel=0.018, smooth=False)
    arm_r.add_box((0.152, 0.050, 0.162), (0.42, 0.20, 0.12), (0.14, -0.08, 0.0), 6, bevel=0.006, smooth=False)
    arm_r_obj = arm_r.build_object((0.26, 0.0, 0.99), parent=root)
    make_empty("WeaponMount", (0.36, 0.20, 0.56), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.44, 0, 5, 3, width_scale=1.22)
    leg_l.build_object((-0.128, 0.0, 0.44), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.44, 0, 5, 3, width_scale=1.22)
    leg_r.build_object((0.128, 0.0, 0.44), parent=root)
    return root


def build_npc_vela() -> bpy.types.Object:
    clear_scene()
    m_cloak = make_pbr_mat("M_VelaCloak", "cloth_weave", "#5c999e", "#2b4e54", rough_range=(0.64, 0.90), sheen=0.5, seed=141)
    m_tunic = make_pbr_mat("M_VelaTunic", "cloth_weave", "#36404a", "#1e242c", rough_range=(0.74, 0.92), seed=142)
    m_silver = _mat_silver()
    m_brass = _mat_brass()
    m_leather = _mat_leather()
    m_boots = _mat_boot()
    m_face = _mat_void_face()
    m_star = make_emissive_mat("M_VelaStar", "#8ef2ff", strength=4.2)
    mats = [m_cloak, m_tunic, m_silver, m_brass, m_leather, m_boots, m_face, m_star]

    root = make_empty("npc_vela")

    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.26, 0.80,
        lambda t, a: (0.26 - 0.13 * t + 0.02 * math.cos(a * 6.0) * (1.0 - t)) * (1.08 if abs(math.cos(a)) > 0.45 else 0.90),
        0, segments=26, rings=8, thickness=0.022,
        tatter_fn=lambda a: 0.032 * (0.5 + 0.5 * math.cos(a * 6.0)),
    )
    body.add_tattered_shell((0.0, 0.0), 0.62, 0.82, lambda t, a: 0.24 - 0.09 * t, 0, segments=20, rings=5, thickness=0.018)
    body.add_box((0.048, 0.024, 0.048), (0.0, 0.168, 0.74), (0, math.pi / 4, 0), 2, bevel=0.004)
    body.add_cylinder(0.162, 0.168, 0.044, (0.0, 0.0, 0.54), (0, 0, 0), 4, segments=18)
    # Crossbody satchel + rolled scroll tube
    body.add_torus(0.165, 0.014, (0.0, 0.0, 0.63), (0.12, -0.68, 0.0), 4, major_seg=22, minor_seg=7)
    body.add_cylinder(0.022, 0.022, 0.18, (0.18, -0.11, 0.46), (0.3, 1.2, 0.1), 2, segments=10)
    body.build_object((0.0, 0.0, 0.54), parent=root)

    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.01, 0.95), 1.02, 0, 6, 7, point_back=0.22, point_up=0.14, eye_scale=0.88, trim_mat=2)
    head.build_object((0.0, 0.0, 0.82), parent=root)

    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.15, 0.0, 0.74), (-0.25, 0.08, 0.66), (-0.31, 0.20, 0.64)], [(0.056, 0.058), (0.048, 0.050), (0.052, 0.054)], 0, segments=12)
    arm_l.add_sphere(0.036, (-0.31, 0.225, 0.64), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_l.add_chain((-0.31, 0.24, 0.64), (-0.31, 0.24, 0.58), 3, 0.009, 0.003, 3)
    _add_lantern(arm_l, (-0.31, 0.24, 0.51), 3, 7, scale=0.98, spikes=True)
    arm_l.build_object((-0.15, 0.0, 0.74), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.15, 0.0, 0.74), (0.22, 0.07, 0.62), (0.23, 0.18, 0.57)], [(0.056, 0.058), (0.048, 0.050), (0.052, 0.054)], 0, segments=12)
    arm_r.add_sphere(0.036, (0.235, 0.21, 0.57), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_r.add_box((0.036, 0.22, 0.042), (0.235, 0.30, 0.59), (0, 0, 0), 2, bevel=0.005)
    arm_r.add_cylinder(0.015, 0.015, 0.03, (0.235, 0.42, 0.59), (math.pi / 2, 0, 0), 7, segments=10)
    arm_r_obj = arm_r.build_object((0.15, 0.0, 0.74), parent=root)
    make_empty("WeaponMount", (0.235, 0.25, 0.58), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.34, 1, 5, 2, width_scale=0.88)
    leg_l.build_object((-0.092, 0.0, 0.34), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.34, 1, 5, 2, width_scale=0.88)
    leg_r.build_object((0.092, 0.0, 0.34), parent=root)
    return root


def build_npc_oraculo() -> bpy.types.Object:
    """NEW v3 NPC: El Oráculo de Ceniza (~1.62m) — solemn ash-robed sage with censer & staff."""
    clear_scene()
    m_robe = make_pbr_mat("M_OracRobe", "gold_embroidery", "#36313d", "#1a1721", rough_range=(0.64, 0.90), sheen=0.5, tex_size=512, seed=151)
    m_shawl = make_pbr_mat("M_OracShawl", "tattered_cloth", "#514a57", "#26212c", rough_range=(0.74, 0.94), seed=152)
    m_gold = _mat_brass()
    m_wood = _mat_walnut()
    m_face = _mat_void_face()
    m_glow = make_emissive_mat("M_OracGlow", "#f0d6ff", strength=3.8)
    m_ember = make_emissive_mat("M_OracEmber", "#ffb347", strength=4.2)
    mats = [m_robe, m_shawl, m_gold, m_wood, m_face, m_glow, m_ember]

    root = make_empty("npc_oraculo")

    body = PartBuilder("Body", mats)
    # Full solemn monastic floor-length embroidered robe grounded at Z=0.0
    body.add_tattered_shell(
        (0.0, 0.0), 0.04, 1.24,
        lambda t, a: (0.38 - 0.19 * t + 0.025 * math.cos(a * 7.0) * (1.0 - t)) * (1.06 if abs(math.cos(a)) > 0.4 else 0.94),
        0, segments=28, rings=10, thickness=0.028,
        tatter_fn=lambda a: 0.036 * (0.5 + 0.5 * math.sin(a * 6.0)),
    )
    # Layered ceremonial ash shawl + aged-gold stole down front
    body.add_tattered_shell((0.0, 0.0), 0.88, 1.26, lambda t, a: 0.28 - 0.09 * t, 1, segments=24, rings=6, thickness=0.020)
    body.add_box((0.088, 0.032, 0.82), (0.0, 0.24, 0.72), (-0.12, 0, 0), 2, bevel=0.008, smooth=True)
    body.add_torus(0.20, 0.014, (0.0, 0.0, 1.22), (0, 0, 0), 2, major_seg=22, minor_seg=6)
    body.build_object((0.0, 0.0, 0.82), parent=root)

    # Tall pointed cowl + golden halo ring behind head + glowing rune blindfold
    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.01, 1.38), 1.06, 0, 4, 5, point_back=0.28, point_up=0.24, eye_slit=True, eye_spacing=0.044, eye_scale=1.05, trim_mat=2)
    head.add_torus(0.24, 0.012, (0.0, -0.09, 1.41), (math.pi / 2 + 0.1, 0, 0), 2, major_seg=28, minor_seg=6)
    for k in range(8):
        a = k * math.pi / 4.0
        head.add_crystal((math.cos(a) * 0.24, -0.09, 1.41 + math.sin(a) * 0.24), (math.cos(a), 0, math.sin(a)), 0.06, 0.010, 2, sides=4)
    head.build_object((0.0, 0.0, 1.24), parent=root)

    # ArmL holding swinging brass incense censer on real interlocking chain links!
    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.18, 0.0, 1.18), (-0.30, 0.08, 1.00), (-0.34, 0.24, 0.96)], [(0.082, 0.084), (0.096, 0.090), (0.062, 0.064)], 0, segments=12)
    arm_l.add_sphere(0.036, (-0.35, 0.26, 0.96), (0, 0, 0), 4, u_seg=10, v_seg=8)
    arm_l.add_chain((-0.35, 0.27, 0.96), (-0.35, 0.27, 0.72), 6, 0.012, 0.004, 2)
    arm_l.add_sphere((0.068, 0.068, 0.082), (-0.35, 0.27, 0.66), (0, 0, 0), 2, u_seg=14, v_seg=10)
    arm_l.add_torus(0.070, 0.010, (-0.35, 0.27, 0.66), (0, 0, 0), 6, major_seg=16, minor_seg=6)
    arm_l.add_crystal((-0.35, 0.27, 0.58), (0, 0, -1), 0.07, 0.018, 2, sides=4)
    arm_l.build_object((-0.18, 0.0, 1.18), parent=root)

    # ArmR holding tall ash-wood oracle staff crowned with floating pale-violet diamond!
    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.18, 0.0, 1.18), (0.30, 0.08, 1.00), (0.33, 0.20, 0.94)], [(0.082, 0.084), (0.096, 0.090), (0.062, 0.064)], 0, segments=12)
    arm_r.add_sphere(0.038, (0.33, 0.22, 0.94), (0, 0, 0), 4, u_seg=10, v_seg=8)
    arm_r.add_tube([(0.36, 0.23, 0.05), (0.35, 0.22, 0.68), (0.34, 0.21, 1.38)], [0.022, 0.024, 0.028], 3, segments=10, twist=0.8)
    arm_r.add_torus(0.092, 0.012, (0.34, 0.21, 1.49), (math.pi / 2, 0, 0), 2, major_seg=22, minor_seg=6)
    arm_r.add_crystal((0.34, 0.21, 1.49), (0, 0, 1), 0.095, 0.038, 5, sides=4)
    arm_r.add_crystal((0.34, 0.21, 1.49), (0, 0, -1), 0.095, 0.038, 5, sides=4)
    arm_r_obj = arm_r.build_object((0.18, 0.0, 1.18), parent=root)
    make_empty("WeaponMount", (0.34, 0.25, 0.94), parent=arm_r_obj)

    # Planted minimal boot tips under robe + rig nodes
    leg_l = PartBuilder("LegL", mats)
    leg_l.add_box((0.095, 0.16, 0.06), (-0.11, 0.04, 0.03), (0, 0, 0), 4, bevel=0.012)
    leg_l.build_object((-0.11, 0.0, 0.36), parent=root)
    leg_r = PartBuilder("LegR", mats)
    leg_r.add_box((0.095, 0.16, 0.06), (0.11, 0.04, 0.03), (0, 0, 0), 4, bevel=0.012)
    leg_r.build_object((0.11, 0.0, 0.36), parent=root)
    return root


def build_npc_taro() -> bpy.types.Object:
    """NEW v3 NPC: Taro el Mercader Errante (~1.46m) — wide-hat traveler with colossal bottle/scroll backpack!"""
    clear_scene()
    m_coat = make_pbr_mat("M_TaroCoat", "cloth_weave", "#6e4e34", "#382517", rough_range=(0.70, 0.92), sheen=0.45, seed=161)
    m_hat = make_pbr_mat("M_TaroHat", "tattered_cloth", "#3e3138", "#1f181c", rough_range=(0.76, 0.94), seed=162)
    m_wood = _mat_walnut()
    m_brass = _mat_brass()
    m_leather = _mat_leather()
    m_boots = _mat_boot()
    m_rope = _mat_rope()
    m_face = _mat_void_face()
    m_eye = make_emissive_mat("M_TaroEye", "#ffbf47", strength=3.6)
    m_pot_red = make_emissive_mat("M_PotRed", "#ff3b52", strength=3.2, roughness=0.14)
    m_pot_cyan = make_emissive_mat("M_PotCyan", "#3be2ff", strength=3.2, roughness=0.14)
    m_pot_gold = make_emissive_mat("M_PotGold", "#ffc93b", strength=3.2, roughness=0.14)
    m_scroll = make_pbr_mat("M_TaroScroll", "cloth_weave", "#dfd2b0", "#9e8b62", rough_range=(0.78, 0.92), seed=163)
    mats = [m_coat, m_hat, m_wood, m_brass, m_leather, m_boots, m_rope, m_face, m_eye, m_pot_red, m_pot_cyan, m_pot_gold, m_scroll]

    root = make_empty("npc_taro")

    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.30, 0.88,
        lambda t, a: (0.29 - 0.11 * t + 0.02 * math.cos(a * 5.0) * (1.0 - t)) * (1.12 if abs(math.cos(a)) > 0.4 else 0.92),
        0, segments=26, rings=8, thickness=0.028,
        tatter_fn=lambda a: 0.022 * (0.5 + 0.5 * math.sin(a * 6.0)),
    )
    body.add_torus(0.185, 0.045, (0.0, 0.01, 0.88), (0.12, 0, 0), 4, major_seg=22, minor_seg=10)
    body.add_cylinder(0.22, 0.23, 0.056, (0.0, 0.0, 0.58), (0, 0, 0), 4, segments=20)
    body.add_box((0.072, 0.036, 0.060), (0.0, 0.225, 0.58), (0, 0, 0), 3, bevel=0.006)
    # --- COLOSSAL OVERBURDENED MERCHANT BACKPACK (Z=0.45 .. 1.38!) ---
    body.add_box((0.50, 0.34, 0.62), (0.0, -0.34, 0.80), (-0.12, 0, 0), 4, bevel=0.035, smooth=True)
    # Wooden pack frame struts
    for sx in (-0.27, 0.27):
        body.add_cylinder(0.022, 0.022, 0.82, (sx, -0.22, 0.86), (-0.12, 0, 0), 2, segments=8)
    body.add_box((0.58, 0.05, 0.05), (0.0, -0.28, 1.18), (-0.12, 0, 0), 2, bevel=0.008)
    # Rolled leather bedroll atop pack
    body.add_cylinder(0.088, 0.088, 0.54, (0.0, -0.36, 1.21), (0, math.pi / 2, 0), 6, segments=14)
    # 3 glowing corked potion flasks strapped visibly on flanks & rear!
    body.add_bottle((-0.30, -0.30, 0.88), (0.1, -0.2, 0.0), 1.35, 9, 3, 2)
    body.add_bottle((0.30, -0.28, 0.86), (-0.1, 0.25, 0.0), 1.35, 10, 3, 2)
    body.add_bottle((0.0, -0.52, 0.90), (-0.25, 0.0, 0.0), 1.45, 11, 3, 2)
    # Rolled parchment scrolls peeking out top of pack
    for sx, tilt in ((-0.16, -0.22), (-0.08, 0.10), (0.14, 0.24)):
        body.add_cylinder(0.032, 0.032, 0.28, (sx, -0.30, 1.28), (-0.2, tilt, 0), 12, segments=10)
    # Coiled rope + hanging brass mini-lantern on pack side
    body.add_rope_coil((0.28, -0.32, 0.62), (0, math.pi / 2, 0), 0.082, 0.013, 3, 6)
    _add_lantern(body, (-0.30, -0.20, 0.56), 3, 11, scale=0.95)
    body.build_object((0.0, 0.0, 0.58), parent=root)

    # Head under WIDE-BRIMMED weathered traveler hat!
    head = PartBuilder("Head", mats)
    head.add_sphere((0.125, 0.125, 0.135), (0.0, 0.05, 1.02), (0, 0, 0), 7, u_seg=14, v_seg=10)
    for side in (-1.0, 1.0):
        head.add_sphere((0.017, 0.010, 0.018), (side * 0.048, 0.172, 1.03), (0, 0, 0), 8, u_seg=10, v_seg=8)
    # Wide undulating brimmed hat (~0.66m brim span!)
    head.add_cylinder(0.35, 0.30, 0.028, (0.0, 0.03, 1.13), (0.08, -0.05, 0), 1, segments=26, bevel=0.006)
    head.add_torus(0.165, 0.018, (0.0, 0.02, 1.16), (0.08, -0.05, 0), 3, major_seg=24, minor_seg=6)
    head.add_tube([(0.0, 0.02, 1.15), (-0.01, -0.02, 1.32), (-0.05, -0.10, 1.46)], [0.16, 0.105, 0.016], 1, segments=16)
    head.build_object((0.0, 0.02, 0.90), parent=root)

    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.18, 0.0, 0.80), (-0.28, 0.04, 0.64), (-0.27, 0.12, 0.50)], [(0.068, 0.070), (0.058, 0.060), (0.062, 0.064)], 0, segments=12)
    arm_l.add_sphere(0.042, (-0.27, 0.145, 0.47), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_l.build_object((-0.18, 0.0, 0.80), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.18, 0.0, 0.80), (0.27, 0.08, 0.66), (0.28, 0.20, 0.60)], [(0.068, 0.070), (0.058, 0.060), (0.062, 0.064)], 0, segments=12)
    arm_r.add_sphere(0.042, (0.28, 0.23, 0.60), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_r_obj = arm_r.build_object((0.18, 0.0, 0.80), parent=root)
    make_empty("WeaponMount", (0.28, 0.27, 0.60), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.36, 4, 5, 3, width_scale=1.08)
    leg_l.build_object((-0.112, 0.0, 0.36), parent=root)
    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.36, 4, 5, 3, width_scale=1.08)
    leg_r.build_object((0.112, 0.0, 0.36), parent=root)
    return root


# ---------------------------------------------------------------------------
# 2. MOBS & EL HOMBRE VACÍO (6 creatures)
# ---------------------------------------------------------------------------

def build_mob_acechador() -> bpy.types.Object:
    clear_scene()
    m_cloak = make_pbr_mat("M_AcechCloak", "tattered_cloth", "#3b3554", "#1b182a", rough_range=(0.70, 0.94), sheen=0.45, seed=201)
    m_wrap = make_pbr_mat("M_AcechWrap", "tattered_cloth", "#524a62", "#262232", rough_range=(0.74, 0.94), seed=202)
    m_bone = _mat_bone()
    m_face = _mat_void_face()
    m_eye = make_emissive_mat("M_AcechEye", "#ff3d1f", strength=4.6)
    mats = [m_cloak, m_wrap, m_bone, m_face, m_eye]

    root = make_empty("mob_acechador")

    body = PartBuilder("Body", mats)
    body.add_tube([(0.0, -0.10, 0.38), (0.0, -0.02, 0.60), (0.0, 0.10, 0.78), (0.0, 0.17, 0.88)], [(0.16, 0.14), (0.20, 0.17), (0.22, 0.18), (0.14, 0.12)], 0, segments=16)
    # Dark exposed skeletal rib-arcs curving across chest
    for rz, rw in ((0.60, 0.18), (0.68, 0.20), (0.76, 0.19)):
        for side in (-1.0, 1.0):
            body.add_tube([(side * rw, 0.10, rz), (side * 0.05, 0.19, rz - 0.02)], [0.016, 0.010], 2, segments=6)
    body.add_tattered_shell(
        (0.0, -0.06), 0.19, 0.88,
        lambda t, a: (0.34 - 0.15 * t) * (1.12 if math.sin(a) < 0 else 0.78),
        0, segments=26, rings=8, thickness=0.022,
        tatter_fn=lambda a: 0.13 * max(0.0, math.sin(a * 6.0)) + 0.03,
        offset_fn=lambda t: (0.0, -0.08 * (1.0 - t) + 0.14 * t),
    )
    for sz, sy, ln in ((0.82, -0.08, 0.16), (0.70, -0.16, 0.14), (0.58, -0.20, 0.12)):
        body.add_crystal((0.0, sy, sz), (0.0, -0.82, 0.58), ln, 0.026, 2, sides=5)
    body.build_object((0.0, 0.0, 0.58), parent=root)

    # Horned bone-obsidian skull-mask with sunken glowing crimson eyes!
    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.22, 0.90), 1.02, 0, 3, 4, point_back=0.35, point_up=0.16, eye_slit=True, eye_spacing=0.046, eye_scale=1.2)
    head.add_sphere((0.095, 0.045, 0.115), (0.0, 0.305, 0.90), (0.18, 0, 0), 2, u_seg=14, v_seg=10)
    for side in (-1.0, 1.0):
        head.add_tube([(side * 0.075, 0.28, 0.99), (side * 0.14, 0.24, 1.09), (side * 0.11, 0.18, 1.18)], [0.022, 0.015, 0.004], 2, segments=6)
        head.add_box((0.036, 0.018, 0.014), (side * 0.044, 0.345, 0.915), (0, side * 0.22, -side * 0.15), 4, bevel=0.002)
    head.build_object((0.0, 0.14, 0.86), parent=root)

    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.20, 0.10, 0.77)
        el = (side * 0.30, 0.14, 0.56)
        wr = (side * 0.26, 0.30, 0.42)
        arm.add_tube([sh, el, wr], [(0.058, 0.060), (0.045, 0.047), (0.038, 0.040)], 1, segments=12)
        for off in (-0.034, 0.0, 0.034):
            arm.add_tube([(wr[0] + off, wr[1], wr[2]), (wr[0] + off * 1.25, wr[1] + 0.12, wr[2] - 0.05), (wr[0] + off * 1.35, wr[1] + 0.21, wr[2] - 0.14)], [0.016, 0.011, 0.002], 2, segments=7)
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (wr[0], wr[1] + 0.08, wr[2] - 0.02), parent=obj)

    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_tube([(side * 0.11, -0.06, 0.38), (side * 0.15, 0.10, 0.22), (side * 0.13, -0.02, 0.08), (side * 0.13, 0.05, 0.025)], [0.064, 0.048, 0.038, 0.040], 1, segments=12)
        leg.add_box((0.096, 0.16, 0.044), (side * 0.13, 0.055, 0.022), (0, 0, 0), 1, bevel=0.010)
        leg.add_crystal((side * 0.10, 0.12, 0.028), (0, 1, -0.04), 0.068, 0.014, 2, sides=4)
        leg.add_crystal((side * 0.16, 0.12, 0.028), (0, 1, -0.04), 0.068, 0.014, 2, sides=4)
        leg.build_object((side * 0.11, -0.06, 0.38), parent=root)
    return root


def build_mob_escupidor() -> bpy.types.Object:
    clear_scene()
    m_basalt = make_pbr_mat("M_EscMagma", "magma_basalt", "#3b343e", "#1d1822", rough_range=(0.64, 0.90), emissive_strength=1.8, normal_strength=1.3, tex_size=512, seed=211)
    m_crust = make_pbr_mat("M_EscCrust", "stone_moss", "#554543", "#292120", rough_range=(0.64, 0.88), seed=212)
    m_crystal = make_emissive_mat("M_EscCrystal", "#ff4f14", strength=3.4, roughness=0.18)
    m_amber = make_emissive_mat("M_EscAmber", "#ffa828", strength=3.8, roughness=0.16)
    mats = [m_basalt, m_crust, m_crystal, m_amber]

    root = make_empty("mob_escupidor")

    body = PartBuilder("Body", mats)
    # Cooled dark basalt shell with magma core cracks + layered dorsal armor plates!
    body.add_sphere((0.27, 0.26, 0.29), (0.0, -0.02, 0.56), (0.28, 0, 0), 0, u_seg=22, v_seg=14, smooth=False)
    for pz, py, sx, sy in ((0.70, -0.12, 0.36, 0.18), (0.55, -0.18, 0.40, 0.16), (0.42, -0.15, 0.32, 0.14)):
        body.add_box((sx, sy, 0.14), (0.0, py, pz), (0.35, 0, 0), 1, bevel=0.020, bevel_segments=2, smooth=False)
    for side in (-1.0, 1.0):
        # Jagged basalt shoulder ridges + ember spurs
        body.add_box((0.15, 0.18, 0.13), (side * 0.25, 0.0, 0.68), (0.18, side * 0.38, 0), 1, bevel=0.020, bevel_segments=2, smooth=False)
        body.add_crystal((side * 0.27, -0.02, 0.72), (side * 0.55, -0.35, 0.78), 0.22, 0.042, 2, sides=6)
    for base, d, ln, rad, mi in (
        ((0.0, -0.18, 0.72), (0.0, -0.58, 0.82), 0.40, 0.072, 2),
        ((-0.11, -0.17, 0.68), (-0.42, -0.52, 0.74), 0.33, 0.058, 3),
        ((0.12, -0.16, 0.66), (0.45, -0.50, 0.74), 0.31, 0.056, 2),
        ((-0.18, -0.15, 0.55), (-0.64, -0.45, 0.62), 0.26, 0.050, 2),
        ((0.18, -0.15, 0.54), (0.64, -0.45, 0.62), 0.27, 0.050, 3),
        ((0.0, -0.22, 0.50), (0.0, -0.82, 0.56), 0.28, 0.054, 3),
        ((-0.08, -0.22, 0.44), (-0.30, -0.82, 0.46), 0.21, 0.040, 2),
        ((0.08, -0.22, 0.44), (0.30, -0.82, 0.46), 0.21, 0.040, 3),
    ):
        body.add_crystal(base, d, ln, rad, mi, sides=6)
    for rx in (-0.11, 0.11):
        body.add_box((0.08, 0.06, 0.19), (rx, 0.20, 0.54), (0.12, rx * 1.4, 0), 1, bevel=0.016, bevel_segments=2, smooth=False)
    body.add_box((0.036, 0.055, 0.22), (0.0, 0.205, 0.54), (0.14, 0, 0), 2, bevel=0.006)
    body.build_object((0.0, 0.0, 0.54), parent=root)

    head = PartBuilder("Head", mats)
    head.add_box((0.30, 0.28, 0.20), (0.0, 0.14, 0.80), (0.14, 0, 0), 1, bevel=0.028, bevel_segments=2, smooth=False)
    head.add_box((0.21, 0.14, 0.095), (0.0, 0.21, 0.705), (0.10, 0, 0), 3, bevel=0.010)
    head.add_box((0.26, 0.22, 0.085), (0.0, 0.20, 0.635), (0.28, 0, 0), 1, bevel=0.018, bevel_segments=2, smooth=False)
    for fx in (-0.09, 0.0, 0.09):
        head.add_crystal((fx, 0.27, 0.66), (0, 0.3, 1.0), 0.082, 0.022, 2, sides=4)
    head.add_crystal((-0.14, 0.16, 0.68), (-0.82, 0.32, 0.45), 0.19, 0.038, 2, sides=5)
    head.add_crystal((0.14, 0.16, 0.68), (0.82, 0.32, 0.45), 0.19, 0.038, 2, sides=5)
    for side in (-1.0, 1.0):
        head.add_box((0.056, 0.024, 0.024), (side * 0.085, 0.278, 0.825), (0, side * 0.28, 0), 3, bevel=0.003)
    head.add_crystal((0.0, 0.05, 0.89), (0, -0.32, 0.94), 0.17, 0.040, 2, sides=5)
    head.build_object((0.0, 0.08, 0.72), parent=root)

    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.25, 0.04, 0.62)
        arm.add_tube([sh, (side * 0.37, 0.11, 0.46), (side * 0.35, 0.24, 0.32)], [0.072, 0.062, 0.070], 1, segments=12, smooth=False)
        arm.add_box((0.12, 0.13, 0.11), (side * 0.35, 0.26, 0.28), (0, 0, 0), 1, bevel=0.016, bevel_segments=2, smooth=False)
        arm.add_crystal((side * 0.38, 0.26, 0.32), (side * 0.7, 0.2, 0.6), 0.13, 0.030, 2, sides=5)
        arm.add_crystal((side * 0.36, 0.31, 0.26), (side * 0.1, 0.9, -0.2), 0.085, 0.018, 1, sides=4)
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (side * 0.35, 0.33, 0.29), parent=obj)

    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_tube([(side * 0.15, -0.02, 0.36), (side * 0.18, 0.04, 0.18), (side * 0.17, 0.01, 0.06)], [0.085, 0.068, 0.078], 1, segments=12, smooth=False)
        leg.add_box((0.145, 0.21, 0.075), (side * 0.17, 0.05, 0.0375), (0, 0, 0), 1, bevel=0.018, bevel_segments=2, smooth=False)
        leg.build_object((side * 0.15, -0.02, 0.36), parent=root)
    return root


def build_mob_golem() -> bpy.types.Object:
    clear_scene()
    m_stone = make_pbr_mat("M_GolemStone", "stone_moss", "#434c50", "#294c3e", rough_range=(0.66, 0.94), normal_strength=1.3, tex_size=512, seed=221)
    m_dark = make_pbr_mat("M_GolemDark", "stone_moss", "#2b3238", "#1d362d", rough_range=(0.72, 0.96), normal_strength=1.2, seed=222)
    m_iron = _mat_iron()
    m_rune = make_emissive_mat("M_GolemRune", "#24e0c0", strength=3.4, roughness=0.2)
    mats = [m_stone, m_dark, m_iron, m_rune]

    root = make_empty("mob_golem")

    body = PartBuilder("Body", mats)
    body.add_box((0.80, 0.50, 0.58), (0.0, 0.0, 1.26), (0.08, 0, 0), 0, bevel=0.048, bevel_segments=2, smooth=False)
    body.add_box((0.54, 0.40, 0.36), (0.0, 0.0, 0.88), (0.04, 0, 0), 1, bevel=0.036, smooth=False)
    body.add_box((0.62, 0.44, 0.15), (0.0, 0.0, 0.72), (0, 0, 0), 1, bevel=0.024, smooth=False)
    body.add_box((0.25, 0.08, 0.31), (0.0, 0.22, 0.55), (-0.08, 0, 0), 0, bevel=0.016, smooth=False)
    body.add_box((0.25, 0.08, 0.27), (0.0, -0.22, 0.57), (0.08, 0, 0), 0, bevel=0.016, smooth=False)
    # Chained massive shoulder pauldrons!
    for side in (-1.0, 1.0):
        body.add_box((0.38, 0.50, 0.40), (side * 0.54, 0.0, 1.46), (0.0, side * 0.22, 0.0), 0, bevel=0.044, bevel_segments=2, smooth=False)
        body.add_box((0.24, 0.30, 0.11), (side * 0.56, 0.0, 1.66), (0.0, side * 0.24, 0.0), 1, bevel=0.018, smooth=False)
        body.add_box((0.048, 0.36, 0.048), (side * 0.57, 0.02, 1.58), (0, side * 0.22, 0), 3, bevel=0.005)
        body.add_chain((side * 0.44, 0.22, 1.44), (side * 0.16, 0.28, 1.38), 5, 0.026, 0.009, 2)
    body.add_cylinder(0.120, 0.098, 0.058, (0.0, 0.255, 1.26), (math.pi / 2, 0, 0), 1, segments=6, smooth=False)
    body.add_cylinder(0.074, 0.074, 0.072, (0.0, 0.268, 1.26), (math.pi / 2, 0, 0), 3, segments=6, smooth=False)
    for rx, ang in ((-0.21, 0.42), (0.21, -0.42)):
        body.add_box((0.036, 0.036, 0.25), (rx, 0.258, 1.26), (0, ang, 0), 3, bevel=0.004)
    body.add_box((0.32, 0.036, 0.036), (0.0, 0.258, 1.09), (0, 0, 0), 3, bevel=0.004)
    body.add_box((0.12, 0.08, 0.44), (0.0, -0.265, 1.28), (0, 0, 0), 3, bevel=0.012)
    body.build_object((0.0, 0.0, 1.08), parent=root)

    head = PartBuilder("Head", mats)
    head.add_box((0.38, 0.38, 0.32), (0.0, 0.06, 1.68), (0.06, 0, 0), 0, bevel=0.038, bevel_segments=2, smooth=False)
    head.add_box((0.42, 0.24, 0.13), (0.0, 0.11, 1.83), (0.14, 0, 0), 1, bevel=0.024, smooth=False)
    head.add_box((0.18, 0.28, 0.18), (0.0, 0.0, 1.92), (0, 0, 0), 0, bevel=0.026, smooth=False)
    head.add_box((0.25, 0.042, 0.048), (0.0, 0.248, 1.67), (0, 0, 0), 3, bevel=0.005)
    head.add_box((0.044, 0.042, 0.13), (0.0, 0.248, 1.79), (0, 0, 0), 3, bevel=0.004)
    head.build_object((0.0, 0.02, 1.56), parent=root)

    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.58, 0.0, 1.34)
        arm.add_box((0.23, 0.25, 0.44), (side * 0.60, 0.02, 1.09), (0.08, side * -0.06, 0), 1, bevel=0.030, smooth=False)
        arm.add_box((0.31, 0.33, 0.48), (side * 0.64, 0.08, 0.68), (0.16, side * -0.04, 0), 0, bevel=0.038, bevel_segments=2, smooth=False)
        arm.add_box((0.33, 0.046, 0.046), (side * 0.64, 0.24, 0.72), (0.16, side * -0.04, 0), 3, bevel=0.004)
        arm.add_box((0.33, 0.33, 0.25), (side * 0.65, 0.14, 0.39), (0.16, 0, 0), 1, bevel=0.036, bevel_segments=2, smooth=False)
        arm.add_chain((side * 0.64, 0.08, 0.90), (side * 0.64, 0.08, 0.52), 4, 0.024, 0.008, 2)
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (side * 0.65, 0.29, 0.40), parent=obj)

    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_box((0.25, 0.27, 0.36), (side * 0.21, 0.0, 0.52), (0, 0, 0), 1, bevel=0.028, smooth=False)
        leg.add_box((0.30, 0.35, 0.34), (side * 0.22, 0.02, 0.19), (0, 0, 0), 0, bevel=0.034, smooth=False)
        leg.add_box((0.32, 0.39, 0.08), (side * 0.22, 0.05, 0.04), (0, 0, 0), 1, bevel=0.015, smooth=False)
        leg.build_object((side * 0.21, 0.0, 0.68), parent=root)
    return root


def build_mob_tejedor() -> bpy.types.Object:
    clear_scene()
    m_robe = make_pbr_mat("M_TejRobe", "gold_embroidery", "#4c366b", "#211634", rough_range=(0.68, 0.92), sheen=0.58, seed=231)
    m_trim = make_pbr_mat("M_TejTrim", "tattered_cloth", "#75529c", "#35244c", rough_range=(0.66, 0.88), seed=232)
    m_iron = _mat_iron()
    m_face = _mat_void_face()
    m_flame = make_emissive_mat("M_TejFlame", "#56f0d4", strength=3.8)
    mats = [m_robe, m_trim, m_iron, m_face, m_flame]

    root = make_empty("mob_tejedor")

    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.20, 1.09,
        lambda t, a: (0.43 * (1.0 - t) ** 0.72 + 0.16) * (1.08 + 0.13 * math.sin(a * 6.0 + t * 2.5)),
        0, segments=28, rings=10, thickness=0.022,
        tatter_fn=lambda a: 0.16 * (0.5 + 0.5 * math.sin(a * 7.0)),
        offset_fn=lambda t: (0.0, -0.10 * (1.0 - t)),
    )
    body.add_tattered_shell(
        (0.0, 0.02), 0.72, 1.11,
        lambda t, a: 0.31 - 0.11 * t,
        1, segments=22, rings=6, thickness=0.018,
        tatter_fn=lambda a: 0.095 * (0.5 + 0.5 * math.cos(a * 6.0)),
    )
    for k in range(5):
        a = -math.pi * 0.85 + k * 0.38
        bx, by = math.cos(a) * 0.35, math.sin(a) * 0.31 - 0.06
        body.add_tube([(bx, by, 0.30), (bx * 1.14, by - 0.08, 0.16), (bx * 1.20, by - 0.14, 0.04)], [0.042, 0.024, 0.008], 0, segments=8)
    body.build_object((0.0, 0.0, 0.68), parent=root)

    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.02, 1.26), 1.14, 0, 3, 4, point_back=0.35, point_up=0.22, eye_spacing=0.048, eye_scale=0.88)
    head.add_sphere((0.014, 0.010, 0.022), (0.0, 0.155, 1.34), (0, 0, 0), 4, u_seg=10, v_seg=6)
    head.add_torus(0.24, 0.010, (0.0, -0.07, 1.32), (math.pi / 2 + 0.15, 0, 0), 4, major_seg=24, minor_seg=6, arc=math.pi * 1.35)
    for ang, ln in ((-0.55, 0.25), (0.0, 0.32), (0.55, 0.25)):
        head.add_tube([(math.sin(ang) * 0.14, -0.06, 1.36), (math.sin(ang) * 0.21, -0.10, 1.36 + ln)], [0.015, 0.004], 2, segments=6)
    head.build_object((0.0, 0.0, 1.09), parent=root)

    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.18, 0.0, 1.01), (-0.30, 0.08, 0.80), (-0.28, 0.19, 0.72)], [(0.085, 0.088), (0.105, 0.095), (0.065, 0.068)], 0, segments=12)
    arm_l.add_tube([(-0.28, 0.19, 0.72), (-0.28, 0.26, 0.69)], [0.026, 0.016], 3, segments=6)
    arm_l.build_object((-0.18, 0.0, 1.01), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.18, 0.0, 1.01), (0.31, 0.08, 0.84), (0.33, 0.20, 0.78)], [(0.085, 0.088), (0.105, 0.095), (0.065, 0.068)], 0, segments=12)
    arm_r.add_tube([(0.33, 0.20, 0.78), (0.34, 0.26, 0.77)], [0.026, 0.018], 3, segments=6)
    # Crooked iron staff + real interlocking chain holding cage lantern!
    arm_r.add_tube([(0.34, 0.22, 0.14), (0.38, 0.24, 0.56), (0.41, 0.26, 0.99), (0.46, 0.30, 1.38), (0.55, 0.36, 1.60), (0.64, 0.42, 1.54)], [0.020, 0.022, 0.024, 0.020, 0.018, 0.014], 2, segments=8)
    arm_r.add_chain((0.64, 0.42, 1.54), (0.64, 0.42, 1.39), 4, 0.012, 0.004, 2)
    _add_lantern(arm_r, (0.64, 0.42, 1.29), 2, 4, scale=1.28, spikes=True)
    arm_r_obj = arm_r.build_object((0.18, 0.0, 1.01), parent=root)
    make_empty("WeaponMount", (0.34, 0.26, 0.78), parent=arm_r_obj)

    make_empty("LegL", (-0.14, 0.0, 0.28), parent=root)
    make_empty("LegR", (0.14, 0.0, 0.28), parent=root)
    return root


def build_mob_escarabajo() -> bpy.types.Object:
    """NEW v3 MOB: Escarabajo de Ceniza (~0.88m) — armored subterranean scarab with pulsing volcanic abdomen!"""
    clear_scene()
    m_chitin = make_pbr_mat("M_ScarChitin", "chitin_armor", "#3e3338", "#1d171c", metallic=0.68, rough_range=(0.24, 0.52), coat=0.45, seed=241)
    m_bronze = _mat_copper()
    m_magma = make_pbr_mat("M_ScarMagma", "magma_basalt", "#4d2318", "#24110b", rough_range=(0.45, 0.76), emissive_strength=2.8, seed=242)
    m_core = make_emissive_mat("M_ScarCore", "#ff5e14", strength=4.2, roughness=0.14)
    m_eye = make_emissive_mat("M_ScarEye", "#ffc933", strength=4.5)
    mats = [m_chitin, m_bronze, m_magma, m_core, m_eye]

    root = make_empty("mob_escarabajo")

    body = PartBuilder("Body", mats)
    # Armored thorax + split arched elytra wing-shells framing pulsing volcanic abdomen!
    body.add_sphere((0.29, 0.30, 0.20), (0.0, 0.14, 0.34), (0.18, 0, 0), 0, u_seg=18, v_seg=12)
    body.add_torus(0.24, 0.022, (0.0, 0.16, 0.38), (0.3, 0, 0), 1, major_seg=22, minor_seg=6)
    # Pulsing glowing magma abdomen bulging out behind thorax!
    body.add_sphere((0.30, 0.42, 0.26), (0.0, -0.28, 0.38), (-0.18, 0, 0), 2, u_seg=18, v_seg=12)
    body.add_sphere((0.18, 0.24, 0.14), (0.0, -0.34, 0.48), (-0.22, 0, 0), 3, u_seg=14, v_seg=10)
    # Split armored elytra wing-shields parted open on back revealing glowing abdomen
    for side in (-1.0, 1.0):
        body.add_sphere((0.18, 0.38, 0.12), (side * 0.22, -0.22, 0.50), (-0.12, side * 0.52, side * -0.24), 0, u_seg=14, v_seg=10)
        body.add_crystal((side * 0.18, -0.10, 0.56), (side * 0.5, -0.5, 0.7), 0.18, 0.036, 1, sides=5)
    # Dorsal ridge horn sweeping up to ~0.88m!
    body.add_tube([(0.0, 0.18, 0.50), (0.0, 0.10, 0.70), (0.0, 0.20, 0.86)], [0.052, 0.032, 0.008], 1, segments=8)
    body.build_object((0.0, 0.0, 0.36), parent=root)

    head = PartBuilder("Head", mats)
    head.add_sphere((0.20, 0.18, 0.14), (0.0, 0.42, 0.28), (0.1, 0, 0), 0, u_seg=14, v_seg=10)
    for side in (-1.0, 1.0):
        head.add_sphere(0.032, (side * 0.14, 0.50, 0.30), (0, 0, 0), 4, u_seg=10, v_seg=8)
        # Forward curved pincer horn
        head.add_tube([(side * 0.12, 0.50, 0.24), (side * 0.20, 0.68, 0.22), (side * 0.08, 0.78, 0.24)], [0.032, 0.022, 0.005], 1, segments=7)
    head.build_object((0.0, 0.34, 0.28), parent=root)

    # ArmL/ArmR as heavy serrated front claws + WeaponMount
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        arm.add_tube([(side * 0.24, 0.28, 0.26), (side * 0.42, 0.42, 0.20), (side * 0.38, 0.54, 0.02)], [0.045, 0.032, 0.016], 0, segments=8)
        obj = arm.build_object((side * 0.24, 0.28, 0.26), parent=root)
        if is_right:
            make_empty("WeaponMount", (side * 0.38, 0.54, 0.20), parent=obj)

    # LegL / LegR holding 3 articulated insect legs per side grounded strictly at Z=0.0!
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        for ly, reach, tip_y in ((0.14, 0.46, 0.24), (-0.08, 0.50, -0.08), (-0.30, 0.46, -0.44)):
            leg.add_tube(
                [(side * 0.22, ly, 0.28), (side * reach, ly + (tip_y - ly) * 0.45, 0.34), (side * (reach + 0.08), tip_y, 0.018)],
                [0.040, 0.030, 0.014], 0, segments=8,
            )
            leg.add_sphere(0.032, (side * reach, ly + (tip_y - ly) * 0.45, 0.34), (0, 0, 0), 1, u_seg=8, v_seg=6)
        leg.build_object((side * 0.22, -0.08, 0.28), parent=root)
    return root


def build_boss_hombre_vacio() -> bpy.types.Object:
    """EL HOMBRE VACÍO v3 (~3.62 m tall, >= 6,500 tris centerpiece!).

    Organic gaunt obsidian void-monarch: 9 sculpted tattered coat ribbons,
    double-tier storm-collar with blackened-silver filigree, REAL open hollow
    ribcage housing a multi-layered pulsing Void Heart + 3 orbital rings + motes,
    5-clawed articulated gaunt hands, cracked faceless mask, 9-wisp antler crown!
    """
    clear_scene()
    m_obsidian = make_pbr_mat("M_VacioCoat", "void_obsidian", "#2f2746", "#151024", rough_range=(0.30, 0.62), sheen=0.52, normal_strength=1.25, tex_size=512, seed=301)
    m_lining = make_pbr_mat("M_VacioLining", "tattered_cloth", "#443066", "#1d1330", rough_range=(0.64, 0.90), sheen=0.5, tex_size=512, seed=302)
    m_porcelain = make_pbr_mat("M_VacioHead", "porcelain", "#3a3250", "#9c74d6", rough_range=(0.14, 0.34), coat=0.82, tex_size=512, seed=303)
    m_ribs = make_pbr_mat("M_VacioRibs", "hammered_metal", "#726a8d", "#2c263b", metallic=0.92, rough_range=(0.20, 0.42), seed=304)
    m_core = make_emissive_mat("M_VacioCore", "#e6cfff", strength=3.4, roughness=0.08)
    m_violet = make_emissive_mat("M_VacioViolet", "#8f42ff", strength=2.9, roughness=0.14)
    m_eyes = make_emissive_mat("M_VacioEyes", "#f4ecff", strength=4.8, roughness=0.08)
    mats = [m_obsidian, m_lining, m_porcelain, m_ribs, m_core, m_violet, m_eyes]

    root = make_empty("boss_hombre_vacio")

    body = PartBuilder("Body", mats)
    # 9 sculpted overlapping flat-ribbon tattered obsidian coat-tails (Z=0.02 .. 1.66)
    tail_specs = [
        (-2.82, 0.14, 0.34, 0.13), (-2.42, 0.05, 0.48, 0.16), (-2.04, 0.01, 0.62, 0.20),
        (-1.78, 0.03, 0.72, 0.20), (-1.57, 0.02, 0.80, 0.24), (-1.36, 0.03, 0.72, 0.20),
        (-1.10, 0.01, 0.62, 0.20), (-0.72, 0.05, 0.48, 0.16), (-0.32, 0.14, 0.34, 0.13),
    ]
    for ang, z_end, flare, w_base in tail_specs:
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca
        pts_m = [
            (ca * 0.22, sa * 0.14, 1.62),
            (ca * (0.29 + flare * 0.26), sa * (0.18 + flare * 0.30) - 0.06, 1.12),
            (ca * (0.37 + flare * 0.56), sa * (0.24 + flare * 0.60) - 0.18, 0.54),
            (ca * (0.44 + flare * 0.76), sa * (0.28 + flare * 0.80) - 0.34, z_end),
        ]
        rings = []
        for idx, (px, py, pz) in enumerate(pts_m):
            f = idx / 3.0
            hw = w_base * (1.0 - f * 0.82) + (0.04 if idx == 1 else 0.0)
            ht = 0.028 * (1.0 - f * 0.62)
            rings.append([
                Vector((px - tx * hw, py - ty * hw, pz)),
                Vector((px + ca * ht, py + sa * ht, pz)),
                Vector((px + tx * hw, py + ty * hw, pz)),
                Vector((px - ca * ht, py - sa * ht, pz)),
            ])
        body.add_loft(rings, 0 if abs(ang + 1.57) > 0.3 else 1, cap_start=True, cap_end=True, smooth=True)
    for side in (-1.0, 1.0):
        body.add_tube([(side * 0.21, 0.08, 1.68), (side * 0.29, 0.05, 1.14), (side * 0.36, -0.03, 0.56), (side * 0.41, -0.16, 0.06)], [(0.115, 0.034), (0.125, 0.028), (0.088, 0.020), (0.018, 0.008)], 1, segments=10)
        # Hanging obsidian chains draped from gaunt waist!
        body.add_chain((side * 0.21, 0.10, 1.66), (side * 0.29, 0.02, 1.24), 6, 0.022, 0.007, 3)

    # Gaunt hourglass waist & layered pelvic filigree ring
    body.add_sphere((0.24, 0.14, 0.14), (0.0, 0.0, 1.60), (0, 0, 0), 0, u_seg=18, v_seg=12)
    body.add_torus(0.22, 0.022, (0.0, 0.0, 1.66), (0, 0, 0), 3, major_seg=26, minor_seg=8)

    # Sculpted organic hollow void ribcage cavity (Z=1.64 .. 2.66)
    for side in (-1.0, 1.0):
        body.add_tube(
            [(side * 0.16, 0.0, 1.64), (side * 0.34, -0.01, 1.94), (side * 0.44, -0.02, 2.28), (side * 0.36, -0.01, 2.54), (side * 0.14, 0.0, 2.65)],
            [(0.078, 0.098), (0.098, 0.118), (0.138, 0.150), (0.160, 0.162), (0.098, 0.115)],
            0, segments=16,
        )
        # 4 sculpted blackened-silver rib-arcs curving into cavity
        for rz, rw, cy in ((1.80, 0.25, 0.09), (2.00, 0.33, 0.11), (2.20, 0.36, 0.12), (2.40, 0.32, 0.11)):
            body.add_tube([(side * rw, cy, rz), (side * (rw - 0.11), cy + 0.035, rz + 0.045), (side * (rw - 0.15), cy + 0.01, rz + 0.095)], [0.025, 0.015, 0.004], 3, segments=7)
            body.add_tube([(side * rw, -cy, rz), (side * (rw - 0.11), -cy - 0.035, rz + 0.045)], [0.023, 0.006], 3, segments=7)
        # Double-tier sharp gothic pauldrons with silver filigree edge
        body.add_tube([(side * 0.26, -0.02, 2.58), (side * 0.52, -0.05, 2.74), (side * 0.78, -0.11, 2.96)], [(0.135, 0.12), (0.10, 0.075), (0.014, 0.024)], 0, segments=10)
        body.add_tube([(side * 0.28, -0.02, 2.50), (side * 0.54, -0.06, 2.58), (side * 0.70, -0.12, 2.66)], [(0.088, 0.065), (0.065, 0.045), (0.012, 0.018)], 3, segments=8)

    # Double-tier pleated high gothic storm-collar behind neck!
    for tier, r_mul, h_off, mat_i in ((0, 1.0, 0.0, 1), (1, 1.18, 0.08, 0)):
        for k in range(-4, 5):
            frac = k / 4.0
            ang = frac * 1.25
            bx = math.sin(ang) * 0.25 * r_mul
            by = -math.cos(ang) * 0.17 * r_mul - 0.04
            body.add_tube(
                [(bx, by, 2.52), (bx * 1.38, by - 0.09, 2.80 + h_off), (bx * 1.68, by - 0.18, 3.04 + h_off - abs(frac) * 0.14)],
                [(0.068, 0.022), (0.074, 0.018), (0.016, 0.008)], mat_i, segments=8,
            )

    # Multi-layered Void Heart + 3 concentric tilted orbital rings + floating ash-shard orbiters!
    body.add_crystal((0.0, 0.0, 2.14), (0, 0, 1), 0.18, 0.076, 4, sides=4)
    body.add_crystal((0.0, 0.0, 2.14), (0, 0, -1), 0.18, 0.076, 4, sides=4)
    body.add_torus(0.22, 0.011, (0.0, 0.0, 2.14), (0.62, 0.38, 0.22), 5, major_seg=32, minor_seg=6)
    body.add_torus(0.165, 0.009, (0.0, 0.0, 2.14), (-0.76, 0.45, -0.35), 3, major_seg=28, minor_seg=6)
    body.add_torus(0.28, 0.010, (0.0, 0.0, 2.14), (math.pi / 2, 0, 0), 5, major_seg=32, minor_seg=6)
    for k in range(6):
        a = k * math.pi / 3.0
        body.add_crystal((math.cos(a) * 0.21, math.sin(a) * 0.08, 2.14 + math.sin(a * 2.0) * 0.12), (math.cos(a), 0, 0.6), 0.058, 0.014, 4, sides=4)
    body.build_object((0.0, 0.0, 1.96), parent=root)

    # Faceless cracked porcelain-obsidian mask & 9-wisp antler crown (~3.62 m top!)
    head = PartBuilder("Head", mats)
    head.add_tube([(0.0, 0.0, 2.60), (0.0, 0.02, 2.80)], [0.068, 0.056], 2, segments=14)
    head.add_sphere((0.150, 0.172, 0.246), (0.0, 0.03, 2.96), (-0.06, 0, 0), 2, u_seg=22, v_seg=16)
    for side in (-1.0, 1.0):
        head.add_box((0.066, 0.022, 0.018), (side * 0.058, 0.194, 2.99), (0, side * 0.26, -side * 0.18), 6, bevel=0.003, smooth=True)
    # 9 tall curved shadow-antler crown wisps!
    crown_specs = [
        (0.0, 0.02, -0.06, 0.56, 0.046),
        (-0.32, 0.14, -0.08, 0.52, 0.042), (0.32, 0.14, -0.08, 0.52, 0.042),
        (-0.68, 0.28, -0.13, 0.45, 0.038), (0.68, 0.28, -0.13, 0.45, 0.038),
        (-1.05, 0.36, -0.17, 0.38, 0.034), (1.05, 0.36, -0.17, 0.38, 0.034),
        (-1.42, 0.42, -0.20, 0.29, 0.028), (1.42, 0.42, -0.20, 0.29, 0.028),
    ]
    for ang, fx, by, h, r0 in crown_specs:
        sx = math.sin(ang) * 0.118
        sy = -0.02 + math.cos(ang) * -0.04
        sz = 3.08
        head.add_tube([(sx, sy, sz), (sx + math.sin(ang) * fx * 0.65, sy + by * 0.5, sz + h * 0.52), (sx + math.sin(ang) * fx * 0.42, sy + by, sz + h)], [r0, r0 * 0.62, 0.006], 0, segments=8)
    head.add_torus(0.32, 0.012, (0.0, -0.08, 3.05), (math.pi / 2 + 0.14, 0, 0), 5, major_seg=32, minor_seg=6, arc=math.pi * 1.48)
    head.build_object((0.0, 0.0, 2.66), parent=root)

    # Elongated gaunt sleeves + 5 multi-jointed obsidian void claws!
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.46, 0.0, 2.54)
        el = (side * 0.68, -0.04, 1.88)
        wr = (side * 0.58, 0.23, 1.28)
        arm.add_tube([sh, el, wr], [(0.118, 0.112), (0.072, 0.078), (0.050, 0.058)], 0, segments=14)
        arm.add_tube([el, (side * 0.74, -0.14, 1.44), (side * 0.80, -0.25, 0.96)], [(0.11, 0.024), (0.075, 0.018), (0.014, 0.008)], 1, segments=8)
        arm.add_tube([el, (side * 0.62, -0.18, 1.50), (side * 0.64, -0.28, 1.14)], [(0.080, 0.020), (0.052, 0.014), (0.012, 0.006)], 0, segments=8)
        arm.add_box((0.072, 0.12, 0.18), (wr[0], wr[1] + 0.03, wr[2] - 0.06), (-0.34, 0, 0), 2, bevel=0.015, smooth=True)
        for fi, (fy, fx_off, ln) in enumerate(((-0.048, 0.0, 0.28), (-0.018, 0.014, 0.34), (0.012, 0.020, 0.38), (0.042, 0.014, 0.33), (0.068, -0.02, 0.25))):
            p0 = (wr[0] + side * fx_off, wr[1] + fy + 0.04, wr[2] - 0.15)
            p1 = (p0[0] + side * -0.04, p0[1] + 0.07, p0[2] - ln * 0.56)
            p2 = (p1[0] + side * -0.08, p1[1] + 0.06, p1[2] - ln * 0.44)
            arm.add_tube([p0, p1, p2], [0.018, 0.011, 0.002], 2 if fi != 2 else 5, segments=7)
            arm.add_sphere(0.016, p1, (0, 0, 0), 3, u_seg=8, v_seg=6)
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (wr[0], wr[1] + 0.10, wr[2] - 0.08), parent=obj)

    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_tube([(side * 0.15, 0.0, 1.56), (side * 0.17, 0.04, 0.86), (side * 0.15, -0.02, 0.24), (side * 0.15, 0.04, 0.04)], [0.098, 0.070, 0.054, 0.058], 0, segments=14)
        leg.add_box((0.118, 0.25, 0.068), (side * 0.15, 0.075, 0.034), (0, 0, 0), 2, bevel=0.016, smooth=True)
        leg.build_object((side * 0.15, 0.0, 1.54), parent=root)
    return root


# ---------------------------------------------------------------------------
# 3. 9 DETAILED 3D WEAPONS (grip at (0,0,0), barrel +Y Blender / -Z Godot)
# ---------------------------------------------------------------------------

def build_wpn_pistola_chispa() -> bpy.types.Object:
    clear_scene()
    m_brass = _mat_brass()
    m_walnut = _mat_walnut()
    m_iron = _mat_iron()
    m_ember = make_emissive_mat("M_SparkEmber", "#ffae36", strength=3.8)
    mats = [m_brass, m_walnut, m_iron, m_ember]
    root = make_empty("wpn_pistola_chispa")
    pb = PartBuilder("Mesh", mats)
    pb.add_tube([(0.0, -0.02, 0.02), (0.0, -0.07, -0.08), (0.0, -0.14, -0.15)], [(0.026, 0.036), (0.024, 0.034), (0.030, 0.038)], 1, segments=12)
    pb.add_sphere((0.035, 0.042, 0.030), (0.0, -0.145, -0.155), (0.5, 0, 0), 0, u_seg=12, v_seg=8)
    pb.add_torus(0.016, 0.004, (0.0, -0.165, -0.175), (0, math.pi / 2, 0), 0, major_seg=12, minor_seg=5)
    pb.add_box((0.058, 0.16, 0.080), (0.0, 0.045, 0.055), (0, 0, 0), 0, bevel=0.009, smooth=False)
    pb.add_torus(0.038, 0.008, (0.0, 0.015, -0.01), (0, math.pi / 2, 0), 0, major_seg=14, minor_seg=6, arc=math.pi)
    pb.add_box((0.010, 0.014, 0.034), (0.0, 0.025, 0.005), (-0.25, 0, 0), 2, bevel=0.002)
    pb.add_cylinder(0.045, 0.045, 0.090, (0.0, 0.075, 0.072), (math.pi / 2, 0, 0), 2, segments=12, bevel=0.004)
    pb.add_cylinder(0.026, 0.022, 0.28, (0.0, 0.255, 0.088), (math.pi / 2, 0, 0), 2, segments=8, bevel=0.004, smooth=False)
    pb.add_cylinder(0.031, 0.031, 0.032, (0.0, 0.34, 0.088), (math.pi / 2, 0, 0), 0, segments=8, smooth=False)
    pb.add_box((0.012, 0.018, 0.028), (0.0, 0.37, 0.120), (0, 0, 0), 0, bevel=0.002)
    pb.add_box((0.034, 0.16, 0.030), (0.0, 0.19, 0.052), (0, 0, 0), 1, bevel=0.005)
    pb.add_box((0.016, 0.052, 0.060), (0.0, 0.00, 0.126), (-0.48, 0, 0), 2, bevel=0.003)
    pb.add_crystal((0.034, 0.042, 0.092), (0, 0, 1), 0.032, 0.013, 3, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_escopeta_cobre() -> bpy.types.Object:
    clear_scene()
    m_copper = _mat_copper()
    m_walnut = _mat_walnut()
    m_iron = _mat_iron()
    m_brass = _mat_brass()
    m_ember = make_emissive_mat("M_EscopEmber", "#ff7020", strength=3.6)
    mats = [m_copper, m_walnut, m_iron, m_brass, m_ember]
    root = make_empty("wpn_escopeta_cobre")
    pb = PartBuilder("Mesh", mats)
    pb.add_tube([(0.0, 0.02, 0.02), (0.0, -0.09, -0.07), (0.0, -0.19, -0.13)], [(0.032, 0.042), (0.030, 0.040), (0.035, 0.052)], 1, segments=12)
    pb.add_box((0.122, 0.145, 0.098), (0.0, 0.07, 0.065), (0, 0, 0), 2, bevel=0.010, smooth=False)
    for side in (-1.0, 1.0):
        pb.add_box((0.020, 0.042, 0.056), (side * 0.032, 0.015, 0.138), (-0.42, 0, 0), 2, bevel=0.004)
        pb.add_box((0.010, 0.014, 0.034), (side * 0.012, 0.025, 0.002), (-0.25, 0, 0), 2, bevel=0.002)
    pb.add_torus(0.042, 0.009, (0.0, 0.02, -0.01), (0, math.pi / 2, 0), 3, major_seg=14, minor_seg=6, arc=math.pi)
    pb.add_box((0.112, 0.22, 0.054), (0.0, 0.25, 0.032), (0, 0, 0), 1, bevel=0.010)
    for side in (-1.0, 1.0):
        pb.add_cylinder(0.039, 0.045, 0.34, (side * 0.040, 0.30, 0.082), (math.pi / 2, 0, 0), 0, segments=18, bevel=0.005)
        pb.add_cylinder(0.045, 0.064, 0.095, (side * 0.040, 0.505, 0.082), (math.pi / 2, 0, 0), 0, segments=18, bevel=0.005)
        pb.add_cylinder(0.046, 0.046, 0.016, (side * 0.040, 0.542, 0.082), (math.pi / 2, 0, 0), 2, segments=14)
        pb.add_cylinder(0.034, 0.034, 0.014, (side * 0.040, 0.525, 0.082), (math.pi / 2, 0, 0), 4, segments=14)
    for y in (0.24, 0.43):
        pb.add_box((0.178, 0.042, 0.100), (0.0, y, 0.082), (0, 0, 0), 3, bevel=0.008, smooth=False)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_rifle_runico() -> bpy.types.Object:
    clear_scene()
    m_iron = _mat_iron()
    m_stock = make_pbr_mat("M_RifleWood", "wood_grain", "#2d333c", "#181c22", rough_range=(0.48, 0.74), seed=411)
    m_brass = _mat_brass()
    m_rune = make_emissive_mat("M_RifleRune", "#1ad8f5", strength=3.4)
    mats = [m_iron, m_stock, m_brass, m_rune]
    root = make_empty("wpn_rifle_runico")
    pb = PartBuilder("Mesh", mats)
    pb.add_box((0.044, 0.066, 0.148), (0.0, -0.01, -0.05), (0.28, 0, 0), 1, bevel=0.008)
    pb.add_box((0.048, 0.30, 0.068), (0.0, -0.11, 0.055), (0, 0, 0), 1, bevel=0.009)
    pb.add_box((0.052, 0.044, 0.128), (0.0, -0.26, 0.030), (0, 0, 0), 2, bevel=0.006)
    pb.add_box((0.062, 0.28, 0.088), (0.0, 0.12, 0.068), (0, 0, 0), 0, bevel=0.008, smooth=False)
    # Brass bolt handle on right receiver
    pb.add_cylinder(0.009, 0.009, 0.065, (0.046, 0.06, 0.082), (0, math.pi / 2, 0), 2, segments=8)
    pb.add_sphere(0.016, (0.078, 0.06, 0.082), (0, 0, 0), 2, u_seg=8, v_seg=6)
    pb.add_cylinder(0.022, 0.018, 0.56, (0.0, 0.36, 0.082), (math.pi / 2, 0, 0), 0, segments=14)
    pb.add_box((0.054, 0.32, 0.058), (0.0, 0.39, 0.078), (0, 0, 0), 0, bevel=0.008, smooth=False)
    for side in (-1.0, 1.0):
        pb.add_box((0.010, 0.26, 0.018), (side * 0.029, 0.38, 0.082), (0, 0, 0), 3, bevel=0.002)
        pb.add_box((0.010, 0.16, 0.016), (side * 0.033, 0.13, 0.070), (0, 0, 0), 3, bevel=0.002)
    for oy in (0.08, 0.20):
        pb.add_box((0.024, 0.024, 0.046), (0.0, oy, 0.125), (0, 0, 0), 2, bevel=0.003)
    pb.add_cylinder(0.029, 0.025, 0.22, (0.0, 0.15, 0.152), (math.pi / 2, 0, 0), 0, segments=16, bevel=0.004)
    pb.add_torus(0.030, 0.006, (0.0, 0.15, 0.152), (math.pi / 2, 0, 0), 2, major_seg=14, minor_seg=5)
    pb.add_cylinder(0.022, 0.022, 0.016, (0.0, 0.262, 0.152), (math.pi / 2, 0, 0), 3, segments=12)
    for sx in (-0.025, 0.025):
        pb.add_box((0.014, 0.125, 0.024), (sx, 0.62, 0.082), (0, 0, 0), 0, bevel=0.003)
    pb.add_crystal((0.0, 0.60, 0.082), (0, 1, 0), 0.095, 0.020, 3, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_baculo_brasas() -> bpy.types.Object:
    clear_scene()
    m_obsidian = make_pbr_mat("M_StaffObs", "void_obsidian", "#2e2736", "#15101b", rough_range=(0.28, 0.58), seed=421)
    m_bronze = _mat_copper()
    m_orb = make_emissive_mat("M_StaffOrb", "#ff4f12", strength=3.6, roughness=0.14)
    m_core = make_emissive_mat("M_StaffCore", "#ffbd33", strength=4.2, roughness=0.10)
    mats = [m_obsidian, m_bronze, m_orb, m_core]
    root = make_empty("wpn_baculo_brasas")
    pb = PartBuilder("Mesh", mats)
    pb.add_tube([(0.0, -0.20, 0.0), (0.008, -0.04, 0.006), (0.0, 0.14, 0.002), (-0.008, 0.30, 0.010), (0.0, 0.42, 0.016)], [0.026, 0.028, 0.026, 0.030, 0.038], 0, segments=10, twist=1.1, smooth=False)
    for y in (-0.06, 0.06, 0.37):
        pb.add_torus(0.036, 0.010, (0.0, y, 0.008), (math.pi / 2, 0, 0), 1, major_seg=16, minor_seg=6)
    pb.add_crystal((0.0, -0.19, 0.0), (0, -1, 0), 0.082, 0.024, 2, sides=5)
    orb_c = Vector((0.0, 0.50, 0.016))
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2.0
        ca, sa = math.cos(ang), math.sin(ang)
        pb.add_tube([(ca * 0.044, 0.39, 0.016 + sa * 0.044), (ca * 0.114, 0.48, 0.016 + sa * 0.114), (ca * 0.070, 0.59, 0.016 + sa * 0.070)], [0.024, 0.018, 0.008], 0, segments=7, smooth=False)
    pb.add_sphere(0.070, orb_c, (0, 0, 0), 2, u_seg=16, v_seg=12)
    pb.add_sphere(0.036, orb_c, (0, 0, 0), 3, u_seg=12, v_seg=8)
    for k in range(3):
        a = k * 2.1
        pb.add_crystal((math.cos(a) * 0.11, 0.54 + (k % 2) * 0.03, 0.016 + math.sin(a) * 0.11), (0, 1, 0), 0.046, 0.013, 3, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_ballesta_doble() -> bpy.types.Object:
    clear_scene()
    m_mahog = _mat_mahogany()
    m_silver = _mat_silver()
    m_brass = _mat_brass()
    m_string = make_emissive_mat("M_BoltGlow", "#6be8ff", strength=3.8)
    mats = [m_mahog, m_silver, m_brass, m_string]
    root = make_empty("wpn_ballesta_doble")
    pb = PartBuilder("Mesh", mats)
    pb.add_box((0.044, 0.060, 0.138), (0.0, -0.015, -0.05), (0.28, 0, 0), 0, bevel=0.008)
    pb.add_box((0.058, 0.48, 0.054), (0.0, 0.16, 0.048), (0, 0, 0), 0, bevel=0.009)
    pb.add_box((0.048, 0.42, 0.018), (0.0, 0.21, 0.078), (0, 0, 0), 1, bevel=0.003)
    pb.add_torus(0.038, 0.008, (0.0, 0.02, -0.01), (0, math.pi / 2, 0), 1, major_seg=14, minor_seg=6, arc=math.pi)
    pb.add_torus(0.052, 0.007, (0.0, 0.48, 0.048), (math.pi / 2, 0, 0), 2, major_seg=14, minor_seg=5, arc=math.pi)
    for z_off, span in ((0.095, 0.26), (0.035, 0.22)):
        for side in (-1.0, 1.0):
            pb.add_tube([(side * 0.03, 0.38, z_off), (side * span * 0.56, 0.34, z_off), (side * span, 0.25, z_off)], [(0.018, 0.014), (0.016, 0.012), (0.012, 0.010)], 1, segments=10)
            pb.add_cylinder(0.022, 0.022, 0.024, (side * span, 0.25, z_off), (0, 0, 0), 2, segments=12)
        pb.add_tube([(-span, 0.25, z_off), (0.0, 0.10, z_off + 0.004), (span, 0.25, z_off)], [0.004, 0.004, 0.004], 1, segments=6)
    pb.add_cylinder(0.009, 0.009, 0.36, (0.0, 0.29, 0.092), (math.pi / 2, 0, 0), 1, segments=8)
    pb.add_crystal((0.0, 0.46, 0.092), (0, 1, 0), 0.095, 0.022, 3, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_canon_eco() -> bpy.types.Object:
    clear_scene()
    m_brass = _mat_brass()
    m_iron = _mat_iron()
    m_copper = _mat_copper()
    m_echo = make_emissive_mat("M_EchoRing", "#3cecd0", strength=3.8)
    mats = [m_brass, m_iron, m_copper, m_echo]
    root = make_empty("wpn_canon_eco")
    pb = PartBuilder("Mesh", mats)
    pb.add_box((0.052, 0.068, 0.145), (0.0, -0.01, -0.055), (0.20, 0, 0), 1, bevel=0.010)
    pb.add_box((0.155, 0.24, 0.122), (0.0, 0.08, 0.065), (0, 0, 0), 1, bevel=0.016, smooth=False)
    pb.add_cylinder(0.086, 0.096, 0.24, (0.0, 0.21, 0.082), (math.pi / 2, 0, 0), 0, segments=22, bevel=0.008)
    pb.add_cylinder(0.096, 0.142, 0.16, (0.0, 0.39, 0.082), (math.pi / 2, 0, 0), 0, segments=24, bevel=0.010)
    pb.add_cylinder(0.11, 0.11, 0.025, (0.0, 0.46, 0.082), (math.pi / 2, 0, 0), 3, segments=20)
    for side in (-1.0, 1.0):
        pb.add_cylinder(0.032, 0.032, 0.20, (side * 0.105, 0.19, 0.082), (math.pi / 2, 0, 0), 2, segments=14, bevel=0.004)
        pb.add_cylinder(0.022, 0.022, 0.018, (side * 0.128, 0.14, 0.11), (0, math.pi / 2, 0), 0, segments=10)
    for y, r, thick in ((0.35, 0.148, 0.012), (0.50, 0.162, 0.011), (0.60, 0.122, 0.009)):
        pb.add_torus(r, thick, (0.0, y, 0.082), (math.pi / 2, 0, 0), 3, major_seg=28, minor_seg=6)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_revolver_vacio() -> bpy.types.Object:
    clear_scene()
    m_bsilver = _mat_black_silver()
    m_obsidian = make_pbr_mat("M_VoidRevObs", "void_obsidian", "#282038", "#110d1d", rough_range=(0.22, 0.48), seed=451)
    m_violet = make_emissive_mat("M_VoidRevGlow", "#b570ff", strength=3.8, roughness=0.10)
    m_white = make_emissive_mat("M_VoidRevCore", "#f3e6ff", strength=4.2, roughness=0.06)
    mats = [m_bsilver, m_obsidian, m_violet, m_white]
    root = make_empty("wpn_revolver_vacio")
    pb = PartBuilder("Mesh", mats)
    pb.add_tube([(0.0, -0.01, 0.02), (0.0, -0.075, -0.07), (0.0, -0.14, -0.16)], [(0.026, 0.036), (0.024, 0.034), (0.018, 0.028)], 1, segments=10, smooth=False)
    pb.add_box((0.048, 0.22, 0.030), (0.0, 0.11, 0.135), (0, 0, 0), 0, bevel=0.005, smooth=False)
    pb.add_box((0.048, 0.22, 0.030), (0.0, 0.11, 0.018), (0, 0, 0), 0, bevel=0.005, smooth=False)
    pb.add_box((0.052, 0.06, 0.13), (0.0, 0.00, 0.076), (0, 0, 0), 0, bevel=0.006, smooth=False)
    pb.add_box((0.052, 0.05, 0.13), (0.0, 0.21, 0.076), (0, 0, 0), 0, bevel=0.006, smooth=False)
    pb.add_cylinder(0.042, 0.042, 0.095, (0.0, 0.105, 0.076), (math.pi / 2, 0, 0), 2, segments=6, smooth=False)
    pb.add_crystal((0.0, 0.055, 0.076), (0, 1, 0), 0.10, 0.028, 3, sides=6)
    pb.add_torus(0.064, 0.006, (0.0, 0.105, 0.076), (0.45, math.pi / 2, 0.35), 2, major_seg=24, minor_seg=6)
    for sz in (0.112, 0.048):
        pb.add_box((0.036, 0.28, 0.026), (0.0, 0.36, sz), (0, 0, 0), 0, bevel=0.004, smooth=False)
    pb.add_box((0.018, 0.26, 0.024), (0.0, 0.36, 0.080), (0, 0, 0), 2, bevel=0.003)
    pb.add_torus(0.044, 0.009, (0.0, 0.455, 0.145), (0, math.pi / 2, -0.55), 0, major_seg=20, minor_seg=6, arc=math.pi * 1.25)
    pb.add_crystal((0.0, -0.02, 0.125), (0, -0.7, 0.7), 0.085, 0.016, 0, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_lanza_rayo() -> bpy.types.Object:
    """NEW v3 WEAPON: Lanza de Rayo (~0.94m) — Tesla copper coil lance & glowing cyan crystal spearhead!"""
    clear_scene()
    m_copper = _mat_copper()
    m_iron = _mat_iron()
    m_walnut = _mat_walnut()
    m_brass = _mat_brass()
    m_arc = make_emissive_mat("M_TeslaArc", "#33f5ff", strength=4.2, roughness=0.10)
    mats = [m_copper, m_iron, m_walnut, m_brass, m_arc]
    root = make_empty("wpn_lanza_rayo")
    pb = PartBuilder("Mesh", mats)
    # Grip + dark walnut handle butt
    pb.add_cylinder(0.024, 0.028, 0.34, (0.0, -0.04, 0.0), (math.pi / 2, 0, 0), 2, segments=12, bevel=0.005)
    pb.add_cylinder(0.036, 0.036, 0.045, (0.0, -0.22, 0.0), (math.pi / 2, 0, 0), 3, segments=10, bevel=0.005)
    # Heavy forged-iron battery cradle housing
    pb.add_box((0.095, 0.18, 0.095), (0.0, 0.18, 0.02), (0, 0, 0), 1, bevel=0.012, smooth=False)
    pb.add_cylinder(0.026, 0.026, 0.14, (0.0, 0.18, 0.072), (math.pi / 2, 0, 0), 4, segments=12)
    # Central iron core rod + 4 stacked copper Tesla coil rings!
    pb.add_cylinder(0.020, 0.016, 0.34, (0.0, 0.42, 0.02), (math.pi / 2, 0, 0), 1, segments=10)
    for idx, y in enumerate((0.30, 0.37, 0.44, 0.51)):
        r = 0.068 - idx * 0.007
        pb.add_torus(r, 0.012, (0.0, y, 0.02), (math.pi / 2, 0, 0), 0, major_seg=22, minor_seg=6)
        pb.add_torus(r + 0.010, 0.005, (0.0, y + 0.02, 0.02), (math.pi / 2, 0, 0), 4, major_seg=18, minor_seg=5)
    # Twin side arc electrodes
    for side in (-1.0, 1.0):
        pb.add_tube([(side * 0.055, 0.25, 0.02), (side * 0.088, 0.46, 0.02), (side * 0.050, 0.58, 0.02)], [0.012, 0.010, 0.006], 3, segments=8)
    # Sharp faceted glowing cyan lightning-crystal spearhead!
    pb.add_crystal((0.0, 0.54, 0.02), (0, 1, 0), 0.18, 0.042, 4, sides=6)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_grimorio_eco() -> bpy.types.Object:
    """NEW v3 WEAPON: Grimorio del Eco (~0.52m) — hovering iron-bound runic spellbook open forward!"""
    clear_scene()
    m_iron = _mat_iron()
    m_leather = make_pbr_mat("M_GrimLeather", "leather", "#3a2540", "#1c1121", rough_range=(0.48, 0.78), seed=461)
    m_brass = _mat_brass()
    m_page = make_pbr_mat("M_GrimPage", "runic_page", "#dfd2b5", "#96805a", rough_range=(0.68, 0.88), emissive_strength=2.4, tex_size=512, seed=462)
    m_glow = make_emissive_mat("M_GrimMote", "#6bf5ea", strength=4.2)
    mats = [m_iron, m_leather, m_brass, m_page, m_glow]
    root = make_empty("wpn_grimorio_eco")
    pb = PartBuilder("Mesh", mats)
    # Brass spine mounting clasp bridging grip (0,0,0) directly to hovering open tome!
    pb.add_tube([(0.0, 0.0, -0.01), (0.0, 0.10, -0.01), (0.0, 0.20, 0.02)], [0.012, 0.010, 0.012], 2, segments=8)
    pb.add_cylinder(0.024, 0.024, 0.30, (0.0, 0.24, 0.02), (0, math.pi / 2, 0), 0, segments=10, bevel=0.004)
    # Left & Right hinged dark-leather/iron-bound covers angled open
    for side in (-1.0, 1.0):
        ang = side * 0.42
        pb.add_box((0.20, 0.29, 0.024), (side * 0.11, 0.24, 0.065), (0, -ang, 0), 1, bevel=0.006, smooth=False)
        # Ornate brass corner clasps
        for cy in (0.11, 0.37):
            pb.add_box((0.048, 0.048, 0.032), (side * 0.19, cy, 0.10), (0, -ang, 0), 2, bevel=0.004, smooth=False)
        # Stacked glowing runic parchment pages curved subtly upward!
        pb.add_box((0.18, 0.26, 0.028), (side * 0.10, 0.24, 0.092), (0, -ang * 0.72, 0), 3, bevel=0.004, smooth=True)
    # Floating raised arcane page & 2 glowing rune crystals hovering above book!
    pb.add_box((0.15, 0.21, 0.008), (0.0, 0.25, 0.165), (-0.16, 0.10, 0.06), 3, bevel=0.002, smooth=True)
    pb.add_crystal((-0.06, 0.28, 0.21), (0, 0.2, 1), 0.085, 0.024, 4, sides=4)
    pb.add_crystal((0.08, 0.30, 0.19), (0, 0.2, 1), 0.068, 0.020, 4, sides=4)
    pb.add_torus(0.14, 0.006, (0.0, 0.26, 0.16), (0.35, 0.15, 0.0), 4, major_seg=24, minor_seg=5)
    # Tiny chain dangling below spine
    pb.add_chain((0.0, 0.18, 0.01), (0.0, 0.14, -0.10), 4, 0.010, 0.003, 2)
    pb.build_object((0, 0, 0), parent=root)
    return root


# ---------------------------------------------------------------------------
# EEVEE High-Sharpness Studio Contact Sheet Renderer
# ---------------------------------------------------------------------------

def _pick_eevee_engine() -> str:
    items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items
    ids = {it.identifier for it in items}
    for cand in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        if cand in ids:
            return cand
    return "BLENDER_EEVEE"


def _setup_studio(scene, res=(1920, 1080), exposure=0.45):
    scene.render.engine = _pick_eevee_engine()
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = exposure
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.048, 0.058, 0.095, 1.0)
    bg.inputs["Strength"].default_value = 0.95
    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])


def _add_studio_lights(scene, target: Vector):
    for name, loc, energy, size, col in (
        ("Key", (target.x + 6.0, target.y + 7.5, target.z + 5.5), 540.0, 4.8, (1.0, 0.90, 0.74)),
        ("Fill", (target.x - 6.8, target.y + 4.5, target.z + 3.2), 210.0, 5.5, (0.58, 0.76, 1.0)),
        ("Rim", (target.x - 1.5, target.y - 7.0, target.z + 5.2), 420.0, 4.8, (0.50, 0.88, 1.0)),
    ):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()


def _render_lineup(out_png, builders, spacing, cam_pos, cam_target, lens=38.0, rotate_z=0.34, add_back_clone=None):
    global _AUTO_CLEAR
    pbr_clear_scene()
    scene = bpy.context.scene
    _setup_studio(scene)
    scene.render.filepath = out_png

    _AUTO_CLEAR = False
    try:
        n = len(builders)
        for idx, (label, fn) in enumerate(builders):
            root = fn()
            root.location = Vector(((idx - (n - 1) * 0.5) * spacing, 0.0, 0.0))
            root.rotation_euler = (0.0, 0.0, rotate_z)
        if add_back_clone is not None:
            cname, cx, cz_rot = add_back_clone
            for label, fn in builders:
                if label == cname:
                    cr = fn()
                    cr.name = f"{cname}_rear"
                    cr.location = Vector((cx, -1.35, 0.0))
                    cr.rotation_euler = (0.0, 0.0, cz_rot)
                    break
    finally:
        _AUTO_CLEAR = True

    f_mat = make_pbr_mat("M_StudioFloor", "stone_moss", "#282e3c", "#181c26", rough_range=(0.74, 0.92), seed=901, uv_scale=4.0)
    fp = PartBuilder("StudioFloor", [f_mat])
    fp.add_box((30.0, 20.0, 0.06), (0.0, 0.0, -0.03), (0, 0, 0), 0, uv_scale=0.5)
    fp.build_object((0, 0, 0))

    t = Vector(cam_target)
    _add_studio_lights(scene, t)
    cd = bpy.data.cameras.new("PreviewCam")
    cd.lens = lens
    co = bpy.data.objects.new("PreviewCam", cd)
    scene.collection.objects.link(co)
    co.location = Vector(cam_pos)
    co.rotation_euler = (t - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] Rendered {out_png}")


def _render_weapons_sheet(out_png: str, wpn_builders):
    global _AUTO_CLEAR
    pbr_clear_scene()
    scene = bpy.context.scene
    _setup_studio(scene, res=(1920, 1080), exposure=0.42)
    scene.render.filepath = out_png

    _AUTO_CLEAR = False
    try:
        # Row 1 (5 weapons top), Row 2 (4 weapons bottom) — HUGE crisp close-ups!
        row_cfg = [(wpn_builders[:5], 1.72, 1.48), (wpn_builders[5:], 0.56, 1.78)]
        for items, z_row, gap in row_cfg:
            n = len(items)
            for idx, (label, fn) in enumerate(items):
                r = fn()
                r.location = Vector(((idx - (n - 1) * 0.5) * gap, 0.0, z_row))
                r.rotation_euler = (0.12, 0.0, -1.26)
                r.scale = (1.45, 1.45, 1.45)
    finally:
        _AUTO_CLEAR = True

    f_mat = make_pbr_mat("M_StudioFloor", "stone_moss", "#282e3c", "#181c26", rough_range=(0.74, 0.92), seed=903, uv_scale=4.0)
    fp = PartBuilder("StudioFloor", [f_mat])
    fp.add_box((22.0, 14.0, 0.06), (0.0, 0.0, -0.03), (0, 0, 0), 0, uv_scale=0.6)
    fp.build_object((0, 0, 0))

    t = Vector((0.0, 0.0, 1.15))
    _add_studio_lights(scene, t)
    cd = bpy.data.cameras.new("PreviewCam")
    cd.lens = 38.0
    co = bpy.data.objects.new("PreviewCam", cd)
    scene.collection.objects.link(co)
    co.location = Vector((0.0, 9.8, 1.90))
    co.rotation_euler = (t - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] Rendered {out_png}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview-dir", default="")
    parser.add_argument("--only-previews", action="store_true")
    args = parser.parse_args(argv)

    heroes_npcs = [
        ("hero_nilo", build_hero_nilo, "assets/models/chars/hero_nilo.glb"),
        ("hero_sera", build_hero_sera, "assets/models/chars/hero_sera.glb"),
        ("hero_bram", build_hero_bram, "assets/models/chars/hero_bram.glb"),
        ("npc_marek", build_npc_marek, "assets/models/chars/npc_marek.glb"),
        ("npc_vela", build_npc_vela, "assets/models/chars/npc_vela.glb"),
        ("npc_oraculo", build_npc_oraculo, "assets/models/chars/npc_oraculo.glb"),
        ("npc_taro", build_npc_taro, "assets/models/chars/npc_taro.glb"),
    ]
    mobs_boss = [
        ("mob_escarabajo", build_mob_escarabajo, "assets/models/chars/mob_escarabajo.glb"),
        ("mob_acechador", build_mob_acechador, "assets/models/chars/mob_acechador.glb"),
        ("mob_escupidor", build_mob_escupidor, "assets/models/chars/mob_escupidor.glb"),
        ("mob_golem", build_mob_golem, "assets/models/chars/mob_golem.glb"),
        ("mob_tejedor", build_mob_tejedor, "assets/models/chars/mob_tejedor.glb"),
        ("boss_hombre_vacio", build_boss_hombre_vacio, "assets/models/chars/boss_hombre_vacio.glb"),
    ]
    weapons = [
        ("wpn_pistola_chispa", build_wpn_pistola_chispa, "assets/models/weapons/wpn_pistola_chispa.glb"),
        ("wpn_escopeta_cobre", build_wpn_escopeta_cobre, "assets/models/weapons/wpn_escopeta_cobre.glb"),
        ("wpn_rifle_runico", build_wpn_rifle_runico, "assets/models/weapons/wpn_rifle_runico.glb"),
        ("wpn_baculo_brasas", build_wpn_baculo_brasas, "assets/models/weapons/wpn_baculo_brasas.glb"),
        ("wpn_ballesta_doble", build_wpn_ballesta_doble, "assets/models/weapons/wpn_ballesta_doble.glb"),
        ("wpn_canon_eco", build_wpn_canon_eco, "assets/models/weapons/wpn_canon_eco.glb"),
        ("wpn_revolver_vacio", build_wpn_revolver_vacio, "assets/models/weapons/wpn_revolver_vacio.glb"),
        ("wpn_lanza_rayo", build_wpn_lanza_rayo, "assets/models/weapons/wpn_lanza_rayo.glb"),
        ("wpn_grimorio_eco", build_wpn_grimorio_eco, "assets/models/weapons/wpn_grimorio_eco.glb"),
    ]

    if not args.only_previews:
        for name, fn, rel_out in heroes_npcs + mobs_boss + weapons:
            root = fn()
            lo, hi, tris = asset_bounds_world(root)
            print(f"[BUILD] {name:<20s} tris={tris:5d} Z=[{lo.z:.3f},{hi.z:.3f}] size=({hi.x-lo.x:.2f},{hi.y-lo.y:.2f},{hi.z-lo.z:.2f})")
            export_godot_glb(str(REPO_ROOT / rel_out), root)

    if args.preview_dir:
        pd = Path(args.preview_dir)
        pd.mkdir(parents=True, exist_ok=True)
        _render_lineup(
            str(pd / "preview_v3_heroes_npcs.png"),
            [(n, f) for n, f, _ in heroes_npcs],
            spacing=1.16,
            cam_pos=(0.0, 9.0, 1.55),
            cam_target=(0.0, 0.0, 0.78),
            lens=38.0,
            rotate_z=0.36,
        )
        _render_lineup(
            str(pd / "preview_v3_mobs_boss.png"),
            [(n, f) for n, f, _ in mobs_boss],
            spacing=1.62,
            cam_pos=(0.85, 11.4, 2.30),
            cam_target=(0.85, -0.1, 1.55),
            lens=36.0,
            rotate_z=0.34,
            add_back_clone=("boss_hombre_vacio", 5.85, 2.55),
        )
        _render_weapons_sheet(str(pd / "preview_v3_weapons.png"), [(n, f) for n, f, _ in weapons])


if __name__ == "__main__":
    main()
