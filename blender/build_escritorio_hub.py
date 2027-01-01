"""Hub Backdrop Diorama Builder: Escritorio-Mapa (open giant sketchbook desk).

Run with:
  blender.exe --background --python blender/build_escritorio_hub.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diorama_kit as dk

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_GLB = REPO_ROOT / "assets" / "models" / "escritorio_hub.glb"


def _add_open_sketchbook(mats: dict) -> None:
    """Open giant cloth-bound sketchbook resting flush on desk (y=0.0 -> pages y~0.24)."""
    # Hardcover cloth base overhang
    dk.add_box("Prop_SketchCover", (-2.85, 0.0, -1.85), (2.85, 0.08, 1.55),
               mats["book_plum"], side_mat=mats["brass"], bevel=0.02, uv_scale=0.35)
    # Recessed thick cream page block base
    dk.add_box("Prop_SketchBlock", (-2.72, 0.08, -1.72), (2.72, 0.22, 1.42),
               mats["book_pages"], bevel=0.015, uv_scale=0.8)

    # Gently arched open spread top sheet with fitted sketchbook map UV!
    bm = bmesh.new()
    cols, rows = 24, 6
    x0, x1 = -2.68, 2.68
    z0, z1 = -1.68, 1.38
    grid = []
    for r in range(rows + 1):
        tv = r / rows
        gz = z0 + (z1 - z0) * tv
        row_vs = []
        for c in range(cols + 1):
            tu = c / cols
            gx = x0 + (x1 - x0) * tu
            # Smooth double-page open curve dipping cleanly into center spine!
            dist_mid = abs(tu - 0.5) * 2.0
            arch = math.sin(dist_mid * math.pi) * 0.075 + 0.02 * dist_mid
            gy = 0.225 + arch
            row_vs.append(bm.verts.new(dk.g_to_b(gx, gy, gz)))
        grid.append(row_vs)

    uv_l = bm.loops.layers.uv.verify()
    for r in range(rows):
        for c in range(cols):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = 0
            coords = [
                (c / cols, 1.0 - r / rows),
                ((c + 1) / cols, 1.0 - r / rows),
                ((c + 1) / cols, 1.0 - (r + 1) / rows),
                (c / cols, 1.0 - (r + 1) / rows),
            ]
            for loop, uv in zip(f.loops, coords):
                loop[uv_l].uv = uv
    dk._link_obj("Prop_SketchSpread", bm, [mats["sketchbook"]], smooth=True)

    # Silk ribbon bookmark running down the spine & resting gently on desk front
    rb = bmesh.new()
    dk.add_sub_box(rb, dk.g_to_b(0.0, 0.225, -0.15), Vector((0.12, 3.10, 0.02)), bevel=0.005, mat_idx=0)
    dk.add_sub_box(rb, dk.g_to_b(0.05, 0.02, 1.72), Vector((0.12, 0.56, 0.02)),
                   bevel=0.005, rot_euler=Euler((0.0, 0.0, -0.15)), mat_idx=0)
    dk._link_obj("Prop_SketchRibbon", rb, [mats["fabric_coral"]])


def _add_ink_bottle(gx: float, gy: float, gz: float, mats: dict) -> None:
    """Faceted dark-indigo glass ink bottle with cork stopper & wooden dip pen."""
    bm = bmesh.new()
    dk.add_tube_between(bm, dk.g_to_b(gx, gy, gz), dk.g_to_b(gx, gy + 0.42, gz), 0.30, 0.26, 8, mat_idx=0)
    dk.add_tube_between(bm, dk.g_to_b(gx, gy + 0.42, gz), dk.g_to_b(gx, gy + 0.56, gz), 0.14, 0.13, 12, mat_idx=0)
    dk.add_tube_between(bm, dk.g_to_b(gx, gy + 0.56, gz), dk.g_to_b(gx, gy + 0.72, gz), 0.115, 0.135, 12, mat_idx=1)
    # Brass collar ring around neck
    dk.add_tube_between(bm, dk.g_to_b(gx, gy + 0.48, gz), dk.g_to_b(gx, gy + 0.53, gz), 0.15, 0.15, 12, mat_idx=2)
    # Dip pen resting beside bottle flush on desk!
    dk.add_tube_between(bm, dk.g_to_b(gx - 0.35, gy + 0.035, gz + 0.52), dk.g_to_b(gx + 0.55, gy + 0.035, gz + 0.38),
                        0.03, 0.015, 8, mat_idx=3)
    dk.add_tube_between(bm, dk.g_to_b(gx + 0.55, gy + 0.035, gz + 0.38), dk.g_to_b(gx + 0.72, gy + 0.035, gz + 0.35),
                        0.025, 0.004, 6, mat_idx=2)
    dk._link_obj("Prop_InkBottle", bm, [mats["ink_glass"], mats["cork"], mats["brass"], mats["wood_walnut"]], smooth=False)


def _add_watercolor_tin(gx: float, gy: float, gz: float, mats: dict) -> None:
    """Open cream enamel watercolor palette tin with 8 jewel paint pans & brush."""
    bm = bmesh.new()
    # Flat base tray
    dk.add_sub_box(bm, dk.g_to_b(gx, gy + 0.055, gz), Vector((1.42, 0.78, 0.11)), bevel=0.018, mat_idx=0)
    # Hinged open lid leaning gently back
    dk.add_sub_box(bm, dk.g_to_b(gx, gy + 0.36, gz - 0.52), Vector((1.42, 0.72, 0.06)),
                   bevel=0.015, rot_euler=Euler((1.15, 0.0, 0.0)), mat_idx=0)
    # 8 colorful paint pans seated inside tray
    pan_mat_indices = [1, 2, 3, 4, 5, 1, 3, 2]
    for i in range(4):
        for r in range(2):
            px = gx - 0.45 + i * 0.30
            pz = gz - 0.16 + r * 0.32
            dk.add_sub_box(bm, dk.g_to_b(px, gy + 0.12, pz), Vector((0.22, 0.24, 0.055)),
                           bevel=0.01, mat_idx=pan_mat_indices[r * 4 + i])
    # Tiny brush resting along front of tray
    dk.add_tube_between(bm, dk.g_to_b(gx - 0.65, gy + 0.04, gz + 0.56), dk.g_to_b(gx + 0.55, gy + 0.04, gz + 0.60),
                        0.025, 0.020, 8, mat_idx=6)
    dk.add_tube_between(bm, dk.g_to_b(gx + 0.55, gy + 0.04, gz + 0.60), dk.g_to_b(gx + 0.72, gy + 0.04, gz + 0.60),
                        0.025, 0.008, 8, mat_idx=2)
    dk._link_obj("Prop_WatercolorTin", bm, [
        mats["paint_cream"],
        mats["crayon_coral"], mats["crayon_teal"], mats["crayon_gold"], mats["crayon_plum"], mats["crayon_sky"],
        mats["wood_walnut"],
    ])


def build() -> None:
    dk.ensure_textures()
    dk.clear_scene()
    mats = dk.MaterialLib().defaults()

    dk.add_shoebox_room(
        x_min=-5.5, x_max=5.5, z_min=-3.2, z_max=3.0, wall_h=3.9,
        mats=mats, wallpaper_key="wallpaper_hub", trim_key="wood_walnut",
        side_left_key="wallpaper_warm", side_right_key="wallpaper_hub",
    )

    # Rich honey-wood desk surface (walnut vertical lip, glossy ink bottle!)
    mats["ink_glass"].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.14
    dk.add_box("Floor_Desk", (-5.5, -0.4, -3.2), (5.5, 0.0, 3.0),
               mats["wood_honey"], side_mat=mats["wood_walnut"], bevel=0.03, uv_scale=0.36)
    dk.add_collider("Floor_Desk_Col-convcolonly", (-5.5, -0.4, -3.2), (5.5, 0.0, 3.0))

    # Open giant illustrated sketchbook centerpiece!
    _add_open_sketchbook(mats)
    dk.add_collider("Prop_Sketchbook_Col-convcolonly", (-2.85, 0.0, -1.85), (2.85, 0.24, 1.55))

    # Warm articulated brass desk lamp curving over the sketchbook left page
    bulb_pos = dk.add_desk_lamp(
        "Prop_DeskLamp", base_gx=-4.10, base_gy=0.0, base_gz=-1.65,
        mats=mats, aim_dir_g=(1.0, 0.42), scale=1.12, shade_key="lamp_enamel_terra",
    )
    lamp_sw = (-3.35, 0.0, -0.85)
    dk.add_lamp_switch("Prop_LampSwitch", *lamp_sw, mats)

    # Handcrafted stationery around the sketchbook
    dk.add_pencil_cup("Prop_PencilCup", -4.15, 0.0, 0.95, mats)
    _add_ink_bottle(3.75, 0.0, -1.45, mats)
    _add_watercolor_tin(3.95, 0.0, 0.85, mats)
    dk.add_ruler_prop("Prop_Ruler", (-2.15, 0.03, 2.08), (1.85, 0.03, 2.28), width=0.34, mats=mats)

    # Scattered chunky wax crayons
    dk.add_crayon("Prop_Crayon_1", -3.45, 0.0, 1.95, 0.58, mats["crayon_coral"], mats)
    dk.add_crayon("Prop_Crayon_2", -2.95, 0.0, 2.32, 0.14, mats["crayon_gold"], mats)
    dk.add_crayon("Prop_Crayon_3", 2.75, 0.0, 2.05, -0.45, mats["crayon_teal"], mats)
    dk.add_crayon("Prop_Crayon_4", 3.55, 0.0, 2.38, -0.85, mats["crayon_plum"], mats)

    # Back wall framed postcards & warm paper-star fairy lights
    dk.add_framed_postcard("Prop_WallArt_1", -1.95, 2.25, -3.19, 1.25, 1.00, mats["postcard_moon"], mats)
    dk.add_framed_postcard("Prop_WallArt_2", 0.0, 2.40, -3.19, 1.15, 0.92, mats["postcard_sun"], mats)
    dk.add_framed_postcard("Prop_WallArt_3", 1.95, 2.25, -3.19, 1.25, 1.00, mats["postcard_boat"], mats)
    dk.add_star_fairy_lights("Prop_FairyLights", -5.20, 5.20, 3.55, -3.02, sag=0.36, mats=mats, count=9)

    cam_pos = (0.0, 6.2, 11.4)
    look_pos = (0.0, 0.85, -0.25)
    dk.add_anchor("Camera_Anchor", *cam_pos)
    dk.add_anchor("Camera_LookAt", *look_pos)
    dk.add_anchor("Spawn_P1", -0.85, 0.25, 0.65)
    dk.add_anchor("Spawn_P2", 0.85, 0.25, 0.65)
    dk.add_anchor("Lamp_Anchor_1", *lamp_sw)
    dk.add_anchor("Lamp_Bulb_1", *bulb_pos)
    dk.add_anchor("Chapter_Anchor_1", -1.48, 0.28, 0.30)
    dk.add_anchor("Chapter_Anchor_2", -0.48, 0.28, -0.78)
    dk.add_anchor("Chapter_Anchor_3", 0.58, 0.28, 0.20)
    dk.add_anchor("Chapter_Anchor_4", 1.56, 0.28, -0.70)
    dk.add_anchor("Exit_Bookmark_Anchor", 1.56, 0.28, -0.70)

    dk.setup_preview_and_render(
        "escritorio_hub",
        cam_g=cam_pos,
        look_g=look_pos,
        fov_deg=40.0,
        bulb_positions_g=[bulb_pos],
        moon_energy=1.65,
        bulb_energy=240.0,
    )
    dk.export_room_glb(OUT_GLB)


if __name__ == "__main__":
    build()
