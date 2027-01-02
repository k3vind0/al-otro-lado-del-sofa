"""Build all 21 dark-atmospheric stylized 3D assets (chars, weapons, props) in Blender 5.3.

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python blender/build_characters.py -- --preview-dir <dir>

Convention (Blender Z-up, +Y forward -> Godot Y-up, -Z forward):
  Characters stand on Z=0 facing +Y; right hand is +X; WeaponMount is child of ArmR at hand grip.
  Weapons have grip at (0,0,0), barrel pointing along +Y (Godot -Z), sight rail on +Z (Godot +Y).
  Props stand on Z=0 facing +Y (prop_cofre has separate Lid node pivoted at rear hinge).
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


# ---------------------------------------------------------------------------
# Shared Dark-Atmospheric Material Palette Builders
# ---------------------------------------------------------------------------

_AUTO_CLEAR = True


def clear_scene():
    if _AUTO_CLEAR:
        pbr_clear_scene()


def _mat_dark_shadow_face():
    return make_pbr_mat("M_VoidFace", "void_obsidian", "#181822", "#0f1018", metallic=0.0, rough_range=(0.78, 0.96), seed=91)


def _mat_brass():
    return make_pbr_mat("M_Brass", "hammered_metal", "#c9a152", "#6e5225", metallic=0.92, rough_range=(0.24, 0.46), seed=12)


def _mat_copper():
    return make_pbr_mat("M_Copper", "hammered_metal", "#c4714c", "#5b3222", metallic=0.92, rough_range=(0.26, 0.50), seed=24)


def _mat_dark_iron():
    return make_pbr_mat("M_DarkIron", "hammered_metal", "#4c525d", "#242830", metallic=0.88, rough_range=(0.32, 0.58), seed=33)


def _mat_silver():
    return make_pbr_mat("M_Silver", "hammered_metal", "#bfc7d1", "#687280", metallic=0.95, rough_range=(0.18, 0.38), seed=44)


def _mat_black_silver():
    return make_pbr_mat("M_BlackSilver", "hammered_metal", "#5a6070", "#282b3a", metallic=0.94, rough_range=(0.20, 0.42), seed=55)


def _mat_walnut():
    return make_pbr_mat("M_Walnut", "wood_grain", "#5a3a26", "#2e1c12", metallic=0.0, rough_range=(0.48, 0.76), seed=61)


def _mat_mahogany():
    return make_pbr_mat("M_Mahogany", "wood_grain", "#682c26", "#361614", metallic=0.0, rough_range=(0.44, 0.72), seed=67)


def _mat_leather_dark():
    return make_pbr_mat("M_LeatherDark", "leather", "#3f2e24", "#211813", metallic=0.0, rough_range=(0.45, 0.74), seed=73)


def _mat_boot_slate():
    return make_pbr_mat("M_BootSlate", "leather", "#2d2a30", "#19171c", metallic=0.0, rough_range=(0.50, 0.78), seed=77)


def _mat_bone():
    return make_pbr_mat("M_Bone", "bone_horn", "#cfc3a8", "#6d604b", metallic=0.0, rough_range=(0.46, 0.76), seed=82)


# ---------------------------------------------------------------------------
# Miniature Human Helper Sub-components
# ---------------------------------------------------------------------------

def _add_boot_leg(pb: PartBuilder, side: float, hip_z: float, trouser_mat: int, boot_mat: int, buckle_mat: int | None = None, width_scale: float = 1.0):
    x = side * 0.105 * width_scale
    # Trouser thigh to calf
    pb.add_tube(
        [(x, 0.0, hip_z + 0.04), (x * 1.02, 0.015, hip_z * 0.54), (x * 1.04, 0.00, 0.19)],
        [(0.072 * width_scale, 0.076), (0.062 * width_scale, 0.066), (0.055 * width_scale, 0.058)],
        trouser_mat, segments=12,
    )
    # Boot cuff & ankle
    pb.add_cylinder(0.062 * width_scale, 0.066 * width_scale, 0.05, (x * 1.04, 0.0, 0.19), (0, 0, 0), boot_mat, segments=12, bevel=0.008)
    pb.add_tube(
        [(x * 1.04, 0.0, 0.18), (x * 1.04, 0.01, 0.09), (x * 1.04, 0.03, 0.052)],
        [(0.058 * width_scale, 0.060), (0.054 * width_scale, 0.062), (0.056 * width_scale, 0.068)],
        boot_mat, segments=12,
    )
    # Sculpted leather shoe + heavy sole touching Z=0.0
    pb.add_box((0.105 * width_scale, 0.185, 0.065), (x * 1.04, 0.055, 0.048), (0, 0, 0), boot_mat, bevel=0.018, bevel_segments=2, smooth=True)
    pb.add_box((0.112 * width_scale, 0.196, 0.028), (x * 1.04, 0.056, 0.014), (0, 0, 0), boot_mat, bevel=0.006, smooth=False)
    if buckle_mat is not None:
        pb.add_box((0.032, 0.020, 0.032), (x * 1.04 + side * 0.054 * width_scale, 0.02, 0.165), (0, 0, 0), buckle_mat, bevel=0.004)


def _add_hood(
    pb: PartBuilder,
    center: tuple[float, float, float],
    scale: float,
    cloak_mat: int,
    face_mat: int,
    eye_mat: int,
    *,
    point_back: float = 0.20,
    point_up: float = 0.14,
    eye_slit: bool = False,
    eye_spacing: float = 0.052,
    eye_z_off: float = 0.0,
    eye_scale: float = 1.0,
):
    cx, cy, cz = center
    # Recessed dark shadow head inside hood cavity
    pb.add_sphere((0.118 * scale, 0.115 * scale, 0.132 * scale), (cx, cy + 0.015 * scale, cz), (0, 0, 0), face_mat, u_seg=14, v_seg=10)
    # Glowing eyes inside the dark cavity
    ey = cy + 0.120 * scale
    ez = cz + 0.012 * scale + eye_z_off
    for side in (-1.0, 1.0):
        ex = cx + side * eye_spacing * scale
        if eye_slit:
            pb.add_box(
                (0.034 * scale * eye_scale, 0.014 * scale, 0.012 * scale * eye_scale),
                (ex, ey, ez),
                (0, side * 0.18, -side * 0.12),
                eye_mat, bevel=0.002, smooth=True,
            )
        else:
            pb.add_sphere(
                (0.016 * scale * eye_scale, 0.010 * scale, 0.018 * scale * eye_scale),
                (ex, ey, ez), (0, 0, 0), eye_mat, u_seg=10, v_seg=8,
            )
    # Sculpted overhanging pointed hood (double-walled feeling via thick loft curve opening forward)
    rings = []
    # Trace from back tail tip -> crown -> draped front opening overhang
    profile = [
        (0.0, -0.22 - point_back, 0.03 + point_up, 0.025, 0.022),
        (0.0, -0.17 - point_back * 0.55, 0.06 + point_up * 0.55, 0.078, 0.085),
        (0.0, -0.09, 0.05, 0.140, 0.155),
        (0.0, 0.00, 0.03, 0.168, 0.178),
        (0.0, 0.08, 0.02, 0.166, 0.174),
        (0.0, 0.145, 0.00, 0.148, 0.152),
    ]
    n_s = 18
    for idx, (ox, oy, oz, rx, rz) in enumerate(profile):
        ring = []
        for s in range(n_s):
            a = 2.0 * math.pi * s / n_s
            px = cx + ox + math.cos(a) * rx * scale
            pz = cz + oz + math.sin(a) * rz * scale
            py = cy + oy * scale
            # Pull front lip slightly forward at the top peak (Little Nightmares raincoat hood silhouette!)
            if idx == len(profile) - 1:
                peak = max(0.0, math.sin(a))
                py += (0.045 * peak - 0.015 * (1.0 - peak)) * scale
                pz -= (0.025 * (1.0 - peak)) * scale
            # Tuck bottom open around collar
            if math.sin(a) < -0.55 and idx >= 2:
                pz = max(pz, cz - 0.14 * scale)
            ring.append(Vector((px, py, pz)))
        rings.append(ring)
    # Build outer hood + inner recessed rim lip by folding back in
    last = rings[-1]
    inner_lip = [Vector((cx + (p.x - cx) * 0.84, p.y - 0.04 * scale, cz + (p.z - cz) * 0.82)) for p in last]
    inner_deep = [Vector((cx + (p.x - cx) * 0.72, p.y - 0.13 * scale, cz + (p.z - cz) * 0.72)) for p in last]
    rings.extend([inner_lip, inner_deep])
    pb.add_loft(rings, cloak_mat, cap_start=True, cap_end=False, smooth=True, uv_scale=(2.2, 1.8))


def _add_lantern(pb: PartBuilder, pos: tuple[float, float, float], metal_mat: int, glow_mat: int, scale: float = 1.0):
    x, y, z = pos
    # Top cap & hanging ring
    pb.add_torus(0.024 * scale, 0.005 * scale, (x, y, z + 0.088 * scale), (math.pi / 2, 0, 0), metal_mat, major_seg=12, minor_seg=6)
    pb.add_cylinder(0.056 * scale, 0.020 * scale, 0.042 * scale, (x, y, z + 0.058 * scale), (0, 0, 0), metal_mat, segments=8, smooth=False)
    # Glowing core glass
    pb.add_cylinder(0.036 * scale, 0.032 * scale, 0.086 * scale, (x, y, z), (0, 0, 0), glow_mat, segments=8, smooth=True)
    # 4 corner cage bars
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        bx = x + math.cos(ang) * 0.044 * scale
        by = y + math.sin(ang) * 0.044 * scale
        pb.add_cylinder(0.006 * scale, 0.006 * scale, 0.095 * scale, (bx, by, z), (0, 0, 0), metal_mat, segments=6, smooth=False)
    # Bottom base rim
    pb.add_cylinder(0.046 * scale, 0.052 * scale, 0.022 * scale, (x, y, z - 0.050 * scale), (0, 0, 0), metal_mat, segments=8, smooth=False)


# ---------------------------------------------------------------------------
# 1. HEROES & NPCs (5 articulated characters)
# ---------------------------------------------------------------------------

def build_hero_nilo() -> bpy.types.Object:
    clear_scene()
    m_coat = make_pbr_mat("M_NiloCoat", "cloth_weave", "#c49438", "#7a531d", rough_range=(0.64, 0.88), sheen=0.45, seed=101)
    m_scarf = make_pbr_mat("M_NiloScarf", "tattered_cloth", "#393e48", "#20242c", rough_range=(0.76, 0.95), sheen=0.55, seed=102)
    m_boots = _mat_boot_slate()
    m_brass = _mat_brass()
    m_leather = _mat_leather_dark()
    m_face = _mat_dark_shadow_face()
    m_eye = make_emissive_mat("M_NiloEye", "#fff3cf", strength=4.2)
    m_lantern = make_emissive_mat("M_NiloLantern", "#ffbb4a", strength=5.5)
    mats = [m_coat, m_scarf, m_boots, m_brass, m_leather, m_face, m_eye, m_lantern]

    root = make_empty("hero_nilo")

    # Body (iconic weathered ochre A-line raincoat with pleated drape, charcoal scarf & visible hip brass lantern)
    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.34, 0.85,
        lambda t, a: (0.24 - 0.095 * t + 0.022 * math.cos(a * 5.0) * (1.0 - t)) * (1.10 if abs(math.cos(a)) > 0.45 else 0.90),
        0, segments=26, rings=8, thickness=0.026,
        tatter_fn=lambda a: 0.018 * (0.5 + 0.5 * math.sin(a * 5.0)),
    )
    # Front rain flap & horn buttons
    body.add_box((0.056, 0.028, 0.44), (0.0, 0.168, 0.59), (-0.12, 0, 0), 0, bevel=0.008, smooth=True)
    for bz in (0.48, 0.58, 0.68):
        body.add_cylinder(0.014, 0.014, 0.018, (0.0, 0.19 - (bz - 0.48) * 0.12, bz), (math.pi / 2, 0, 0), 4, segments=10)
    # Crossbody satchel strap + hip brass lantern shifted outward-forward on left (-X, +Y)
    body.add_torus(0.165, 0.016, (0.0, 0.01, 0.64), (0.10, 0.68, 0.0), 4, major_seg=24, minor_seg=8)
    body.add_box((0.078, 0.13, 0.12), (-0.21, -0.04, 0.44), (0.05, 0.22, 0.1), 4, bevel=0.014, smooth=True)
    body.add_box((0.026, 0.040, 0.030), (-0.245, -0.03, 0.44), (0, 0.2, 0), 3, bevel=0.004)
    # Leather belt + brass buckle
    body.add_cylinder(0.175, 0.185, 0.048, (0.0, 0.0, 0.58), (0, 0, 0), 4, segments=18, bevel=0.006)
    body.add_box((0.062, 0.032, 0.054), (0.0, 0.178, 0.58), (0, 0, 0), 3, bevel=0.006)
    _add_lantern(body, (-0.19, 0.17, 0.44), 3, 7, scale=1.18)
    # Charcoal scarf wrapped thick around neck + twin trailing tails at back
    body.add_torus(0.148, 0.046, (0.0, 0.0, 0.85), (0.08, 0.0, 0.0), 1, major_seg=20, minor_seg=10)
    body.add_tube([(0.05, -0.14, 0.84), (0.09, -0.22, 0.68), (0.11, -0.29, 0.49)], [(0.045, 0.018), (0.055, 0.016), (0.062, 0.014)], 1, segments=10)
    body.add_tube([(-0.04, -0.14, 0.82), (-0.08, -0.20, 0.69), (-0.11, -0.24, 0.56)], [(0.038, 0.016), (0.046, 0.015), (0.052, 0.012)], 1, segments=10)
    body.build_object((0.0, 0.0, 0.56), parent=root)

    # Head (oversized pointed raincoat hood pulled low — Little Nightmares signature!)
    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.01, 0.99), 1.08, 0, 5, 6, point_back=0.22, point_up=0.14, eye_scale=0.95)
    head.build_object((0.0, 0.0, 0.86), parent=root)

    # ArmL
    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.16, 0.0, 0.78), (-0.23, 0.02, 0.62), (-0.25, 0.07, 0.49)], [(0.066, 0.068), (0.058, 0.060), (0.064, 0.066)], 0, segments=12)
    arm_l.add_sphere(0.042, (-0.25, 0.085, 0.46), (0, 0, 0), 2, u_seg=10, v_seg=8)
    arm_l.build_object((-0.16, 0.0, 0.78), parent=root)

    # ArmR (angled slightly forward for weapon grip)
    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.16, 0.0, 0.78), (0.24, 0.06, 0.64), (0.26, 0.19, 0.59)], [(0.066, 0.068), (0.058, 0.060), (0.064, 0.066)], 0, segments=12)
    arm_r.add_sphere(0.044, (0.26, 0.225, 0.59), (0, 0, 0), 2, u_seg=10, v_seg=8)
    arm_r_obj = arm_r.build_object((0.16, 0.0, 0.78), parent=root)
    make_empty("WeaponMount", (0.26, 0.26, 0.60), parent=arm_r_obj)

    # LegL / LegR
    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.36, 1, 2, 3)
    leg_l.build_object((-0.105, 0.0, 0.36), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.36, 1, 2, 3)
    leg_r.build_object((0.105, 0.0, 0.36), parent=root)
    return root


def build_hero_sera() -> bpy.types.Object:
    clear_scene()
    m_coat = make_pbr_mat("M_SeraCoat", "cloth_weave", "#364059", "#1e2436", rough_range=(0.62, 0.86), sheen=0.4, seed=111)
    m_scarf = make_pbr_mat("M_SeraScarf", "tattered_cloth", "#9b2a2f", "#531518", rough_range=(0.74, 0.94), sheen=0.55, seed=112)
    m_mask = make_pbr_mat("M_SeraMask", "porcelain", "#dfd6c7", "#48423f", rough_range=(0.14, 0.42), coat=0.65, seed=113)
    m_bronze = _mat_copper()
    m_leather = _mat_leather_dark()
    m_boots = _mat_boot_slate()
    m_face = _mat_dark_shadow_face()
    m_eye = make_emissive_mat("M_SeraEye", "#ffad33", strength=5.0)
    mats = [m_coat, m_scarf, m_mask, m_bronze, m_leather, m_boots, m_face, m_eye]

    root = make_empty("hero_sera")

    body = PartBuilder("Body", mats)
    # Tailored sentinel coat with vertical pleats flaring gently into split coattails
    body.add_tattered_shell(
        (0.0, 0.0), 0.28, 0.85,
        lambda t, a: (0.23 - 0.09 * t + 0.020 * math.cos(a * 6.0) * (1.0 - t)) * (1.08 if abs(math.cos(a)) > 0.45 else 0.88),
        0, segments=26, rings=8, thickness=0.024,
        tatter_fn=lambda a: 0.042 * max(0.0, math.cos(a * 3.0)) + 0.012,
    )
    # Tapered shoulder capelet mantle with bronze clasp
    body.add_tattered_shell(
        (0.0, -0.01), 0.68, 0.86,
        lambda t, a: (0.23 - 0.08 * t) * (1.08 if abs(math.cos(a)) > 0.4 else 0.90),
        0, segments=22, rings=5, thickness=0.018,
        tatter_fn=lambda a: 0.026 * (0.5 + 0.5 * math.sin(a * 7.0)),
    )
    body.add_cylinder(0.028, 0.028, 0.022, (0.0, 0.17, 0.79), (math.pi / 2, 0, 0), 3, segments=12)
    # Bandolier + belted dagger sheath at right hip
    body.add_cylinder(0.168, 0.172, 0.055, (0.0, 0.0, 0.56), (0, 0, 0), 4, segments=18)
    body.add_box((0.058, 0.032, 0.054), (0.0, 0.17, 0.56), (0, 0, 0), 3, bevel=0.005)
    body.add_torus(0.17, 0.016, (0.0, 0.01, 0.66), (0.08, -0.66, 0.0), 4, major_seg=22, minor_seg=7)
    body.add_cylinder(0.014, 0.026, 0.28, (-0.19, -0.05, 0.43), (0.55, 0.28, 0.0), 4, segments=8)
    body.add_box((0.06, 0.02, 0.02), (-0.16, 0.02, 0.54), (0.55, 0.28, 0.0), 3, bevel=0.003)
    # Tattered crimson scarf sweeping dramatically over left shoulder
    body.add_torus(0.138, 0.042, (0.0, 0.0, 0.85), (0.08, 0, 0), 1, major_seg=20, minor_seg=10)
    body.add_tube([(-0.07, -0.11, 0.84), (-0.18, -0.24, 0.73), (-0.24, -0.36, 0.56), (-0.20, -0.44, 0.39)], [(0.055, 0.016), (0.075, 0.014), (0.068, 0.012), (0.036, 0.010)], 1, segments=10)
    body.add_tube([(0.06, -0.12, 0.83), (0.12, -0.25, 0.68), (0.16, -0.32, 0.50)], [(0.042, 0.015), (0.052, 0.012), (0.028, 0.009)], 1, segments=10)
    body.build_object((0.0, 0.0, 0.56), parent=root)

    # Head (dark hood + pale cracked porcelain mask with glowing amber slit eyes!)
    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, -0.01, 0.99), 1.02, 0, 6, 7, point_back=0.26, point_up=0.16, eye_slit=True, eye_spacing=0.048, eye_z_off=0.01)
    # Sculpted cracked porcelain face-plate slightly proud of dark head
    head.add_sphere((0.106, 0.060, 0.130), (0.0, 0.095, 0.985), (-0.08, 0, 0), 2, u_seg=16, v_seg=12)
    # Sharp amber glowing eye slits embedded on mask front
    for side in (-1.0, 1.0):
        head.add_box((0.038, 0.016, 0.011), (side * 0.046, 0.148, 1.008), (0, side * 0.22, -side * 0.16), 7, bevel=0.002)
    # Carved bronze brow crescent ornament atop hood
    head.add_torus(0.082, 0.012, (0.0, 0.115, 1.09), (1.35, 0, 0), 3, major_seg=16, minor_seg=6, arc=math.pi)
    head.build_object((0.0, 0.0, 0.86), parent=root)

    # ArmL (bronze bracer)
    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.16, 0.0, 0.78), (-0.23, 0.01, 0.61), (-0.24, 0.08, 0.47)], [(0.056, 0.058), (0.046, 0.048), (0.048, 0.050)], 0, segments=12)
    arm_l.add_cylinder(0.048, 0.044, 0.09, (-0.238, 0.06, 0.51), (0.35, 0.0, 0.0), 3, segments=10, bevel=0.005)
    arm_l.add_sphere(0.036, (-0.245, 0.10, 0.44), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_l.build_object((-0.16, 0.0, 0.78), parent=root)

    # ArmR
    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.16, 0.0, 0.78), (0.23, 0.06, 0.65), (0.25, 0.19, 0.60)], [(0.056, 0.058), (0.046, 0.048), (0.048, 0.050)], 0, segments=12)
    arm_r.add_cylinder(0.048, 0.044, 0.09, (0.244, 0.15, 0.615), (1.1, 0.0, -0.1), 3, segments=10, bevel=0.005)
    arm_r.add_sphere(0.038, (0.25, 0.225, 0.60), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_r_obj = arm_r.build_object((0.16, 0.0, 0.78), parent=root)
    make_empty("WeaponMount", (0.25, 0.26, 0.61), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.36, 0, 5, 3, width_scale=0.92)
    leg_l.build_object((-0.098, 0.0, 0.36), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.36, 0, 5, 3, width_scale=0.92)
    leg_r.build_object((0.098, 0.0, 0.36), parent=root)
    return root


def build_hero_bram() -> bpy.types.Object:
    clear_scene()
    m_coat = make_pbr_mat("M_BramCoat", "leather", "#523a29", "#2a1d15", rough_range=(0.48, 0.78), seed=121)
    m_gear_brass = _mat_brass()
    m_copper = _mat_copper()
    m_iron = _mat_dark_iron()
    m_boots = _mat_boot_slate()
    m_cloth = make_pbr_mat("M_BramMask", "cloth_weave", "#34363c", "#1d1f24", rough_range=(0.76, 0.94), seed=122)
    m_visor = make_emissive_mat("M_BramVisor", "#22b8cf", strength=2.6)
    m_ember = make_emissive_mat("M_BramEmber", "#ff681c", strength=3.6)
    mats = [m_coat, m_gear_brass, m_copper, m_iron, m_boots, m_cloth, m_visor, m_ember]

    root = make_empty("hero_bram")

    # Stocky tinker-smith belted trenchcoat (sculpted waist taper, NOT a stiff bell cone!)
    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.34, 0.86,
        lambda t, a: (0.26 - 0.06 * math.sin(t * math.pi) - 0.04 * t + 0.016 * math.cos(a * 4.0) * (1.0 - t)) * (1.14 if abs(math.cos(a)) > 0.4 else 0.88),
        0, segments=24, rings=8, thickness=0.030,
    )
    # Reinforced leather shoulder pads & rivets
    for side in (-1.0, 1.0):
        body.add_sphere((0.12, 0.12, 0.08), (side * 0.22, 0.0, 0.82), (0, side * 0.38, 0), 0, u_seg=12, v_seg=8)
        body.add_sphere((0.09, 0.09, 0.035), (side * 0.24, 0.0, 0.84), (0, side * 0.42, 0), 1, u_seg=10, v_seg=6)
    # Heavy brass belt + twin straps
    body.add_cylinder(0.225, 0.235, 0.068, (0.0, 0.0, 0.56), (0, 0, 0), 3, segments=18, bevel=0.008)
    body.add_box((0.09, 0.04, 0.072), (0.0, 0.23, 0.56), (0, 0, 0), 1, bevel=0.008)
    body.add_torus(0.21, 0.022, (0.0, 0.0, 0.72), (0.08, 0.55, 0.0), 0, major_seg=22, minor_seg=8)
    # Rolled leather collar
    body.add_torus(0.165, 0.048, (0.0, -0.01, 0.87), (0.06, 0, 0), 0, major_seg=20, minor_seg=10)

    # Metallic gear-and-boiler backpack
    body.add_box((0.30, 0.18, 0.34), (0.0, -0.25, 0.67), (0, 0, 0), 3, bevel=0.022, smooth=False)
    # Glowing ember pressure tank
    body.add_cylinder(0.062, 0.062, 0.24, (-0.075, -0.34, 0.67), (0, 0, 0), 7, segments=14)
    for cz in (0.55, 0.67, 0.79):
        body.add_torus(0.065, 0.011, (-0.075, -0.34, cz), (0, 0, 0), 1, major_seg=16, minor_seg=6)
    # Interlocking brass gears on backpack (shifted outward so silhouette peeks cleanly from front 3/4!)
    body.add_gear((0.16, -0.28, 0.78), (math.pi / 2, 0.15, 0), 0.115, 0.082, 0.026, 9, 1)
    body.add_gear((0.20, -0.32, 0.63), (math.pi / 2, 0.3, 0), 0.082, 0.056, 0.024, 7, 2)
    # Copper exhaust chimney rising visibly over left shoulder
    body.add_cylinder(0.032, 0.042, 0.34, (-0.18, -0.22, 1.00), (-0.10, -0.18, 0), 2, segments=10, bevel=0.005)
    body.add_torus(0.044, 0.010, (-0.21, -0.24, 1.17), (-0.10, -0.18, 0), 1, major_seg=12, minor_seg=6)
    body.add_sphere(0.030, (-0.21, -0.24, 1.18), (0, 0, 0), 7, u_seg=8, v_seg=6)
    body.build_object((0.0, 0.0, 0.56), parent=root)

    # Head (leather aviator helmet + oversized brass double-lens glowing goggles + cloth mask)
    head = PartBuilder("Head", mats)
    head.add_sphere((0.145, 0.150, 0.155), (0.0, 0.0, 1.03), (0, 0, 0), 0, u_seg=18, v_seg=12)
    # Ear flaps + forehead seam ridge
    for side in (-1.0, 1.0):
        head.add_box((0.048, 0.11, 0.13), (side * 0.135, -0.01, 0.97), (0, side * 0.12, 0), 0, bevel=0.012, smooth=True)
        head.add_cylinder(0.024, 0.024, 0.022, (side * 0.16, 0.0, 0.98), (0, math.pi / 2, 0), 1, segments=10)
    head.add_box((0.048, 0.26, 0.048), (0.0, -0.01, 1.175), (0.08, 0, 0), 0, bevel=0.010, smooth=True)
    # Cloth respirator / lower face guard
    head.add_box((0.165, 0.11, 0.105), (0.0, 0.095, 0.945), (0.18, 0, 0), 5, bevel=0.022, smooth=True)
    head.add_cylinder(0.026, 0.030, 0.035, (0.0, 0.152, 0.93), (math.pi / 2, 0, 0), 1, segments=10)
    # Thick brass aviator goggles strap + recessed bevel rims + deep cyan-teal lenses!
    head.add_torus(0.148, 0.022, (0.0, 0.0, 1.045), (0.05, 0, 0), 5, major_seg=22, minor_seg=8)
    for side in (-1.0, 1.0):
        head.add_cylinder(0.056, 0.062, 0.072, (side * 0.060, 0.142, 1.042), (math.pi / 2, 0, side * 0.14), 1, segments=16, bevel=0.008)
        head.add_torus(0.046, 0.011, (side * 0.060, 0.174, 1.042), (math.pi / 2, 0, side * 0.14), 3, major_seg=16, minor_seg=6)
        head.add_cylinder(0.039, 0.039, 0.014, (side * 0.060, 0.168, 1.042), (math.pi / 2, 0, side * 0.14), 6, segments=14)
    head.add_box((0.042, 0.042, 0.026), (0.0, 0.148, 1.046), (0, 0, 0), 1, bevel=0.005)
    head.build_object((0.0, 0.0, 0.87), parent=root)

    # Stocky Arms
    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.20, 0.0, 0.79), (-0.28, 0.02, 0.62), (-0.29, 0.08, 0.49)], [(0.076, 0.078), (0.068, 0.070), (0.072, 0.074)], 0, segments=12)
    arm_l.add_cylinder(0.068, 0.062, 0.075, (-0.286, 0.055, 0.525), (0.38, 0, 0), 1, segments=12, bevel=0.006)
    arm_l.add_sphere(0.048, (-0.29, 0.095, 0.455), (0, 0, 0), 4, u_seg=10, v_seg=8)
    arm_l.build_object((-0.20, 0.0, 0.79), parent=root)

    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.20, 0.0, 0.79), (0.28, 0.07, 0.65), (0.30, 0.21, 0.60)], [(0.076, 0.078), (0.068, 0.070), (0.072, 0.074)], 0, segments=12)
    arm_r.add_cylinder(0.068, 0.062, 0.075, (0.294, 0.17, 0.615), (1.12, 0, -0.08), 1, segments=12, bevel=0.006)
    arm_r.add_sphere(0.048, (0.30, 0.245, 0.60), (0, 0, 0), 4, u_seg=10, v_seg=8)
    arm_r_obj = arm_r.build_object((0.20, 0.0, 0.79), parent=root)
    make_empty("WeaponMount", (0.30, 0.28, 0.61), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.36, 5, 4, 1, width_scale=1.18)
    leg_l.build_object((-0.124, 0.0, 0.36), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.36, 5, 4, 1, width_scale=1.18)
    leg_r.build_object((0.124, 0.0, 0.36), parent=root)
    return root


def build_npc_marek() -> bpy.types.Object:
    clear_scene()
    m_tunic = make_pbr_mat("M_MarekTunic", "cloth_weave", "#363338", "#1d1b20", rough_range=(0.76, 0.94), seed=131)
    m_apron = make_pbr_mat("M_MarekApron", "leather", "#703c23", "#361a0e", rough_range=(0.48, 0.78), seed=132)
    m_iron = _mat_dark_iron()
    m_brass = _mat_brass()
    m_wood = _mat_walnut()
    m_boots = _mat_boot_slate()
    m_ember = make_emissive_mat("M_MarekEmber", "#ff8428", strength=5.8)
    mats = [m_tunic, m_apron, m_iron, m_brass, m_wood, m_boots, m_ember]

    root = make_empty("npc_marek")

    # Tall broad-shouldered subterranean blacksmith (~1.50 m) with clean strapped leather apron
    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.42, 1.05,
        lambda t, a: ((0.24 - 0.02 * math.sin(t * math.pi) + 0.03 * t) * (1.0 - 0.24 * max(0.0, (t - 0.78) / 0.22))) * (1.20 if abs(math.cos(a)) > 0.35 else 0.85),
        0, segments=22, rings=8, thickness=0.030,
    )
    # Heavy vertical strapped leather smith's apron proud of chest & knees (zero chest clipping!)
    body.add_box((0.30, 0.042, 0.30), (0.0, 0.245, 0.86), (0.0, 0, 0), 1, bevel=0.014, smooth=True)
    body.add_box((0.36, 0.046, 0.38), (0.0, 0.252, 0.56), (0.0, 0, 0), 1, bevel=0.016, smooth=True)
    for rx in (-0.12, 0.12):
        body.add_box((0.045, 0.04, 0.16), (rx, 0.21, 1.01), (0.35, 0, 0), 1, bevel=0.006)
        body.add_cylinder(0.016, 0.016, 0.02, (rx, 0.268, 0.96), (math.pi / 2, 0, 0), 3, segments=8)
    body.add_box((0.20, 0.04, 0.13), (0.0, 0.278, 0.62), (0, 0, 0), 1, bevel=0.012, smooth=True)
    # Heavy shoulder iron pauldrons
    for side in (-1.0, 1.0):
        body.add_sphere((0.135, 0.135, 0.095), (side * 0.27, 0.0, 1.02), (0, side * 0.42, 0), 2, u_seg=12, v_seg=8)
        body.add_torus(0.105, 0.014, (side * 0.27, 0.0, 1.00), (0, side * 0.42, 0), 3, major_seg=14, minor_seg=6)
    # Thick smith belt + brass buckle
    body.add_cylinder(0.245, 0.255, 0.070, (0.0, 0.0, 0.72), (0, 0, 0), 1, segments=18)
    body.add_box((0.095, 0.042, 0.076), (0.0, 0.278, 0.72), (0, 0, 0), 3, bevel=0.008)
    body.build_object((0.0, 0.0, 0.72), parent=root)

    # Head (angular forged-iron smith helm with recessed warm forge-glow visor slit!)
    head = PartBuilder("Head", mats)
    head.add_cylinder(0.155, 0.130, 0.28, (0.0, 0.0, 1.24), (0, 0, 0), 2, segments=8, bevel=0.022, smooth=False)
    head.add_cylinder(0.135, 0.045, 0.14, (0.0, -0.01, 1.43), (0.08, 0, 0), 2, segments=8, bevel=0.012, smooth=False)
    # Brow crest & sloping visor brim
    head.add_box((0.28, 0.18, 0.062), (0.0, 0.105, 1.31), (0.24, 0, 0), 2, bevel=0.012, smooth=False)
    head.add_box((0.055, 0.28, 0.09), (0.0, 0.0, 1.41), (0, 0, 0), 3, bevel=0.010, smooth=False)
    # Warm glowing horizontal furnace-visor slit
    head.add_box((0.18, 0.028, 0.032), (0.0, 0.142, 1.245), (0, 0, 0), 6, bevel=0.004)
    # Armored riveted jaw guard
    head.add_box((0.21, 0.105, 0.135), (0.0, 0.105, 1.13), (0.14, 0, 0), 1, bevel=0.018, smooth=True)
    head.build_object((0.0, 0.0, 1.08), parent=root)

    # ArmL (heavy leather wrapped bracer resting near hip)
    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.26, 0.0, 0.99), (-0.34, 0.02, 0.78), (-0.33, 0.08, 0.59)], [(0.086, 0.088), (0.072, 0.074), (0.070, 0.072)], 0, segments=12)
    arm_l.add_cylinder(0.072, 0.068, 0.14, (-0.335, 0.05, 0.65), (0.32, 0, 0), 1, segments=12, bevel=0.006)
    arm_l.add_sphere(0.055, (-0.33, 0.10, 0.55), (0, 0, 0), 5, u_seg=10, v_seg=8)
    arm_l.build_object((-0.26, 0.0, 0.99), parent=root)

    # ArmR holding glowing forge-hammer resting firmly at his side!
    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.26, 0.0, 0.99), (0.35, 0.05, 0.79), (0.36, 0.14, 0.60)], [(0.086, 0.088), (0.072, 0.074), (0.070, 0.072)], 0, segments=12)
    arm_r.add_cylinder(0.072, 0.068, 0.14, (0.355, 0.10, 0.67), (0.42, 0, 0), 1, segments=12, bevel=0.006)
    arm_r.add_sphere(0.056, (0.36, 0.155, 0.56), (0, 0, 0), 5, u_seg=10, v_seg=8)
    # Forge-hammer resting down toward ground right beside right leg
    arm_r.add_cylinder(0.024, 0.026, 0.76, (0.39, 0.16, 0.44), (0.14, -0.08, 0.0), 4, segments=10)
    arm_r.add_box((0.14, 0.25, 0.15), (0.42, 0.20, 0.12), (0.14, -0.08, 0.0), 2, bevel=0.018, smooth=False)
    arm_r.add_box((0.148, 0.048, 0.158), (0.42, 0.20, 0.12), (0.14, -0.08, 0.0), 6, bevel=0.005, smooth=False)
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
    m_cloak = make_pbr_mat("M_VelaCloak", "cloth_weave", "#5c969b", "#2d5156", rough_range=(0.66, 0.90), sheen=0.5, seed=141)
    m_tunic = make_pbr_mat("M_VelaTunic", "cloth_weave", "#36404a", "#1e242c", rough_range=(0.74, 0.92), seed=142)
    m_silver = _mat_silver()
    m_brass = _mat_brass()
    m_boots = _mat_boot_slate()
    m_face = _mat_dark_shadow_face()
    m_star = make_emissive_mat("M_VelaStar", "#a6f6ff", strength=5.4)
    mats = [m_cloak, m_tunic, m_silver, m_brass, m_boots, m_face, m_star]

    root = make_empty("npc_vela")

    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.24, 0.80,
        lambda t, a: (0.28 - 0.14 * t) * (1.06 if abs(math.cos(a)) > 0.45 else 0.92),
        0, segments=22, rings=7, thickness=0.022,
        tatter_fn=lambda a: 0.03 * (0.5 + 0.5 * math.cos(a * 6.0)),
    )
    # Shoulder mantle + silver diamond clasp
    body.add_tattered_shell(
        (0.0, 0.0), 0.62, 0.82,
        lambda t, a: 0.26 - 0.10 * t,
        0, segments=18, rings=4, thickness=0.018,
    )
    body.add_box((0.045, 0.024, 0.045), (0.0, 0.165, 0.74), (0, math.pi / 4, 0), 2, bevel=0.004)
    body.add_cylinder(0.16, 0.165, 0.042, (0.0, 0.0, 0.54), (0, 0, 0), 4, segments=16)
    body.build_object((0.0, 0.0, 0.54), parent=root)

    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.01, 0.95), 1.02, 0, 5, 6, point_back=0.22, point_up=0.14, eye_scale=0.88)
    head.build_object((0.0, 0.0, 0.82), parent=root)

    # ArmL holding small glowing star-lantern outward!
    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.15, 0.0, 0.74), (-0.25, 0.08, 0.66), (-0.30, 0.20, 0.64)], [(0.056, 0.058), (0.048, 0.050), (0.052, 0.054)], 0, segments=12)
    arm_l.add_sphere(0.036, (-0.31, 0.225, 0.64), (0, 0, 0), 4, u_seg=10, v_seg=8)
    _add_lantern(arm_l, (-0.31, 0.24, 0.52), 3, 6, scale=0.92)
    arm_l.build_object((-0.15, 0.0, 0.74), parent=root)

    # ArmR with WeaponMount + short arcane sidearm tucked cleanly
    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.15, 0.0, 0.74), (0.22, 0.07, 0.62), (0.23, 0.18, 0.57)], [(0.056, 0.058), (0.048, 0.050), (0.052, 0.054)], 0, segments=12)
    arm_r.add_sphere(0.036, (0.235, 0.21, 0.57), (0, 0, 0), 4, u_seg=10, v_seg=8)
    # Compact arcane sidearm pointing forward
    arm_r.add_box((0.036, 0.22, 0.042), (0.235, 0.30, 0.59), (0, 0, 0), 2, bevel=0.005)
    arm_r.add_cylinder(0.015, 0.015, 0.03, (0.235, 0.42, 0.59), (math.pi / 2, 0, 0), 6, segments=10)
    arm_r_obj = arm_r.build_object((0.15, 0.0, 0.74), parent=root)
    make_empty("WeaponMount", (0.235, 0.25, 0.58), parent=arm_r_obj)

    leg_l = PartBuilder("LegL", mats)
    _add_boot_leg(leg_l, -1.0, 0.34, 1, 4, 2, width_scale=0.88)
    leg_l.build_object((-0.092, 0.0, 0.34), parent=root)

    leg_r = PartBuilder("LegR", mats)
    _add_boot_leg(leg_r, 1.0, 0.34, 1, 4, 2, width_scale=0.88)
    leg_r.build_object((0.092, 0.0, 0.34), parent=root)
    return root


# ---------------------------------------------------------------------------
# 2. SUBTERRANEAN MONSTERS & EL HOMBRE VACÍO (5 creatures)
# ---------------------------------------------------------------------------

def build_mob_acechador() -> bpy.types.Object:
    clear_scene()
    m_cloak = make_pbr_mat("M_AcechCloak", "tattered_cloth", "#393352", "#1c182c", rough_range=(0.72, 0.94), sheen=0.45, seed=201)
    m_wrap = make_pbr_mat("M_AcechWrap", "tattered_cloth", "#4e465c", "#262230", rough_range=(0.74, 0.94), seed=202)
    m_bone = _mat_bone()
    m_face = _mat_dark_shadow_face()
    m_eye = make_emissive_mat("M_AcechEye", "#ff4726", strength=6.2)
    mats = [m_cloak, m_wrap, m_bone, m_face, m_eye]

    root = make_empty("mob_acechador")

    # Hunched predatory body leaning sharply forward (+Y)
    body = PartBuilder("Body", mats)
    body.add_tube(
        [(0.0, -0.10, 0.38), (0.0, -0.02, 0.60), (0.0, 0.10, 0.78), (0.0, 0.17, 0.88)],
        [(0.16, 0.14), (0.20, 0.17), (0.22, 0.18), (0.14, 0.12)],
        0, segments=14,
    )
    # Jagged shredded shadow-cloak flaring off hunched spine
    body.add_tattered_shell(
        (0.0, -0.06), 0.18, 0.88,
        lambda t, a: (0.34 - 0.15 * t) * (1.12 if math.sin(a) < 0 else 0.78),
        0, segments=24, rings=7, thickness=0.022,
        tatter_fn=lambda a: 0.13 * max(0.0, math.sin(a * 6.0)) + 0.03,
        offset_fn=lambda t: (0.0, -0.08 * (1.0 - t) + 0.14 * t),
    )
    # Spine bone spikes poking through hunched back
    for sz, sy, ln in ((0.80, -0.08, 0.14), (0.68, -0.16, 0.12), (0.56, -0.20, 0.10)):
        body.add_crystal((0.0, sy, sz), (0.0, -0.82, 0.58), ln, 0.026, 2, sides=5)
    body.build_object((0.0, 0.0, 0.58), parent=root)

    # Low hunched pointed hood with piercing crimson-amber eyes
    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.22, 0.90), 1.00, 0, 3, 4, point_back=0.34, point_up=0.14, eye_slit=True, eye_spacing=0.046, eye_scale=1.18)
    head.build_object((0.0, 0.14, 0.86), parent=root)

    # Twin long wiry arms with curved ivory bone claws!
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.20, 0.10, 0.77)
        el = (side * 0.30, 0.14, 0.56)
        wr = (side * 0.26, 0.30, 0.42)
        arm.add_tube([sh, el, wr], [(0.056, 0.058), (0.044, 0.046), (0.038, 0.040)], 1, segments=10)
        # 3 long curved bone claws per hand
        for ci, off in enumerate((-0.032, 0.0, 0.032)):
            arm.add_tube(
                [
                    (wr[0] + off, wr[1], wr[2]),
                    (wr[0] + off * 1.25, wr[1] + 0.11, wr[2] - 0.05),
                    (wr[0] + off * 1.35, wr[1] + 0.19, wr[2] - 0.14),
                ],
                [0.015, 0.010, 0.002], 2, segments=6,
            )
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (wr[0], wr[1] + 0.08, wr[2] - 0.02), parent=obj)

    # Crouched bent legs touching Z=0
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_tube(
            [(side * 0.11, -0.06, 0.38), (side * 0.15, 0.10, 0.22), (side * 0.13, -0.02, 0.08), (side * 0.13, 0.05, 0.02)],
            [0.064, 0.048, 0.038, 0.040], 1, segments=10,
        )
        leg.add_box((0.095, 0.16, 0.042), (side * 0.13, 0.055, 0.021), (0, 0, 0), 1, bevel=0.010)
        leg.add_crystal((side * 0.10, 0.12, 0.024), (0, 1, -0.06), 0.065, 0.014, 2, sides=4)
        leg.add_crystal((side * 0.16, 0.12, 0.024), (0, 1, -0.06), 0.065, 0.014, 2, sides=4)
        leg.build_object((side * 0.11, -0.06, 0.38), parent=root)
    return root


def build_mob_escupidor() -> bpy.types.Object:
    clear_scene()
    m_basalt = make_pbr_mat("M_EscBasalt", "stone_moss", "#48424d", "#242029", rough_range=(0.68, 0.92), normal_strength=1.2, seed=211)
    m_crust = make_pbr_mat("M_EscCrust", "stone_moss", "#614b46", "#2f2422", rough_range=(0.64, 0.88), seed=212)
    m_crystal = make_emissive_mat("M_EscCrystal", "#ff4f14", strength=3.6, roughness=0.18)
    m_amber = make_emissive_mat("M_EscAmber", "#ffa828", strength=4.2, roughness=0.16)
    mats = [m_basalt, m_crust, m_crystal, m_amber]

    root = make_empty("mob_escupidor")

    # Hunched bulbous volcanic basalt shell torso
    body = PartBuilder("Body", mats)
    body.add_sphere((0.26, 0.25, 0.28), (0.0, -0.02, 0.56), (0.28, 0, 0), 0, u_seg=14, v_seg=10, smooth=False)
    # Layered jagged basalt carapace armor plates
    for pz, py, sx, sy in ((0.70, -0.12, 0.34, 0.18), (0.55, -0.18, 0.38, 0.16), (0.42, -0.15, 0.30, 0.14)):
        body.add_box((sx, sy, 0.14), (0.0, py, pz), (0.35, 0, 0), 1, bevel=0.018, smooth=False)
    # Erupting glowing volcanic ember crystals sprouting from back!
    crystals = [
        ((0.0, -0.18, 0.72), (0.0, -0.58, 0.82), 0.38, 0.068, 2),
        ((-0.11, -0.17, 0.68), (-0.42, -0.52, 0.74), 0.31, 0.056, 3),
        ((0.12, -0.16, 0.66), (0.45, -0.50, 0.74), 0.29, 0.054, 2),
        ((-0.18, -0.15, 0.55), (-0.64, -0.45, 0.62), 0.24, 0.048, 2),
        ((0.18, -0.15, 0.54), (0.64, -0.45, 0.62), 0.25, 0.048, 3),
        ((0.0, -0.22, 0.50), (0.0, -0.82, 0.56), 0.26, 0.052, 3),
    ]
    for base, d, ln, rad, mi in crystals:
        body.add_crystal(base, d, ln, rad, mi, sides=6)
    # Jagged volcanic chest fissure veins + basalt rib armor instead of round belly ball!
    body.add_box((0.042, 0.06, 0.22), (0.0, 0.20, 0.54), (0.14, 0, 0), 2, bevel=0.008)
    body.add_box((0.18, 0.05, 0.036), (0.0, 0.21, 0.56), (0.14, 0.35, 0), 3, bevel=0.006)
    body.add_box((0.15, 0.05, 0.034), (0.0, 0.21, 0.49), (0.14, -0.30, 0), 2, bevel=0.006)
    for rx in (-0.11, 0.11):
        body.add_box((0.08, 0.06, 0.18), (rx, 0.20, 0.54), (0.12, rx * 1.4, 0), 1, bevel=0.014, smooth=False)
    body.build_object((0.0, 0.0, 0.54), parent=root)

    # Heavy crystalline volcanic head with wide glowing molten jaw!
    head = PartBuilder("Head", mats)
    head.add_box((0.30, 0.28, 0.20), (0.0, 0.14, 0.80), (0.14, 0, 0), 0, bevel=0.025, smooth=False)
    # Glowing molten inner mouth cavern
    head.add_box((0.21, 0.14, 0.095), (0.0, 0.21, 0.705), (0.10, 0, 0), 3, bevel=0.010)
    # Underslung basalt jaw + crystal fangs
    head.add_box((0.26, 0.22, 0.085), (0.0, 0.20, 0.635), (0.28, 0, 0), 1, bevel=0.016, smooth=False)
    for fx in (-0.09, 0.0, 0.09):
        head.add_crystal((fx, 0.27, 0.66), (0, 0.3, 1.0), 0.08, 0.022, 2, sides=4)
    # Side jaw ember spikes
    head.add_crystal((-0.14, 0.16, 0.68), (-0.82, 0.32, 0.45), 0.18, 0.036, 2, sides=5)
    head.add_crystal((0.14, 0.16, 0.68), (0.82, 0.32, 0.45), 0.18, 0.036, 2, sides=5)
    # Fierce amber eyes tucked under basalt brow ridge
    for side in (-1.0, 1.0):
        head.add_box((0.056, 0.024, 0.024), (side * 0.085, 0.278, 0.825), (0, side * 0.28, 0), 3, bevel=0.003)
    head.add_crystal((0.0, 0.05, 0.89), (0, -0.32, 0.94), 0.16, 0.038, 2, sides=5)
    head.build_object((0.0, 0.08, 0.72), parent=root)

    # Splayed basalt arms with ember knuckle-spurs
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.25, 0.04, 0.62)
        arm.add_tube([sh, (side * 0.37, 0.11, 0.46), (side * 0.35, 0.24, 0.32)], [0.072, 0.062, 0.070], 0, segments=8, smooth=False)
        arm.add_box((0.12, 0.13, 0.11), (side * 0.35, 0.26, 0.28), (0, 0, 0), 1, bevel=0.015, smooth=False)
        arm.add_crystal((side * 0.38, 0.26, 0.32), (side * 0.7, 0.2, 0.6), 0.12, 0.028, 2, sides=5)
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (side * 0.35, 0.33, 0.29), parent=obj)

    # Stocky stone legs grounded at Z=0
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_tube([(side * 0.15, -0.02, 0.36), (side * 0.18, 0.04, 0.18), (side * 0.17, 0.01, 0.06)], [0.085, 0.068, 0.078], 0, segments=8, smooth=False)
        leg.add_box((0.145, 0.21, 0.075), (side * 0.17, 0.05, 0.0375), (0, 0, 0), 1, bevel=0.016, smooth=False)
        leg.build_object((side * 0.15, -0.02, 0.36), parent=root)
    return root


def build_mob_golem() -> bpy.types.Object:
    clear_scene()
    m_stone = make_pbr_mat("M_GolemStone", "stone_moss", "#3b4246", "#2a473a", rough_range=(0.68, 0.94), normal_strength=1.25, seed=221)
    m_dark_stone = make_pbr_mat("M_GolemDark", "stone_moss", "#282e33", "#1e332b", rough_range=(0.72, 0.96), normal_strength=1.1, seed=222)
    m_rune = make_emissive_mat("M_GolemRune", "#24e0c0", strength=3.4, roughness=0.2)
    mats = [m_stone, m_dark_stone, m_rune]

    root = make_empty("mob_golem")

    # Massive angular towering chest monolith (~1.95 m total!)
    body = PartBuilder("Body", mats)
    body.add_box((0.78, 0.48, 0.56), (0.0, 0.0, 1.24), (0.08, 0, 0), 0, bevel=0.045, smooth=False)
    body.add_box((0.52, 0.38, 0.34), (0.0, 0.0, 0.88), (0.04, 0, 0), 1, bevel=0.032, smooth=False)
    # Waist belt monolith + dangling carved moss-stone loincloth tabs
    body.add_box((0.60, 0.42, 0.14), (0.0, 0.0, 0.72), (0, 0, 0), 1, bevel=0.022, smooth=False)
    body.add_box((0.24, 0.08, 0.30), (0.0, 0.21, 0.55), (-0.08, 0, 0), 0, bevel=0.015, smooth=False)
    body.add_box((0.24, 0.08, 0.26), (0.0, -0.21, 0.57), (0.08, 0, 0), 0, bevel=0.015, smooth=False)
    # Huge beveled shoulder monoliths
    for side in (-1.0, 1.0):
        body.add_box((0.36, 0.48, 0.38), (side * 0.52, 0.0, 1.44), (0.0, side * 0.22, 0.0), 0, bevel=0.040, smooth=False)
        body.add_box((0.22, 0.28, 0.10), (side * 0.54, 0.0, 1.63), (0.0, side * 0.24, 0.0), 1, bevel=0.016, smooth=False)
        # Shoulder rune stripe
        body.add_box((0.045, 0.34, 0.045), (side * 0.55, 0.02, 1.56), (0, side * 0.22, 0), 2, bevel=0.005)
    # Glowing carved teal chest rune core + framing channels
    body.add_cylinder(0.115, 0.095, 0.055, (0.0, 0.245, 1.24), (math.pi / 2, 0, 0), 1, segments=6, smooth=False)
    body.add_cylinder(0.072, 0.072, 0.068, (0.0, 0.258, 1.24), (math.pi / 2, 0, 0), 2, segments=6, smooth=False)
    for rx, ang in ((-0.20, 0.42), (0.20, -0.42)):
        body.add_box((0.036, 0.035, 0.24), (rx, 0.248, 1.24), (0, ang, 0), 2, bevel=0.004)
    body.add_box((0.30, 0.035, 0.036), (0.0, 0.248, 1.07), (0, 0, 0), 2, bevel=0.004)
    # Back rune pillar core
    body.add_box((0.12, 0.08, 0.42), (0.0, -0.255, 1.26), (0, 0, 0), 2, bevel=0.012)
    body.build_object((0.0, 0.0, 1.06), parent=root)

    # Low brutal recessed stone head with teal brow rune (~top reaches 1.95 m via crown ridge!)
    head = PartBuilder("Head", mats)
    head.add_box((0.36, 0.36, 0.30), (0.0, 0.06, 1.66), (0.06, 0, 0), 0, bevel=0.035, smooth=False)
    head.add_box((0.40, 0.22, 0.12), (0.0, 0.11, 1.80), (0.14, 0, 0), 1, bevel=0.022, smooth=False)
    # Tall ancient keystone crest pushing total height to ~1.95 m
    head.add_box((0.16, 0.26, 0.16), (0.0, 0.0, 1.87), (0.0, 0, 0), 0, bevel=0.024, smooth=False)
    # Glowing carved brow eye-slit + rune line
    head.add_box((0.24, 0.04, 0.048), (0.0, 0.238, 1.65), (0, 0, 0), 2, bevel=0.005)
    head.add_box((0.042, 0.04, 0.12), (0.0, 0.238, 1.76), (0, 0, 0), 2, bevel=0.004)
    head.build_object((0.0, 0.02, 1.54), parent=root)

    # Colossal stone pillar forearms & massive knuckle-fists
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.56, 0.0, 1.32)
        arm.add_box((0.22, 0.24, 0.42), (side * 0.58, 0.02, 1.08), (0.08, side * -0.06, 0), 1, bevel=0.028, smooth=False)
        arm.add_box((0.30, 0.32, 0.46), (side * 0.62, 0.08, 0.68), (0.16, side * -0.04, 0), 0, bevel=0.036, smooth=False)
        # Glowing forearm rune bands
        arm.add_box((0.32, 0.045, 0.045), (side * 0.62, 0.23, 0.72), (0.16, side * -0.04, 0), 2, bevel=0.004)
        # Massive stone knuckle fist
        arm.add_box((0.32, 0.32, 0.24), (side * 0.63, 0.14, 0.39), (0.16, 0, 0), 1, bevel=0.034, smooth=False)
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (side * 0.63, 0.28, 0.40), parent=obj)

    # Heavy planted stone column legs grounded at Z=0
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_box((0.24, 0.26, 0.36), (side * 0.21, 0.0, 0.52), (0, 0, 0), 1, bevel=0.026, smooth=False)
        leg.add_box((0.29, 0.34, 0.34), (side * 0.22, 0.02, 0.19), (0, 0, 0), 0, bevel=0.032, smooth=False)
        leg.add_box((0.31, 0.38, 0.08), (side * 0.22, 0.05, 0.04), (0, 0, 0), 1, bevel=0.015, smooth=False)
        leg.build_object((side * 0.21, 0.0, 0.68), parent=root)
    return root


def build_mob_tejedor() -> bpy.types.Object:
    clear_scene()
    # Slightly taller tattered rim glow & deeper hood framing on El Tejedor
    m_robe = make_pbr_mat("M_TejRobe", "tattered_cloth", "#4a3566", "#221736", rough_range=(0.70, 0.94), sheen=0.58, seed=231)
    m_trim = make_pbr_mat("M_TejTrim", "cloth_weave", "#715196", "#35254d", rough_range=(0.66, 0.88), seed=232)
    m_iron = _mat_dark_iron()
    m_face = _mat_dark_shadow_face()
    m_flame = make_emissive_mat("M_TejFlame", "#56f0d4", strength=3.8)
    mats = [m_robe, m_trim, m_iron, m_face, m_flame]

    root = make_empty("mob_tejedor")

    # Floating tattered wraith robes (NO legs! Lowest ragged hem wispy tip hovers cleanly at Z=0.03!)
    body = PartBuilder("Body", mats)
    body.add_tattered_shell(
        (0.0, 0.0), 0.20, 1.08,
        lambda t, a: (0.42 * (1.0 - t) ** 0.72 + 0.16) * (1.08 + 0.12 * math.sin(a * 5.0 + t * 2.5)),
        0, segments=26, rings=9, thickness=0.022,
        tatter_fn=lambda a: 0.16 * (0.5 + 0.5 * math.sin(a * 7.0)),
        offset_fn=lambda t: (0.0, -0.10 * (1.0 - t)),
    )
    # Floating violet inner mantle scarf
    body.add_tattered_shell(
        (0.0, 0.02), 0.72, 1.10,
        lambda t, a: 0.30 - 0.11 * t,
        1, segments=20, rings=5, thickness=0.018,
        tatter_fn=lambda a: 0.09 * (0.5 + 0.5 * math.cos(a * 6.0)),
    )
    # Small faint trailing spectral wisps reaching near floor (Z ~ 0.03)
    for k in range(5):
        a = -math.pi * 0.85 + k * 0.38
        bx, by = math.cos(a) * 0.34, math.sin(a) * 0.30 - 0.06
        body.add_tube([(bx, by, 0.30), (bx * 1.12, by - 0.08, 0.16), (bx * 1.18, by - 0.14, 0.04)], [0.042, 0.024, 0.008], 0, segments=6)
    body.build_object((0.0, 0.0, 0.68), parent=root)

    # Tall draped hooded cowl with eerie crown-pins & trio of glowing pale-teal rune eyes!
    head = PartBuilder("Head", mats)
    _add_hood(head, (0.0, 0.02, 1.24), 1.14, 0, 3, 4, point_back=0.34, point_up=0.22, eye_spacing=0.048, eye_scale=0.88)
    # Extra central third mystic forehead eye
    head.add_sphere((0.014, 0.010, 0.022), (0.0, 0.155, 1.32), (0, 0, 0), 4, u_seg=8, v_seg=6)
    # Crooked wrought-iron halo pins rising behind hood
    for ang, ln in ((-0.55, 0.24), (0.0, 0.30), (0.55, 0.24)):
        head.add_tube(
            [(math.sin(ang) * 0.14, -0.06, 1.34), (math.sin(ang) * 0.21, -0.10, 1.34 + ln)],
            [0.015, 0.004], 2, segments=6,
        )
    head.build_object((0.0, 0.0, 1.08), parent=root)

    # Draped skeletal ArmL
    arm_l = PartBuilder("ArmL", mats)
    arm_l.add_tube([(-0.18, 0.0, 1.00), (-0.30, 0.08, 0.80), (-0.28, 0.19, 0.72)], [(0.085, 0.088), (0.105, 0.095), (0.065, 0.068)], 0, segments=10)
    arm_l.add_tube([(-0.28, 0.19, 0.72), (-0.28, 0.26, 0.69)], [0.026, 0.016], 3, segments=6)
    arm_l.build_object((-0.18, 0.0, 1.00), parent=root)

    # ArmR gripping a tall crooked wrought-iron lantern staff with ghostly pale-teal flame!
    arm_r = PartBuilder("ArmR", mats)
    arm_r.add_tube([(0.18, 0.0, 1.00), (0.31, 0.08, 0.84), (0.33, 0.20, 0.78)], [(0.085, 0.088), (0.105, 0.095), (0.065, 0.068)], 0, segments=10)
    arm_r.add_tube([(0.33, 0.20, 0.78), (0.34, 0.26, 0.77)], [0.026, 0.018], 3, segments=6)
    # Crooked staff angled outward cleanly from Z=0.14 up to arching hook at Z=1.56!
    arm_r.add_tube(
        [(0.34, 0.22, 0.14), (0.38, 0.24, 0.56), (0.41, 0.26, 0.98), (0.46, 0.30, 1.34), (0.54, 0.36, 1.54), (0.62, 0.42, 1.48)],
        [0.020, 0.022, 0.024, 0.020, 0.018, 0.014], 2, segments=8,
    )
    _add_lantern(arm_r, (0.62, 0.42, 1.31), 2, 4, scale=1.26)
    arm_r_obj = arm_r.build_object((0.18, 0.0, 1.00), parent=root)
    make_empty("WeaponMount", (0.34, 0.26, 0.78), parent=arm_r_obj)

    # Empty LegL / LegR nodes (wraith has NO legs visually, keeps Godot rig contract clean!)
    make_empty("LegL", (-0.14, 0.0, 0.28), parent=root)
    make_empty("LegR", (0.14, 0.0, 0.28), parent=root)
    return root


def build_boss_hombre_vacio() -> bpy.types.Object:
    """EL HOMBRE VACÍO (~3.35 m tall) — gaunt, haunting faceless void-entity.

    REAL geometric hollow cavity straight through its torso containing a floating
    pulsing pale-white/violet void core + orbital rings. ZERO sweater, ZERO chair!
    """
    clear_scene()
    # --- EL HOMBRE VACÍO: Organic Gaunt Void-Monarch Silhouette (ZERO boxy frame, ZERO breadsticks!) ---
    m_obsidian = make_pbr_mat("M_VacioCoat", "void_obsidian", "#2d2642", "#161124", rough_range=(0.34, 0.64), sheen=0.50, normal_strength=1.15, seed=301)
    m_lining = make_pbr_mat("M_VacioLining", "tattered_cloth", "#463468", "#1f1633", rough_range=(0.64, 0.90), seed=302)
    m_porcelain = make_pbr_mat("M_VacioHead", "void_obsidian", "#342d4a", "#171324", rough_range=(0.16, 0.36), coat=0.78, seed=303)
    m_bone_metal = make_pbr_mat("M_VacioRibs", "hammered_metal", "#6a6282", "#2b2638", metallic=0.90, rough_range=(0.22, 0.44), seed=304)
    m_core = make_emissive_mat("M_VacioCore", "#d9b8ff", strength=3.0, roughness=0.10)
    m_violet = make_emissive_mat("M_VacioViolet", "#8a42ff", strength=2.6, roughness=0.14)
    m_eyes = make_emissive_mat("M_VacioEyes", "#f2e8ff", strength=4.6, roughness=0.10)
    mats = [m_obsidian, m_lining, m_porcelain, m_bone_metal, m_core, m_violet, m_eyes]

    root = make_empty("boss_hombre_vacio")

    body = PartBuilder("Body", mats)
    # --- SWEEPING RIBBON-LIKE TATTERED OBSIDIAN COAT-TAILS (flat sharp cloak shards, Z=0.02..1.62) ---
    tail_specs = [
        (-2.65, 0.08, 0.44, 0.16), (-2.18, 0.02, 0.60, 0.21), (-1.57, 0.03, 0.72, 0.24),
        (-0.96, 0.02, 0.60, 0.21), (-0.48, 0.08, 0.44, 0.16),
    ]
    for ang, z_end, flare, w_base in tail_specs:
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca  # tangent for flat cloak ribbon width!
        pts_m = [
            (ca * 0.22, sa * 0.14, 1.56),
            (ca * (0.28 + flare * 0.28), sa * (0.18 + flare * 0.30) - 0.06, 1.06),
            (ca * (0.36 + flare * 0.58), sa * (0.24 + flare * 0.62) - 0.18, 0.50),
            (ca * (0.42 + flare * 0.76), sa * (0.28 + flare * 0.80) - 0.32, z_end),
        ]
        rings = []
        for idx, (px, py, pz) in enumerate(pts_m):
            f = idx / 3.0
            hw = w_base * (1.0 - f * 0.82) + (0.04 if idx == 1 else 0.0)
            ht = 0.030 * (1.0 - f * 0.65)
            # Diamond-flattened cloak ribbon ring
            rings.append([
                Vector((px - tx * hw, py - ty * hw, pz)),
                Vector((px + ca * ht, py + sa * ht, pz)),
                Vector((px + tx * hw, py + ty * hw, pz)),
                Vector((px - ca * ht, py - sa * ht, pz)),
            ])
        body.add_loft(rings, 0, cap_start=True, cap_end=True, smooth=True)
    # Flowing side coat lapels framing the legs from waist downward
    for side in (-1.0, 1.0):
        body.add_tube(
            [(side * 0.20, 0.08, 1.62), (side * 0.28, 0.05, 1.10), (side * 0.35, -0.02, 0.54), (side * 0.39, -0.14, 0.06)],
            [(0.11, 0.032), (0.12, 0.026), (0.085, 0.020), (0.018, 0.008)], 1, segments=8,
        )

    # --- GAUNT HOURGLASS WAIST & SCULPTED PELVIS (Z=1.42 .. 1.68) ---
    body.add_sphere((0.23, 0.13, 0.13), (0.0, 0.0, 1.54), (0, 0, 0), 0, u_seg=16, v_seg=10)
    body.add_torus(0.21, 0.022, (0.0, 0.0, 1.60), (0, 0, 0), 3, major_seg=22, minor_seg=8)

    # --- ORGANIC TEARDROP HOLLOW VOID TORSO CAVITY (NOT a boxy rectangle!) ---
    for side in (-1.0, 1.0):
        # Sweeping concave-inner / convex-outer sculpted obsidian coat torso-pillars
        body.add_tube(
            [
                (side * 0.16, 0.0, 1.58),
                (side * 0.33, -0.01, 1.88),
                (side * 0.42, -0.02, 2.22),
                (side * 0.35, -0.01, 2.48),
                (side * 0.14, 0.0, 2.58),
            ],
            [(0.075, 0.095), (0.095, 0.115), (0.135, 0.145), (0.155, 0.155), (0.095, 0.110)],
            0, segments=12,
        )
        # Curved blackened-silver rib-spurs clutching around the teardrop void opening
        for rz, rw, curve_y in ((1.78, 0.25, 0.09), (2.02, 0.34, 0.11), (2.28, 0.33, 0.11)):
            body.add_tube(
                [(side * rw, curve_y, rz), (side * (rw - 0.10), curve_y + 0.03, rz + 0.04), (side * (rw - 0.14), curve_y + 0.01, rz + 0.09)],
                [0.024, 0.014, 0.004], 3, segments=6,
            )
            body.add_tube(
                [(side * rw, -curve_y, rz), (side * (rw - 0.10), -curve_y - 0.03, rz + 0.04)],
                [0.022, 0.006], 3, segments=6,
            )
        # Sweeping regal gothic shoulder blade / mantle horns
        body.add_tube(
            [(side * 0.26, -0.02, 2.52), (side * 0.50, -0.05, 2.66), (side * 0.72, -0.10, 2.86)],
            [(0.125, 0.11), (0.095, 0.07), (0.014, 0.022)], 0, segments=8,
        )
    # High dramatic split gothic storm-collar fanning upward behind neck
    for k in range(-3, 4):
        frac = k / 3.0
        ang = frac * 1.15
        bx = math.sin(ang) * 0.24
        by = -math.cos(ang) * 0.16 - 0.04
        body.add_tube(
            [(bx, by, 2.48), (bx * 1.38, by - 0.09, 2.75), (bx * 1.68, by - 0.17, 2.96 - abs(frac) * 0.14)],
            [(0.072, 0.024), (0.076, 0.020), (0.016, 0.008)], 1, segments=8,
        )

    # --- FLOATING FACETED VOID-HEART OCTAHEDRON & THIN ORBITAL HALOS ---
    body.add_crystal((0.0, 0.0, 2.07), (0, 0, 1), 0.165, 0.070, 4, sides=4)
    body.add_crystal((0.0, 0.0, 2.07), (0, 0, -1), 0.165, 0.070, 4, sides=4)
    body.add_torus(0.20, 0.010, (0.0, 0.0, 2.07), (0.62, 0.38, 0.22), 5, major_seg=28, minor_seg=6)
    body.add_torus(0.145, 0.008, (0.0, 0.0, 2.07), (-0.76, 0.45, -0.35), 3, major_seg=24, minor_seg=6)
    # Elongated glowing void-rim tracing the hollow torso contour
    body.add_torus(0.265, 0.009, (0.0, 0.0, 2.09), (math.pi / 2, 0, 0), 5, major_seg=28, minor_seg=6)
    body.build_object((0.0, 0.0, 1.90), parent=root)

    # --- FACELESS VOID HEAD & THICKER REGAL ANTLER-WISP CROWN (Z=2.55 .. 3.45 m!) ---
    head = PartBuilder("Head", mats)
    head.add_tube([(0.0, 0.0, 2.52), (0.0, 0.02, 2.70)], [0.068, 0.056], 2, segments=12)
    head.add_sphere((0.145, 0.165, 0.238), (0.0, 0.03, 2.86), (-0.06, 0, 0), 2, u_seg=18, v_seg=14)
    for side in (-1.0, 1.0):
        head.add_box(
            (0.062, 0.022, 0.017),
            (side * 0.056, 0.186, 2.885),
            (0, side * 0.26, -side * 0.18),
            6, bevel=0.003, smooth=True,
        )
    crown_specs = [
        (0.0, 0.02, -0.06, 0.50, 0.044),
        (-0.38, 0.16, -0.08, 0.46, 0.040),
        (0.38, 0.16, -0.08, 0.46, 0.040),
        (-0.82, 0.30, -0.14, 0.40, 0.036),
        (0.82, 0.30, -0.14, 0.40, 0.036),
        (-1.25, 0.38, -0.18, 0.32, 0.030),
        (1.25, 0.38, -0.18, 0.32, 0.030),
    ]
    for ang, flare_x, back_y, h, r0 in crown_specs:
        sx = math.sin(ang) * 0.115
        sy = -0.02 + math.cos(ang) * -0.04
        sz = 2.98
        head.add_tube(
            [
                (sx, sy, sz),
                (sx + math.sin(ang) * flare_x * 0.65, sy + back_y * 0.5, sz + h * 0.52),
                (sx + math.sin(ang) * flare_x * 0.42, sy + back_y, sz + h),
            ],
            [r0, r0 * 0.62, 0.006], 0, segments=7,
        )
    head.add_torus(0.29, 0.011, (0.0, -0.07, 2.94), (math.pi / 2 + 0.14, 0, 0), 5, major_seg=28, minor_seg=6, arc=math.pi * 1.45)
    head.build_object((0.0, 0.0, 2.58), parent=root)

    # --- ELONGATED GRACEFUL SHADOW-CLAWED ARMS (curved predatory poise, flowing tatters!) ---
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        arm = PartBuilder("ArmR" if is_right else "ArmL", mats)
        sh = (side * 0.44, 0.0, 2.46)
        el = (side * 0.66, -0.04, 1.82)
        wr = (side * 0.56, 0.22, 1.24)
        arm.add_tube([sh, el, wr], [(0.115, 0.110), (0.068, 0.074), (0.048, 0.056)], 0, segments=10)
        # Dramatic trailing tattered sleeve ribbons from shoulder/elbow
        arm.add_tube([el, (side * 0.72, -0.14, 1.40), (side * 0.78, -0.24, 0.96)], [(0.10, 0.022), (0.07, 0.016), (0.014, 0.008)], 1, segments=6)
        arm.add_tube([el, (side * 0.60, -0.18, 1.46), (side * 0.62, -0.28, 1.12)], [(0.075, 0.018), (0.05, 0.014), (0.012, 0.006)], 0, segments=6)
        arm.add_box((0.068, 0.115, 0.17), (wr[0], wr[1] + 0.03, wr[2] - 0.06), (-0.34, 0, 0), 2, bevel=0.014, smooth=True)
        for fi, (fy, fx_off, ln) in enumerate(((-0.048, 0.0, 0.26), (-0.018, 0.012, 0.33), (0.012, 0.018, 0.36), (0.042, 0.012, 0.31), (0.068, -0.02, 0.24))):
            p0 = (wr[0] + side * fx_off, wr[1] + fy + 0.04, wr[2] - 0.14)
            p1 = (p0[0] + side * -0.04, p0[1] + 0.06, p0[2] - ln * 0.56)
            p2 = (p1[0] + side * -0.08, p1[1] + 0.05, p1[2] - ln * 0.44)
            arm.add_tube([p0, p1, p2], [0.016, 0.010, 0.002], 2 if fi != 2 else 5, segments=6)
        obj = arm.build_object(sh, parent=root)
        if is_right:
            make_empty("WeaponMount", (wr[0], wr[1] + 0.10, wr[2] - 0.08), parent=obj)

    # --- TOWERING GAUNT LEGS ENDING IN TAPERED OBSIDIAN BOOTS (Z=0.0 .. 1.50) ---
    for is_right in (False, True):
        side = 1.0 if is_right else -1.0
        leg = PartBuilder("LegR" if is_right else "LegL", mats)
        leg.add_tube(
            [(side * 0.15, 0.0, 1.52), (side * 0.17, 0.04, 0.84), (side * 0.15, -0.02, 0.24), (side * 0.15, 0.04, 0.04)],
            [0.095, 0.068, 0.052, 0.056], 0, segments=10,
        )
        leg.add_box((0.115, 0.24, 0.068), (side * 0.15, 0.075, 0.034), (0, 0, 0), 2, bevel=0.016, smooth=True)
        leg.build_object((side * 0.15, 0.0, 1.50), parent=root)
    return root


# ---------------------------------------------------------------------------
# 3. 7 DISTINCT 3D WEAPONS (grip at (0,0,0), barrel pointing +Y Blender / -Z Godot)
# ---------------------------------------------------------------------------

def build_wpn_pistola_chispa() -> bpy.types.Object:
    clear_scene()
    m_brass = _mat_brass()
    m_walnut = _mat_walnut()
    m_iron = _mat_dark_iron()
    m_ember = make_emissive_mat("M_SparkEmber", "#ffb23b", strength=5.0)
    mats = [m_brass, m_walnut, m_iron, m_ember]
    root = make_empty("wpn_pistola_chispa")
    pb = PartBuilder("Mesh", mats)
    # Ergonomic curved walnut flintlock grip centered around (0,0,0)
    pb.add_tube([(0.0, -0.02, 0.02), (0.0, -0.07, -0.08), (0.0, -0.14, -0.15)], [(0.026, 0.036), (0.024, 0.034), (0.030, 0.038)], 1, segments=10)
    pb.add_sphere((0.034, 0.040, 0.030), (0.0, -0.145, -0.155), (0.5, 0, 0), 0, u_seg=10, v_seg=8)
    # Brass frame & trigger guard
    pb.add_box((0.056, 0.155, 0.078), (0.0, 0.045, 0.055), (0, 0, 0), 0, bevel=0.008, smooth=False)
    pb.add_torus(0.038, 0.008, (0.0, 0.015, -0.01), (0, math.pi / 2, 0), 0, major_seg=14, minor_seg=6, arc=math.pi)
    # 6-chamber iron revolver cylinder
    pb.add_cylinder(0.044, 0.044, 0.088, (0.0, 0.075, 0.072), (math.pi / 2, 0, 0), 2, segments=12, bevel=0.004)
    # Heavy octagonal iron barrel + brass band + front bead sight
    pb.add_cylinder(0.026, 0.022, 0.28, (0.0, 0.255, 0.088), (math.pi / 2, 0, 0), 2, segments=8, bevel=0.004, smooth=False)
    pb.add_cylinder(0.030, 0.030, 0.032, (0.0, 0.34, 0.088), (math.pi / 2, 0, 0), 0, segments=8, smooth=False)
    pb.add_box((0.012, 0.018, 0.026), (0.0, 0.37, 0.118), (0, 0, 0), 0, bevel=0.002)
    # Under-barrel walnut ramrod shroud + brass cap
    pb.add_box((0.034, 0.16, 0.030), (0.0, 0.19, 0.052), (0, 0, 0), 1, bevel=0.005)
    # Cocked flintlock hammer + glowing spark pan
    pb.add_box((0.016, 0.052, 0.058), (0.0, 0.00, 0.125), (-0.48, 0, 0), 2, bevel=0.003)
    pb.add_sphere(0.018, (0.034, 0.042, 0.092), (0, 0, 0), 3, u_seg=8, v_seg=6)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_escopeta_cobre() -> bpy.types.Object:
    clear_scene()
    m_copper = _mat_copper()
    m_walnut = _mat_walnut()
    m_iron = _mat_dark_iron()
    m_brass = _mat_brass()
    m_ember = make_emissive_mat("M_EscopEmber", "#ff7726", strength=4.2)
    mats = [m_copper, m_walnut, m_iron, m_brass, m_ember]
    root = make_empty("wpn_escopeta_cobre")
    pb = PartBuilder("Mesh", mats)
    # Sawed-off heavy walnut stock/grip
    pb.add_tube([(0.0, 0.02, 0.02), (0.0, -0.09, -0.07), (0.0, -0.19, -0.13)], [(0.032, 0.042), (0.030, 0.040), (0.034, 0.050)], 1, segments=10)
    # Heavy blackened iron breech receiver + double hammers
    pb.add_box((0.118, 0.14, 0.095), (0.0, 0.07, 0.065), (0, 0, 0), 2, bevel=0.010, smooth=False)
    for side in (-1.0, 1.0):
        pb.add_box((0.020, 0.042, 0.055), (side * 0.032, 0.015, 0.135), (-0.42, 0, 0), 2, bevel=0.004)
    pb.add_torus(0.040, 0.009, (0.0, 0.02, -0.01), (0, math.pi / 2, 0), 3, major_seg=14, minor_seg=6, arc=math.pi)
    # Ribbed walnut fore-end
    pb.add_box((0.110, 0.22, 0.052), (0.0, 0.25, 0.032), (0, 0, 0), 1, bevel=0.010)
    # WIDE DOUBLE-BARREL FLARED HAMMERED COPPER BLUNDERBUSS!
    for side in (-1.0, 1.0):
        pb.add_cylinder(0.038, 0.044, 0.34, (side * 0.039, 0.30, 0.082), (math.pi / 2, 0, 0), 0, segments=16, bevel=0.005)
        pb.add_cylinder(0.044, 0.062, 0.09, (side * 0.039, 0.505, 0.082), (math.pi / 2, 0, 0), 0, segments=16, bevel=0.005)
        # Dark recessed inner barrel bore + deep subtle ember priming glow
        pb.add_cylinder(0.046, 0.046, 0.016, (side * 0.039, 0.542, 0.082), (math.pi / 2, 0, 0), 2, segments=14)
        pb.add_cylinder(0.034, 0.034, 0.014, (side * 0.039, 0.525, 0.082), (math.pi / 2, 0, 0), 4, segments=14)
    # Heavy brass muzzle collar binding both barrels
    pb.add_box((0.175, 0.048, 0.098), (0.0, 0.43, 0.082), (0, 0, 0), 3, bevel=0.008, smooth=False)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_rifle_runico() -> bpy.types.Object:
    clear_scene()
    m_iron = _mat_dark_iron()
    m_stock = make_pbr_mat("M_RifleWood", "wood_grain", "#2d333c", "#181c22", rough_range=(0.48, 0.74), seed=411)
    m_brass = _mat_brass()
    m_rune = make_emissive_mat("M_RifleRune", "#1ad8f5", strength=3.4)
    mats = [m_iron, m_stock, m_brass, m_rune]
    root = make_empty("wpn_rifle_runico")
    pb = PartBuilder("Mesh", mats)
    # Seamless sculpted dark-iron/slate-wood stock, comb bridge & grip
    pb.add_box((0.044, 0.064, 0.145), (0.0, -0.01, -0.05), (0.28, 0, 0), 1, bevel=0.008)
    pb.add_box((0.046, 0.30, 0.066), (0.0, -0.11, 0.055), (0, 0, 0), 1, bevel=0.009)
    pb.add_box((0.050, 0.042, 0.125), (0.0, -0.26, 0.030), (0, 0, 0), 2, bevel=0.006)
    # Main dark-iron receiver + ventilated long barrel shroud
    pb.add_box((0.060, 0.28, 0.086), (0.0, 0.12, 0.068), (0, 0, 0), 0, bevel=0.008, smooth=False)
    pb.add_cylinder(0.022, 0.018, 0.56, (0.0, 0.36, 0.082), (math.pi / 2, 0, 0), 0, segments=12)
    # Barrel jacket with glowing cyan rune inlays along BOTH sides!
    pb.add_box((0.052, 0.32, 0.056), (0.0, 0.39, 0.078), (0, 0, 0), 0, bevel=0.008, smooth=False)
    for side in (-1.0, 1.0):
        pb.add_box((0.010, 0.26, 0.018), (side * 0.028, 0.38, 0.082), (0, 0, 0), 3, bevel=0.002)
        pb.add_box((0.010, 0.16, 0.016), (side * 0.032, 0.13, 0.070), (0, 0, 0), 3, bevel=0.002)
    # Brass optical scope with glowing cyan front lens
    for oy in (0.08, 0.20):
        pb.add_box((0.024, 0.024, 0.045), (0.0, oy, 0.125), (0, 0, 0), 2, bevel=0.003)
    pb.add_cylinder(0.028, 0.024, 0.22, (0.0, 0.15, 0.152), (math.pi / 2, 0, 0), 0, segments=14, bevel=0.004)
    pb.add_cylinder(0.022, 0.022, 0.016, (0.0, 0.262, 0.152), (math.pi / 2, 0, 0), 3, segments=12)
    # Twin split muzzle prongs + tiny floating cyan crystal core
    for sx in (-0.024, 0.024):
        pb.add_box((0.014, 0.12, 0.024), (sx, 0.62, 0.082), (0, 0, 0), 0, bevel=0.003)
    pb.add_crystal((0.0, 0.60, 0.082), (0, 1, 0), 0.09, 0.018, 3, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_baculo_brasas() -> bpy.types.Object:
    clear_scene()
    m_obsidian = make_pbr_mat("M_StaffObs", "void_obsidian", "#28222e", "#141019", rough_range=(0.30, 0.62), seed=421)
    m_bronze = _mat_copper()
    m_orb = make_emissive_mat("M_StaffOrb", "#ff4f12", strength=3.6, roughness=0.14)
    m_core = make_emissive_mat("M_StaffCore", "#ffbd33", strength=4.2, roughness=0.10)
    mats = [m_obsidian, m_bronze, m_orb, m_core]
    root = make_empty("wpn_baculo_brasas")
    pb = PartBuilder("Mesh", mats)
    # Sleek obsidian shaft extending forward along +Y (total ~0.88m, grip at 0,0,0)
    pb.add_tube(
        [(0.0, -0.20, 0.0), (0.008, -0.04, 0.006), (0.0, 0.14, 0.002), (-0.008, 0.30, 0.010), (0.0, 0.42, 0.016)],
        [0.026, 0.028, 0.026, 0.030, 0.036], 0, segments=8, twist=1.1, smooth=False,
    )
    # Hammered bronze grip wraps & neck collars
    for y in (-0.06, 0.06, 0.37):
        pb.add_torus(0.034, 0.010, (0.0, y, 0.008), (math.pi / 2, 0, 0), 1, major_seg=14, minor_seg=6)
    # Pommel crystal ember tip
    pb.add_crystal((0.0, -0.19, 0.0), (0, -1, 0), 0.08, 0.024, 2, sides=5)
    # 3 curved gnarled obsidian talons cradling the blazing ember orb!
    orb_c = Vector((0.0, 0.50, 0.016))
    for k in range(3):
        ang = math.pi / 2 + k * 2.0 * math.pi / 3.0
        ca, sa = math.cos(ang), math.sin(ang)
        pb.add_tube(
            [
                (ca * 0.042, 0.39, 0.016 + sa * 0.042),
                (ca * 0.110, 0.48, 0.016 + sa * 0.110),
                (ca * 0.068, 0.59, 0.016 + sa * 0.068),
            ],
            [0.024, 0.018, 0.008], 0, segments=6, smooth=False,
        )
    # Multi-layered volcanic ember orb + floating sparks
    pb.add_sphere(0.068, orb_c, (0, 0, 0), 2, u_seg=14, v_seg=10)
    pb.add_sphere(0.036, orb_c, (0, 0, 0), 3, u_seg=10, v_seg=8)
    for k in range(3):
        a = k * 2.1
        pb.add_crystal((math.cos(a) * 0.105, 0.54 + (k % 2) * 0.03, 0.016 + math.sin(a) * 0.105), (0, 1, 0), 0.045, 0.013, 3, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_ballesta_doble() -> bpy.types.Object:
    clear_scene()
    m_mahog = _mat_mahogany()
    m_silver = _mat_silver()
    m_brass = _mat_brass()
    m_string = make_emissive_mat("M_BoltGlow", "#9ceeff", strength=4.8)
    mats = [m_mahog, m_silver, m_brass, m_string]
    root = make_empty("wpn_ballesta_doble")
    pb = PartBuilder("Mesh", mats)
    # Carved mahogany grip + crossbow rail chassis
    pb.add_box((0.044, 0.058, 0.135), (0.0, -0.015, -0.05), (0.28, 0, 0), 0, bevel=0.008)
    pb.add_box((0.056, 0.48, 0.052), (0.0, 0.16, 0.048), (0, 0, 0), 0, bevel=0.009)
    pb.add_box((0.048, 0.42, 0.018), (0.0, 0.21, 0.078), (0, 0, 0), 1, bevel=0.003)
    pb.add_torus(0.036, 0.008, (0.0, 0.02, -0.01), (0, math.pi / 2, 0), 1, major_seg=14, minor_seg=6, arc=math.pi)
    # TWIN STACKED SILVER TORSION BOW LIMBS (signature silhouette!)
    for z_off, span in ((0.095, 0.26), (0.035, 0.22)):
        for side in (-1.0, 1.0):
            pb.add_tube(
                [(side * 0.03, 0.38, z_off), (side * span * 0.56, 0.34, z_off), (side * span, 0.25, z_off)],
                [(0.018, 0.014), (0.016, 0.012), (0.012, 0.010)], 1, segments=8,
            )
            # Brass tip pulleys
            pb.add_cylinder(0.020, 0.020, 0.022, (side * span, 0.25, z_off), (0, 0, 0), 2, segments=10)
        # Taut silver bowstring converging to center trigger catch
        pb.add_tube([(-span, 0.25, z_off), (0.0, 0.10, z_off + 0.004), (span, 0.25, z_off)], [0.004, 0.004, 0.004], 1, segments=5)
    # Loaded silver crossbow bolt with glowing cyan broadhead!
    pb.add_cylinder(0.009, 0.009, 0.36, (0.0, 0.29, 0.092), (math.pi / 2, 0, 0), 1, segments=8)
    pb.add_crystal((0.0, 0.46, 0.092), (0, 1, 0), 0.095, 0.022, 3, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_canon_eco() -> bpy.types.Object:
    clear_scene()
    m_brass = _mat_brass()
    m_iron = _mat_dark_iron()
    m_copper = _mat_copper()
    m_echo = make_emissive_mat("M_EchoRing", "#57f2d6", strength=6.2)
    mats = [m_brass, m_iron, m_copper, m_echo]
    root = make_empty("wpn_canon_eco")
    pb = PartBuilder("Mesh", mats)
    # Heavy industrial grip + cradle
    pb.add_box((0.052, 0.068, 0.145), (0.0, -0.01, -0.055), (0.20, 0, 0), 1, bevel=0.010)
    pb.add_box((0.15, 0.24, 0.12), (0.0, 0.08, 0.065), (0, 0, 0), 1, bevel=0.016, smooth=False)
    # Bulky tiered brass resonant cannon drum & bell mouth!
    pb.add_cylinder(0.086, 0.096, 0.24, (0.0, 0.21, 0.082), (math.pi / 2, 0, 0), 0, segments=18, bevel=0.008)
    pb.add_cylinder(0.096, 0.142, 0.16, (0.0, 0.39, 0.082), (math.pi / 2, 0, 0), 0, segments=20, bevel=0.010)
    # Inner glowing resonant cavity
    pb.add_cylinder(0.11, 0.11, 0.025, (0.0, 0.46, 0.082), (math.pi / 2, 0, 0), 3, segments=18)
    # Copper side pressure coils
    for side in (-1.0, 1.0):
        pb.add_cylinder(0.032, 0.032, 0.20, (side * 0.105, 0.19, 0.082), (math.pi / 2, 0, 0), 2, segments=12, bevel=0.004)
    # 3 concentric FLOATING glowing harmonic sound-rings around & ahead of muzzle!
    for y, r, thick in ((0.35, 0.148, 0.012), (0.50, 0.162, 0.011), (0.60, 0.122, 0.009)):
        pb.add_torus(r, thick, (0.0, y, 0.082), (math.pi / 2, 0, 0), 3, major_seg=24, minor_seg=6)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_wpn_revolver_vacio() -> bpy.types.Object:
    clear_scene()
    m_bsilver = _mat_black_silver()
    m_obsidian = make_pbr_mat("M_VoidRevObs", "void_obsidian", "#231d32", "#100c1b", rough_range=(0.24, 0.50), seed=451)
    m_violet = make_emissive_mat("M_VoidRevGlow", "#c48aff", strength=7.2, roughness=0.10)
    m_white = make_emissive_mat("M_VoidRevCore", "#f8f0ff", strength=8.0, roughness=0.06)
    mats = [m_bsilver, m_obsidian, m_violet, m_white]
    root = make_empty("wpn_revolver_vacio")
    pb = PartBuilder("Mesh", mats)
    # Swept angular blackened-silver & obsidian grip
    pb.add_tube([(0.0, -0.01, 0.02), (0.0, -0.075, -0.07), (0.0, -0.14, -0.16)], [(0.026, 0.036), (0.024, 0.034), (0.018, 0.028)], 1, segments=8, smooth=False)
    # Gothic open cutaway top/bottom frame surrounding EMPTY floating cylinder slot!
    pb.add_box((0.048, 0.22, 0.030), (0.0, 0.11, 0.135), (0, 0, 0), 0, bevel=0.005, smooth=False)
    pb.add_box((0.048, 0.22, 0.030), (0.0, 0.11, 0.018), (0, 0, 0), 0, bevel=0.005, smooth=False)
    pb.add_box((0.052, 0.06, 0.13), (0.0, 0.00, 0.076), (0, 0, 0), 0, bevel=0.006, smooth=False)
    pb.add_box((0.052, 0.05, 0.13), (0.0, 0.21, 0.076), (0, 0, 0), 0, bevel=0.006, smooth=False)
    # FLOATING glowing pale-violet void cylinder + orbital arc inside cutaway!
    pb.add_cylinder(0.042, 0.042, 0.095, (0.0, 0.105, 0.076), (math.pi / 2, 0, 0), 2, segments=6, smooth=False)
    pb.add_crystal((0.0, 0.055, 0.076), (0, 1, 0), 0.10, 0.028, 3, sides=6)
    pb.add_torus(0.062, 0.006, (0.0, 0.105, 0.076), (0.45, math.pi / 2, 0.35), 2, major_seg=20, minor_seg=5)
    # Split void muzzle rails with pulsing pale-violet inner core channel
    for sz in (0.112, 0.048):
        pb.add_box((0.036, 0.28, 0.026), (0.0, 0.36, sz), (0, 0, 0), 0, bevel=0.004, smooth=False)
    pb.add_box((0.018, 0.26, 0.024), (0.0, 0.36, 0.080), (0, 0, 0), 2, bevel=0.003)
    # Sharp silver crescent-moon front sight!
    pb.add_torus(0.042, 0.009, (0.0, 0.455, 0.145), (0, math.pi / 2, -0.55), 0, major_seg=18, minor_seg=6, arc=math.pi * 1.25)
    # Subtle rear hammer spike
    pb.add_crystal((0.0, -0.02, 0.125), (0, -0.7, 0.7), 0.085, 0.016, 0, sides=4)
    pb.build_object((0, 0, 0), parent=root)
    return root


# ---------------------------------------------------------------------------
# 4. 4 CORE 3D PROPS (grounded at Z=0 Blender / Y=0 Godot)
# ---------------------------------------------------------------------------

def build_prop_cofre() -> bpy.types.Object:
    clear_scene()
    m_oak = _mat_walnut()
    m_iron = _mat_dark_iron()
    m_brass = _mat_brass()
    m_gold = make_pbr_mat("M_ChestGold", "gold_coin", "#f5c242", "#a87018", metallic=0.95, rough_range=(0.16, 0.34), seed=501)
    m_glow = make_emissive_mat("M_ChestGlow", "#ffcf4d", strength=4.2)
    mats = [m_oak, m_iron, m_brass, m_gold, m_glow]

    root = make_empty("prop_cofre")

    # Hollowed wooden base box with iron straps, rivets, brass lock plate, glowing gold hoard inside!
    base = PartBuilder("Base", mats)
    # Thick outer walls forming a real hollow chest interior (W=1.00, D=0.64, H=0.44)
    base.add_box((1.00, 0.64, 0.07), (0.0, 0.0, 0.035), (0, 0, 0), 0, bevel=0.010)
    base.add_box((1.00, 0.08, 0.40), (0.0, 0.28, 0.24), (0, 0, 0), 0, bevel=0.010)
    base.add_box((1.00, 0.08, 0.40), (0.0, -0.28, 0.24), (0, 0, 0), 0, bevel=0.010)
    base.add_box((0.08, 0.56, 0.40), (-0.46, 0.0, 0.24), (0, 0, 0), 0, bevel=0.010)
    base.add_box((0.08, 0.56, 0.40), (0.46, 0.0, 0.24), (0, 0, 0), 0, bevel=0.010)
    # Heavy iron corner bands & horizontal straps
    for sx in (-0.48, -0.22, 0.22, 0.48):
        base.add_box((0.068, 0.675, 0.45), (sx, 0.0, 0.225), (0, 0, 0), 1, bevel=0.008, smooth=False)
    # Brass lion-shield keyhole latch on front (+Y)
    base.add_box((0.16, 0.045, 0.17), (0.0, 0.33, 0.36), (0, 0, 0), 2, bevel=0.010, smooth=False)
    base.add_box((0.042, 0.03, 0.068), (0.0, 0.352, 0.36), (0, 0, 0), 1, bevel=0.004)
    # Iron side carrying rings
    for side in (-1.0, 1.0):
        base.add_torus(0.085, 0.016, (side * 0.525, 0.0, 0.28), (0, math.pi / 2, 0), 1, major_seg=14, minor_seg=6)
    # Golden inner glow bed + mounded coin pile inside hollowed base
    base.add_box((0.82, 0.46, 0.14), (0.0, 0.0, 0.18), (0, 0, 0), 3, bevel=0.030, smooth=True)
    base.add_box((0.76, 0.40, 0.04), (0.0, 0.0, 0.28), (0, 0, 0), 4, bevel=0.010)
    for cx, cy in ((-0.24, 0.06), (0.0, -0.05), (0.22, 0.08), (-0.10, 0.12), (0.14, -0.10)):
        base.add_cylinder(0.065, 0.065, 0.032, (cx, cy, 0.30), (0.2, -0.15, 0), 3, segments=12)
    base.build_object((0, 0, 0), parent=root)

    # Separate Lid node pivoted cleanly at REAR HINGE (0, -0.32, 0.44) so Godot rotates Lid.rotation.x!
    lid = PartBuilder("Lid", mats)
    # Arched planked barrel-vault lid built from longitudinal arc rings
    n_arc = 10
    rings = []
    for x in (-0.50, 0.50):
        ring = []
        for i in range(n_arc + 1):
            a = math.pi * i / n_arc
            ring.append(Vector((x, math.cos(a) * 0.325, 0.44 + math.sin(a) * 0.28)))
        rings.append(ring)
    lid.add_loft(rings, 0, closed_ring=False, cap_start=False, cap_end=False, smooth=True)
    # Solid semicircular oak end-cap fans sealing arched barrel-vault lid watertight!
    for sx, flip in ((-0.495, True), (0.495, False)):
        c_v = lid.bm.verts.new(Vector((sx, 0.0, 0.44)))
        a_v = [lid.bm.verts.new(Vector((sx, math.cos(math.pi * i / n_arc) * 0.325, 0.44 + math.sin(math.pi * i / n_arc) * 0.28))) for i in range(n_arc + 1)]
        for i in range(n_arc):
            tri = (c_v, a_v[i + 1], a_v[i]) if flip else (c_v, a_v[i], a_v[i + 1])
            try:
                f = lid.bm.faces.new(tri)
                f.material_index = 0
                f.smooth = False
                for lp in f.loops:
                    lp[lid.uv_layer].uv = (0.5 + lp.vert.co.y * 1.4, (lp.vert.co.z - 0.44) * 2.2)
            except ValueError:
                pass
    lid.add_box((1.00, 0.65, 0.055), (0.0, 0.0, 0.448), (0, 0, 0), 0, bevel=0.008)
    # Iron arch straps over lid
    for sx in (-0.48, -0.22, 0.22, 0.48):
        lid.add_torus(0.33, 0.028, (sx, 0.0, 0.44), (0, math.pi / 2, 0), 1, major_seg=14, minor_seg=6, arc=math.pi)
    # Front brass clasp tongue dropping over latch
    lid.add_box((0.095, 0.042, 0.11), (0.0, 0.335, 0.42), (0, 0, 0), 2, bevel=0.006, smooth=False)
    lid.build_object((0.0, -0.32, 0.44), parent=root)
    return root


def build_prop_moneda() -> bpy.types.Object:
    clear_scene()
    m_gold = make_pbr_mat("M_GoldCoin", "gold_coin", "#ffca47", "#b07414", metallic=0.96, rough_range=(0.14, 0.32), normal_strength=1.2, seed=511)
    m_rim = _mat_brass()
    mats = [m_gold, m_rim]
    root = make_empty("prop_moneda")
    pb = PartBuilder("Mesh", mats)
    # Upright beveled sovereign gold coin (bottom at Z=0, facing +Y/-Y!)
    cz = 0.18
    pb.add_cylinder(0.18, 0.18, 0.052, (0.0, 0.0, cz), (math.pi / 2, 0, 0), 0, segments=28, bevel=0.012, smooth=True)
    # Raised outer milled rim ring on both sides
    for sy in (-0.026, 0.026):
        pb.add_torus(0.155, 0.016, (0.0, sy, cz), (math.pi / 2, 0, 0), 1, major_seg=28, minor_seg=8)
    # Crisp slender minted 8-pointed star relief on both faces!
    for sy, d in ((0.028, 1.0), (-0.028, -1.0)):
        for k in range(4):
            ang = k * math.pi / 4.0
            pb.add_box((0.175, 0.014, 0.018), (0.0, sy + d * 0.003, cz), (0, ang, 0), 1, bevel=0.003, smooth=False)
        pb.add_sphere((0.036, 0.015, 0.036), (0.0, sy + d * 0.005, cz), (0, 0, 0), 0, u_seg=12, v_seg=8)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_prop_portal() -> bpy.types.Object:
    clear_scene()
    m_stone = make_pbr_mat("M_PortalStone", "stone_moss", "#3d424b", "#2a453b", rough_range=(0.72, 0.95), normal_strength=1.25, seed=521)
    m_dark = make_pbr_mat("M_PortalBase", "stone_moss", "#282c34", "#1b2626", rough_range=(0.74, 0.96), seed=522)
    m_vortex = make_pbr_mat(
        "M_PortalVortex", "portal_swirl", "#14385c", "#7c3aed",
        rough_range=(0.18, 0.28), emissive_from_albedo=True, emissive_strength=1.55, tex_size=512, seed=523,
    )
    m_rune = make_emissive_mat("M_PortalRune", "#2de8d4", strength=3.4)
    m_ember = make_emissive_mat("M_PortalEmber", "#ff8826", strength=3.4)
    mats = [m_stone, m_dark, m_vortex, m_rune, m_ember]
    root = make_empty("prop_portal")
    pb = PartBuilder("Mesh", mats)
    # Stepped ancient stone plinth base grounded at Z=0
    pb.add_box((2.36, 0.86, 0.18), (0.0, 0.0, 0.09), (0, 0, 0), 1, bevel=0.022, smooth=False)
    pb.add_box((2.06, 0.68, 0.16), (0.0, 0.0, 0.26), (0, 0, 0), 0, bevel=0.018, smooth=False)
    # Twin carved monolithic pillars with glowing vertical rune strips
    for side in (-1.0, 1.0):
        pb.add_box((0.44, 0.56, 1.62), (side * 0.82, 0.0, 1.14), (0, 0, 0), 0, bevel=0.032, smooth=False)
        pb.add_box((0.52, 0.64, 0.16), (side * 0.82, 0.0, 1.94), (0, 0, 0), 1, bevel=0.020, smooth=False)
        # Carved glowing rune lines on front & back of pillars
        for sy in (0.285, -0.285):
            pb.add_box((0.055, 0.03, 0.96), (side * 0.82, sy, 1.14), (0, 0, 0), 3, bevel=0.005)
        # Flanked stone mini-brazier cups with glowing ember fire
        pb.add_cylinder(0.14, 0.18, 0.24, (side * 1.18, 0.26, 0.30), (0, 0, 0), 1, segments=8, bevel=0.012, smooth=False)
        pb.add_sphere((0.10, 0.10, 0.13), (side * 1.18, 0.26, 0.45), (0, 0, 0), 4, u_seg=10, v_seg=8)
    # Interlocking voussoir arch blocks + dramatic jagged keystone crown (~2.75 m tall!)
    arch_center_z = 1.92
    arch_r = 0.82
    for i in range(9):
        a = math.pi * (0.08 + 0.84 * i / 8.0)
        vx = math.cos(a) * arch_r
        vz = arch_center_z + math.sin(a) * (arch_r * 0.88)
        is_key = (i == 4)
        bw, bh = (0.34, 0.42) if is_key else (0.28, 0.32)
        pb.add_box((bw, 0.56 if not is_key else 0.64, bh), (vx, 0.0, vz), (0, -(a - math.pi / 2), 0), 1 if is_key else 0, bevel=0.028, smooth=False)
        if is_key:
            pb.add_crystal((0.0, 0.32, vz + 0.02), (0, 0, 1), 0.16, 0.045, 3, sides=4)
    # Double-sided swirled teal-violet runic portal plane recessed inside the stone arch!
    portal_rings = []
    # Elliptical plane built with explicit UV mapping 0..1 so swirl centers dead-on!
    n_p = 24
    center_v = pb.bm.verts.new(Vector((0.0, 0.0, 1.38)))
    ring_v = []
    for i in range(n_p):
        a = 2.0 * math.pi * i / n_p
        rx = math.cos(a) * 0.63
        rz = 1.38 + math.sin(a) * 1.04
        # Clamp flat bottom slightly above plinth top Z=0.34
        rz = max(0.34, rz)
        ring_v.append(pb.bm.verts.new(Vector((rx, 0.0, rz))))
    # Build thin double-sided disc (offset +/- 0.025 in Y) so both front & back render cleanly!
    for sy, rev in ((0.025, False), (-0.025, True)):
        cv = pb.bm.verts.new(Vector((0.0, sy, 1.38)))
        rv = [pb.bm.verts.new(Vector((v.co.x, sy, v.co.z))) for v in ring_v]
        for i in range(n_p):
            inext = (i + 1) % n_p
            tri = (cv, rv[inext], rv[i]) if rev else (cv, rv[i], rv[inext])
            try:
                f = pb.bm.faces.new(tri)
                f.material_index = 2
                f.smooth = True
                for lp in f.loops:
                    co = lp.vert.co
                    lp[pb.uv_layer].uv = (0.5 + co.x / 1.32, 0.5 + (co.z - 1.38) / 2.12)
            except ValueError:
                pass
    # Remove unused temp vertices
    for v in [center_v] + ring_v:
        pb.bm.verts.remove(v)
    pb.build_object((0, 0, 0), parent=root)
    return root


def build_prop_maniqui() -> bpy.types.Object:
    clear_scene()
    m_wood = _mat_walnut()
    m_burlap = make_pbr_mat("M_Burlap", "burlap", "#9e835c", "#594730", rough_range=(0.82, 0.98), normal_strength=1.25, seed=531)
    m_leather = _mat_leather_dark()
    m_target = make_pbr_mat("M_TargetRed", "cloth_weave", "#8c2a24", "#4d1613", rough_range=(0.76, 0.94), seed=532)
    m_iron = _mat_dark_iron()
    mats = [m_wood, m_burlap, m_leather, m_target, m_iron]
    root = make_empty("prop_maniqui")
    pb = PartBuilder("Mesh", mats)
    # Sturdy crossed oak timber base + angled knee-braces grounded at Z=0
    pb.add_box((0.92, 0.14, 0.085), (0.0, 0.0, 0.0425), (0, 0, 0), 0, bevel=0.010, smooth=False)
    pb.add_box((0.14, 0.92, 0.085), (0.0, 0.0, 0.0425), (0, 0, 0), 0, bevel=0.010, smooth=False)
    for sx, sy, rx, ry in ((0.20, 0.0, 0, -0.68), (-0.20, 0.0, 0, 0.68), (0.0, 0.20, 0.68, 0), (0.0, -0.20, -0.68, 0)):
        pb.add_box((0.065, 0.065, 0.36), (sx, sy, 0.19), (rx, ry, 0), 0, bevel=0.008, smooth=False)
    # Thick scarred central timber post
    pb.add_cylinder(0.068, 0.060, 1.50, (0.0, 0.0, 0.80), (0, 0, 0), 0, segments=12, bevel=0.008)
    # Stuffed stitched burlap torso sack cinched with dark leather belts
    pb.add_tube(
        [(0.0, 0.0, 0.66), (0.0, 0.0, 0.92), (0.0, 0.0, 1.18), (0.0, 0.0, 1.32)],
        [(0.15, 0.13), (0.24, 0.19), (0.26, 0.20), (0.14, 0.12)], 1, segments=18,
    )
    for bz in (0.74, 1.00):
        pb.add_torus(0.21 if bz > 0.9 else 0.17, 0.022, (0.0, 0.0, bz), (0, 0, 0), 2, major_seg=20, minor_seg=8)
    # Painted faded crimson target bullseye rings on front chest (+Y)
    pb.add_torus(0.115, 0.014, (0.0, 0.195, 1.14), (math.pi / 2, 0, 0), 3, major_seg=20, minor_seg=6)
    pb.add_sphere((0.042, 0.018, 0.042), (0.0, 0.205, 1.14), (0, 0, 0), 3, u_seg=10, v_seg=8)
    # Horizontal timber crossbar arms with rope/leather lashings + strapped wood buckler shield!
    pb.add_cylinder(0.040, 0.040, 1.08, (0.0, 0.0, 1.18), (0, math.pi / 2, 0), 0, segments=10, bevel=0.006)
    pb.add_torus(0.048, 0.016, (-0.28, 0.0, 1.18), (0, math.pi / 2, 0), 2, major_seg=12, minor_seg=6)
    pb.add_torus(0.048, 0.016, (0.28, 0.0, 1.18), (0, math.pi / 2, 0), 2, major_seg=12, minor_seg=6)
    pb.add_cylinder(0.17, 0.17, 0.042, (-0.42, 0.09, 1.16), (math.pi / 2, 0, 0.22), 0, segments=16, bevel=0.008)
    pb.add_cylinder(0.055, 0.055, 0.058, (-0.42, 0.11, 1.16), (math.pi / 2, 0, 0.22), 4, segments=10)
    # Wrapped rounded burlap head-sack reaching ~1.66 m
    pb.add_sphere((0.155, 0.148, 0.152), (0.0, 0.0, 1.48), (0, 0, 0), 1, u_seg=16, v_seg=12)
    pb.add_torus(0.098, 0.018, (0.0, 0.0, 1.35), (0, 0, 0), 2, major_seg=16, minor_seg=6)
    pb.add_box((0.048, 0.14, 0.048), (0.0, 0.0, 1.62), (0.08, 0, 0.5), 1, bevel=0.014, smooth=True)
    pb.build_object((0, 0, 0), parent=root)
    return root


# ---------------------------------------------------------------------------
# EEVEE Multi-Angle Contact Sheet Preview Renderer
# ---------------------------------------------------------------------------

def _pick_eevee_engine() -> str:
    items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items
    ids = {it.identifier for it in items}
    for cand in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        if cand in ids:
            return cand
    return "BLENDER_EEVEE"


def _render_lineup_png(
    out_png: str,
    builders: list[tuple[str, callable]],
    spacing: float,
    cam_pos: tuple[float, float, float],
    cam_target: tuple[float, float, float],
    *,
    lens: float = 42.0,
    res: tuple[int, int] = (1600, 900),
    rotate_z: float = 0.35,
    scale_override: float = 1.0,
    floor_visible: bool = True,
    add_back_clone: tuple[str, float, float] | None = None,
):
    pbr_clear_scene()
    scene = bpy.context.scene
    scene.render.engine = _pick_eevee_engine()
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = out_png
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.35

    # Moody dark slate-blue studio world (never flat black!)
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.045, 0.055, 0.088, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    # Build assets side-by-side along X without clearing scene
    # Temporarily bypass clear_scene inside builders!
    global _AUTO_CLEAR
    _AUTO_CLEAR = False
    try:
        n = len(builders)
        roots = []
        for idx, (label, fn) in enumerate(builders):
            root = fn()
            x = (idx - (n - 1) * 0.5) * spacing
            root.location = Vector((x, 0.0, 0.0))
            root.rotation_euler = (0.0, 0.0, rotate_z)
            root.scale = (scale_override, scale_override, scale_override)
            roots.append((label, root))
        if add_back_clone is not None:
            clone_name, cx, cz_rot = add_back_clone
            for label, fn in builders:
                if label == clone_name:
                    cr = fn()
                    cr.name = f"{clone_name}_rear"
                    cr.location = Vector((cx, -1.3, 0.0))
                    cr.rotation_euler = (0.0, 0.0, cz_rot)
                    break
    finally:
        _AUTO_CLEAR = True

    if floor_visible:
        f_mat = make_pbr_mat("M_StudioFloor", "stone_moss", "#282e3b", "#181c26", rough_range=(0.74, 0.92), seed=901, uv_scale=4.0)
        fp = PartBuilder("StudioFloor", [f_mat])
        fp.add_box((26.0, 18.0, 0.06), (0.0, 0.0, -0.03), (0, 0, 0), 0, uv_scale=0.6)
        fp.build_object((0, 0, 0))

    # Three-point moody studio lighting (warm key + cool fill + bright teal-blue rim)
    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        direction = Vector(target) - lo.location
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    t = Vector(cam_target)
    add_area("Key", (t.x + 5.5, t.y + 6.5, t.z + 5.2), t, 460.0, 4.5, (1.0, 0.88, 0.72))
    add_area("Fill", (t.x - 6.0, t.y + 4.0, t.z + 3.0), t, 175.0, 5.5, (0.58, 0.74, 1.0))
    add_area("Rim", (t.x - 2.0, t.y - 6.5, t.z + 4.8), t, 390.0, 4.5, (0.52, 0.88, 1.0))

    # Camera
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


def _render_weapons_props_png(out_png: str):
    """Arrange 7 weapons neatly elevated on top row + 4 grounded props on front row."""
    pbr_clear_scene()
    scene = bpy.context.scene
    scene.render.engine = _pick_eevee_engine()
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = out_png
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.40

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.045, 0.055, 0.088, 1.0)
    bg.inputs["Strength"].default_value = 0.9
    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    global _AUTO_CLEAR
    _AUTO_CLEAR = False
    try:
        wpns = [
            build_wpn_pistola_chispa, build_wpn_escopeta_cobre, build_wpn_rifle_runico,
            build_wpn_baculo_brasas, build_wpn_ballesta_doble, build_wpn_canon_eco, build_wpn_revolver_vacio,
        ]
        for idx, fn in enumerate(wpns):
            r = fn()
            x = (idx - 3.0) * 1.18
            # Display weapons cleanly elevated above props with breathing room so zero clipping/overlap!
            r.location = Vector((x, 0.35, 2.88))
            r.rotation_euler = (0.0, 0.0, -1.32)
            r.scale = (1.28, 1.28, 1.28)

        props = [
            (build_prop_cofre, -2.9, -0.1, 0.45, 1.0),
            (build_prop_moneda, -1.15, 0.2, 0.35, 2.2),
            (build_prop_maniqui, 0.72, -0.05, 0.32, 0.92),
            (build_prop_portal, 3.05, -0.35, 0.22, 0.78),
        ]
        for fn, x, y, rz, sc in props:
            r = fn()
            r.location = Vector((x, y, 0.0))
            r.rotation_euler = (0.0, 0.0, rz)
            r.scale = (sc, sc, sc)
    finally:
        _AUTO_CLEAR = True

    f_mat = make_pbr_mat("M_StudioFloor", "stone_moss", "#282e3b", "#181c26", rough_range=(0.74, 0.92), seed=902, uv_scale=4.0)
    fp = PartBuilder("StudioFloor", [f_mat])
    fp.add_box((22.0, 14.0, 0.06), (0.0, 0.0, -0.03), (0, 0, 0), 0, uv_scale=0.6)
    fp.build_object((0, 0, 0))

    t = Vector((0.0, 0.1, 1.65))
    for name, loc, energy, size, col in (
        ("Key", (4.5, 6.5, 5.2), 450.0, 4.5, (1.0, 0.89, 0.74)),
        ("Fill", (-5.5, 5.0, 3.0), 190.0, 5.0, (0.60, 0.76, 1.0)),
        ("Rim", (-1.0, -6.0, 4.5), 350.0, 4.5, (0.50, 0.88, 1.0)),
    ):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (t - lo.location).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("PreviewCam")
    cd.lens = 34.0
    co = bpy.data.objects.new("PreviewCam", cd)
    scene.collection.objects.link(co)
    co.location = Vector((0.0, 9.8, 2.6))
    co.rotation_euler = (t - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[PREVIEW] Rendered {out_png}")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview-dir", default="")
    parser.add_argument("--skip-export", action="store_true")
    parser.add_argument("--only-previews", action="store_true")
    args = parser.parse_args(argv)

    heroes_npcs = [
        ("hero_nilo", build_hero_nilo, "assets/models/chars/hero_nilo.glb"),
        ("hero_sera", build_hero_sera, "assets/models/chars/hero_sera.glb"),
        ("hero_bram", build_hero_bram, "assets/models/chars/hero_bram.glb"),
        ("npc_marek", build_npc_marek, "assets/models/chars/npc_marek.glb"),
        ("npc_vela", build_npc_vela, "assets/models/chars/npc_vela.glb"),
    ]
    mobs_boss = [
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
    ]
    props = [
        ("prop_cofre", build_prop_cofre, "assets/models/props/prop_cofre.glb"),
        ("prop_moneda", build_prop_moneda, "assets/models/props/prop_moneda.glb"),
        ("prop_portal", build_prop_portal, "assets/models/props/prop_portal.glb"),
        ("prop_maniqui", build_prop_maniqui, "assets/models/props/prop_maniqui.glb"),
    ]

    if not args.skip_export and not args.only_previews:
        for name, fn, rel_out in heroes_npcs + mobs_boss + weapons + props:
            root = fn()
            lo, hi, tris = asset_bounds_world(root)
            print(f"[BUILD] {name:<20s} tris={tris:5d} Z=[{lo.z:.3f},{hi.z:.3f}] size=({hi.x-lo.x:.2f},{hi.y-lo.y:.2f},{hi.z-lo.z:.2f})")
            export_godot_glb(str(REPO_ROOT / rel_out), root)

    if args.preview_dir:
        pd = Path(args.preview_dir)
        pd.mkdir(parents=True, exist_ok=True)
        _render_lineup_png(
            str(pd / "preview_heroes_npcs.png"),
            [(n, f) for n, f, _ in heroes_npcs],
            spacing=1.12,
            cam_pos=(0.0, 7.2, 1.42),
            cam_target=(0.0, 0.0, 0.70),
            lens=38.0,
            rotate_z=0.34,
        )
        _render_lineup_png(
            str(pd / "preview_mobs_boss.png"),
            [(n, f) for n, f, _ in mobs_boss],
            spacing=1.65,
            cam_pos=(0.95, 10.6, 2.25),
            cam_target=(0.95, -0.1, 1.50),
            lens=36.0,
            rotate_z=0.32,
            add_back_clone=("boss_hombre_vacio", 5.05, 2.55),
        )
        _render_weapons_props_png(str(pd / "preview_weapons_props.png"))


if __name__ == "__main__":
    main()
