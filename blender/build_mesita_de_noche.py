"""Cap. 1 Diorama Builder: Mesita de Noche (v1 handcrafted overhaul).

Run with:
  blender.exe --background --python blender/build_mesita_de_noche.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diorama_kit as dk

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_GLB = REPO_ROOT / "assets" / "models" / "mesita_de_noche.glb"


def build() -> None:
    dk.ensure_textures()
    dk.clear_scene()
    mats = dk.MaterialLib().defaults()

    # Crafted cardboard shoebox frame (warm bedside indigo wallpaper + walnut trim)
    dk.add_shoebox_room(
        x_min=-5.5, x_max=5.9, z_min=-3.2, z_max=3.0, wall_h=4.0,
        mats=mats, wallpaper_key="wallpaper_night", trim_key="wood_walnut",
        side_left_key="wallpaper_warm", side_right_key="wallpaper_night",
    )

    # Warm honey wood main floor + cooler dusk wood right island (walnut vertical lip, clean grain!)
    dk.add_box("Floor_Main", (-5.5, -0.4, -3.2), (1.5, 0.0, 3.0),
               mats["wood_honey"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Main_Col-convcolonly", (-5.5, -0.4, -3.2), (1.5, 0.0, 3.0))

    dk.add_box("Floor_Island", (3.1, -0.4, -3.2), (5.9, 0.0, 3.0),
               mats["wood_indigo"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Island_Col-convcolonly", (3.1, -0.4, -3.2), (5.9, 0.0, 3.0))

    # Recessed quilted under-desk tray beneath flap gap (no ugly empty blue void!)
    dk.add_flap_cutout_tray("FlapTray_1", 1.5, 0.0, 0.0, -3.2, 3.0, mats, width=1.6, depth_y=0.85)

    # Stacked hardcover cloth-bound books (step 0.65 m <= jump apex 1.22 m!)
    dk.add_book(
        "Platform_Books_Low", (-4.85, 0.0, -2.85), (-1.85, 0.65, -0.55),
        cover_mat=mats["book_teal"], mats=mats, spine_side="front", spine_mat=mats["fabric_teal"], add_ribbon=True, add_col=True,
    )
    dk.add_book(
        "Platform_Books_High", (-4.85, 0.65, -2.85), (-2.35, 1.30, -1.55),
        cover_mat=mats["book_plum"], mats=mats, spine_side="right", spine_mat=mats["fabric_plum"], add_ribbon=True, add_col=True,
    )
    # Decorative lean wooden ruler next to low book stack (visual craft detail)
    dk.add_ruler_prop("Prop_RulerRamp", (-1.05, 0.03, -1.95), (-1.83, 0.62, -1.95), width=0.36, mats=mats)

    # Articulated brass desk lamp grounded 100% FLUSH on Platform_Books_High top (y=1.30)
    # Peak height ~2.85 m -> comfortably inside wall (4.0 m) and camera frustum!
    bulb_pos = dk.add_desk_lamp(
        "Prop_DeskLamp", base_gx=-3.85, base_gy=1.30, base_gz=-2.25,
        mats=mats, aim_dir_g=(1.0, 0.45), scale=0.92, shade_key="lamp_enamel_terra",
    )

    # Vintage wooden toggle switch grounded flush on Platform_Books_Low top (y=0.65)
    lamp_sw = (-2.95, 0.65, -1.00)
    dk.add_lamp_switch("Prop_LampSwitch", lamp_sw[0], lamp_sw[1], lamp_sw[2], mats)

    # Woven braided rug with tassels (replaces giant flat grey rectangle!)
    dk.add_rug("Prop_WovenRug", -4.45, -0.45, -0.15, 2.30, y_base=0.002, mats=mats, rug_key="rug_woven", fringes=True)

    # Cozy bedside storytelling props (all flush on floor!)
    dk.add_alarm_clock("Prop_AlarmClock", 0.35, 0.0, -2.42, mats, yaw=-0.22)
    dk.add_pencil_cup("Prop_PencilCup", -1.05, 0.0, -2.48, mats)
    dk.add_crayon("Prop_Crayon_1", -0.25, 0.0, 2.15, 0.38, mats["crayon_coral"], mats)
    dk.add_crayon("Prop_Crayon_2", -1.65, 0.0, 2.48, -0.62, mats["crayon_teal"], mats)
    dk.add_crayon("Prop_Crayon_3", 0.72, 0.0, -1.85, 0.92, mats["crayon_gold"], mats)

    # Small decorative book stack & lantern-accent saucer on right island back corner
    dk.add_book(
        "Prop_SideBook_1", (3.65, 0.0, -2.85), (5.35, 0.36, -1.85),
        cover_mat=mats["book_ochre"], mats=mats, spine_side="front", spine_mat=mats["fabric_ochre"], add_ribbon=True, add_col=False,
    )
    dk.add_book(
        "Prop_SideBook_2", (3.85, 0.36, -2.75), (5.20, 0.62, -1.95),
        cover_mat=mats["book_coral"], mats=mats, spine_side="left", spine_mat=mats["fabric_coral"], add_ribbon=False, add_col=False,
    )
    # Soft pleated night curtain hanging cleanly on right back wall
    dk.add_draped_curtain("Prop_ShadowCurtain", 4.70, 5.82, 0.0, 3.85, -3.14, mats["fabric_indigo"], pleats=4)

    # Wall charm: 2 framed childhood postcards + paper-star fairy lights in front of curtain!
    dk.add_framed_postcard("Prop_Postcard_1", -0.95, 2.42, -3.19, 1.35, 1.05, mats["postcard_moon"], mats)
    dk.add_framed_postcard("Prop_Postcard_2", 2.35, 2.55, -3.19, 1.18, 0.95, mats["postcard_boat"], mats)
    dk.add_star_fairy_lights("Prop_FairyLights", -5.25, 5.55, 3.68, -2.80, sag=0.40, mats=mats, count=9)

    # Subtle glowing-bookmark exit mat on the right island
    exit_pos = (4.70, 0.0, -0.45)
    dk.add_exit_bookmark_mat("Prop_ExitMat", exit_pos[0], exit_pos[1], exit_pos[2], mats)

    # Standardized Godot Anchor Empties (+ v0 compatibility aliases!)
    cam_pos = (0.2, 6.2, 12.6)
    look_pos = (0.2, 1.25, -0.35)
    dk.add_anchor("Camera_Anchor", *cam_pos)
    dk.add_anchor("Camera_LookAt", *look_pos)
    dk.add_anchor("Spawn_P1", -1.2, 0.05, 1.2)
    dk.add_anchor("Spawn_P2", -0.1, 0.05, 1.2)
    dk.add_anchor("Lamp_Anchor_1", *lamp_sw)
    dk.add_anchor("Lamp_Switch_Anchor", *lamp_sw)  # v0 alias
    dk.add_anchor("Lamp_Bulb_1", *bulb_pos)
    dk.add_anchor("Flap_Anchor_1", 1.5, 0.0, 0.0)
    dk.add_anchor("Flap_Anchor", 1.5, 0.0, 0.0)     # v0 alias
    dk.add_anchor("Flap_Safe_Left_1", 0.85, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Left", 0.85, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right_1", 3.75, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right", 3.75, 0.05, 0.0)
    dk.add_anchor("Enemy_Spawn_1", 0.35, 0.05, -1.25)
    dk.add_anchor("Enemy_Spawn_2", 4.35, 0.05, 1.15)
    dk.add_anchor("Enemy_Spawn_3", 4.10, 0.05, -1.05)
    dk.add_anchor("Enemy_Spawn_4", -0.45, 0.05, -0.35)
    dk.add_anchor("Pinza_Spawn_1", 0.35, 0.05, -1.25)  # v0 alias
    dk.add_anchor("Pinza_Spawn_2", 4.35, 0.05, 1.15)   # v0 alias
    dk.add_anchor("Exit_Bookmark_Anchor", exit_pos[0], 0.05, exit_pos[2])

    dk.setup_preview_and_render(
        "mesita_de_noche",
        cam_g=cam_pos,
        look_g=look_pos,
        fov_deg=40.0,
        bulb_positions_g=[bulb_pos],
        moon_energy=1.55,
        bulb_energy=240.0,
    )
    dk.export_room_glb(OUT_GLB)


if __name__ == "__main__":
    build()
