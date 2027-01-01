"""Cap. 3 Diorama Builder: Fuerte de Cojines (vertical cushion fort + canopy tent).

Run with:
  blender.exe --background --python blender/build_fuerte_cojines.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diorama_kit as dk

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_GLB = REPO_ROOT / "assets" / "models" / "fuerte_cojines.glb"


def _add_canopy_tent(mats: dict) -> None:
    """Billowing stitched bedsheet canopy draping softly from upper back ridgepole."""
    bm = bmesh.new()
    cols = 20
    rows = 6
    grid = []
    for r in range(rows + 1):
        tv = r / rows
        gz = -3.06 + tv * 2.15
        row_vs = []
        for c in range(cols + 1):
            tu = c / cols
            gx = -5.85 + tu * 11.7
            # Gently draped scalloped tent profile peaking cleanly above ridgepole (never clipping!)
            ridge_y = 4.18 - abs(tu - 0.5) * 0.42
            sag = 0.22 * (1.0 - (2.0 * tv - 1.0) ** 2) * (0.65 + 0.35 * abs(tu - 0.5))
            gy = ridge_y - tv * 0.58 - sag
            row_vs.append(bm.verts.new(dk.g_to_b(gx, gy, gz)))
        grid.append(row_vs)
    for r in range(rows):
        for c in range(cols):
            f = bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
            f.material_index = 0
    dk._box_uv(bm, 0.35, 0.35)
    # Wooden broomstick ridgepole tucked cleanly beneath the canopy ridge
    dk.add_tube_between(bm, dk.g_to_b(-5.95, 3.88, -3.02), dk.g_to_b(5.95, 3.88, -3.02), 0.06, 0.06, 12, mat_idx=1)
    dk._link_obj("Prop_CanopySheet", bm, [mats["fabric_cream"], mats["wood_walnut"]], smooth=True)


def build() -> None:
    dk.ensure_textures()
    dk.clear_scene()
    mats = dk.MaterialLib().defaults()

    dk.add_shoebox_room(
        x_min=-6.0, x_max=6.0, z_min=-3.2, z_max=3.0, wall_h=4.35,
        mats=mats, wallpaper_key="wallpaper_warm", trim_key="wood_honey",
        side_left_key="wallpaper_warm", side_right_key="wallpaper_night",
    )

    # 3 quilted floor islands separated by 2 foldable flap moats (1.6 m each)
    dk.add_box("Floor_Left", (-6.0, -0.4, -3.2), (-2.6, 0.0, 3.0),
               mats["wood_honey"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Left_Col-convcolonly", (-6.0, -0.4, -3.2), (-2.6, 0.0, 3.0))

    dk.add_box("Floor_Mid", (-1.0, -0.4, -3.2), (1.6, 0.0, 3.0),
               mats["quilt_plaid"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.45)
    dk.add_collider("Floor_Mid_Col-convcolonly", (-1.0, -0.4, -3.2), (1.6, 0.0, 3.0))

    dk.add_box("Floor_Right", (3.2, -0.4, -3.2), (6.0, 0.0, 3.0),
               mats["wood_indigo"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Right_Col-convcolonly", (3.2, -0.4, -3.2), (6.0, 0.0, 3.0))

    dk.add_flap_cutout_tray("FlapTray_1", -2.6, 0.0, 0.0, -3.2, 3.0, mats, width=1.6, depth_y=0.85)
    dk.add_flap_cutout_tray("FlapTray_2", 1.6, 0.0, 0.0, -3.2, 3.0, mats, width=1.6, depth_y=0.85)

    # Soft rugs grounding left & right fort bases
    dk.add_rug("Prop_LeftRug", -5.65, -2.90, 0.35, 2.35, y_base=0.002, mats=mats, rug_key="rug_woven", fringes=True)

    # Towering cozy stitched cushion fort platforms (steps 0.65 m; top balcony 1.95 m <= bounce-star 2.2 m!)
    dk.add_cushion("Platform_Cushion_L1", (-5.55, 0.0, -2.85), (-2.95, 0.65, -0.65), mats["fabric_coral"], mats, add_col=True)
    dk.add_cushion("Platform_Cushion_L2", (-5.45, 0.65, -2.95), (-3.15, 1.30, -1.25), mats["fabric_teal"], mats, add_col=True)
    dk.add_cushion("Platform_Cushion_L3", (-5.20, 1.30, -3.00), (-3.45, 1.95, -1.75), mats["fabric_ochre"], mats, add_col=True)

    dk.add_cushion("Platform_Cushion_Mid", (-0.85, 0.0, -2.90), (1.45, 0.64, -1.45), mats["fabric_cream"], mats, add_col=True)

    dk.add_cushion("Platform_Cushion_R1", (3.35, 0.0, -2.85), (5.75, 0.65, -0.65), mats["fabric_ochre"], mats, add_col=True)
    dk.add_cushion("Platform_Cushion_R2", (3.55, 0.65, -2.95), (5.70, 1.32, -1.25), mats["fabric_indigo"], mats, add_col=True)
    dk.add_cushion("Platform_Cushion_R3", (3.85, 1.32, -3.00), (5.65, 1.98, -1.80), mats["fabric_plum"], mats, add_col=True)

    # Two sturdy brass lanterns on wooden pedestals tucked right beside the fort corners
    bulb_1 = dk.add_brass_lantern("Prop_Lantern_1", -3.45, 0.0, -0.05, mats, pedestal_h=0.48, scale=0.88)
    bulb_2 = dk.add_brass_lantern("Prop_Lantern_2", 3.90, 0.0, -0.05, mats, pedestal_h=0.48, scale=0.88)
    lamp_sw_1 = (-4.05, 0.0, -0.05)
    lamp_sw_2 = (4.50, 0.0, -0.05)
    dk.add_lamp_switch("Prop_LampSwitch_1", *lamp_sw_1, mats)
    dk.add_lamp_switch("Prop_LampSwitch_2", *lamp_sw_2, mats)

    # Canopy bedsheet tent & glowing origami star fairy lights underneath!
    _add_canopy_tent(mats)
    dk.add_star_fairy_lights("Prop_FairyLights_1", -5.50, 5.50, 3.40, -2.45, sag=0.42, mats=mats, count=10)
    dk.add_framed_postcard("Prop_FortDrawing", 0.30, 2.25, -3.19, 1.32, 1.00, mats["postcard_sun"], mats)

    # Scattered craft crayons & miniature bolster pillow
    dk.add_crayon("Prop_Crayon_1", -3.20, 0.0, 2.30, 0.25, mats["crayon_sky"], mats)
    dk.add_crayon("Prop_Crayon_2", 0.35, 0.0, 2.25, -0.35, mats["crayon_coral"], mats)
    dk.add_crayon("Prop_Crayon_3", 4.45, 0.0, 2.20, 0.72, mats["crayon_gold"], mats)

    exit_pos = (5.05, 0.0, 0.55)
    dk.add_exit_bookmark_mat("Prop_ExitMat", exit_pos[0], exit_pos[1], exit_pos[2], mats)

    cam_pos = (0.0, 6.6, 13.8)
    look_pos = (0.0, 1.45, -0.45)
    dk.add_anchor("Camera_Anchor", *cam_pos)
    dk.add_anchor("Camera_LookAt", *look_pos)
    dk.add_anchor("Spawn_P1", -4.85, 0.05, 1.35)
    dk.add_anchor("Spawn_P2", -3.75, 0.05, 1.35)
    dk.add_anchor("Lamp_Anchor_1", *lamp_sw_1)
    dk.add_anchor("Lamp_Anchor_2", *lamp_sw_2)
    dk.add_anchor("Lamp_Bulb_1", *bulb_1)
    dk.add_anchor("Lamp_Bulb_2", *bulb_2)
    dk.add_anchor("Flap_Anchor_1", -2.6, 0.0, 0.0)
    dk.add_anchor("Flap_Safe_Left_1", -3.25, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right_1", -0.35, 0.05, 0.0)
    dk.add_anchor("Flap_Anchor_2", 1.6, 0.0, 0.0)
    dk.add_anchor("Flap_Safe_Left_2", 0.95, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right_2", 3.85, 0.05, 0.0)
    dk.add_anchor("Enemy_Spawn_1", -0.25, 0.05, -0.85)
    dk.add_anchor("Enemy_Spawn_2", 0.85, 0.05, 1.15)
    dk.add_anchor("Enemy_Spawn_3", 4.15, 0.05, 1.35)
    dk.add_anchor("Enemy_Spawn_4", -4.30, 1.35, -2.05)  # perched on cushion L2!
    dk.add_anchor("Exit_Bookmark_Anchor", exit_pos[0], 0.05, exit_pos[2])

    dk.setup_preview_and_render(
        "fuerte_cojines",
        cam_g=cam_pos,
        look_g=look_pos,
        fov_deg=40.0,
        bulb_positions_g=[bulb_1, bulb_2],
        moon_energy=1.35,
        bulb_energy=210.0,
    )
    dk.export_room_glb(OUT_GLB)


if __name__ == "__main__":
    build()
