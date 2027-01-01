"""Cap. 4 Diorama Builder: La Silla junto a la Ventana — El Abrigo Vacío.

Run with:
  blender.exe --background --python blender/build_silla_ventana.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diorama_kit as dk

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_GLB = REPO_ROOT / "assets" / "models" / "silla_ventana.glb"


def build() -> None:
    dk.ensure_textures()
    dk.clear_scene()
    mats = dk.MaterialLib().defaults()

    # Shoebox room with punched back wall opening for the REAL slatted moonlit window!
    dk.add_shoebox_room(
        x_min=-6.0, x_max=6.0, z_min=-3.2, z_max=3.0, wall_h=4.35,
        mats=mats, wallpaper_key="wallpaper_night", trim_key="wood_walnut",
        side_left_key="wallpaper_night", side_right_key="wallpaper_night",
        skip_back_window_rect=(-2.15, 2.15, 1.35, 3.82),
    )

    # 3 floor segments separated by 2 symmetrical moonlight flap gaps (width 1.6 m each!)
    dk.add_box("Floor_Left", (-6.0, -0.4, -3.2), (-3.0, 0.0, 3.0),
               mats["wood_indigo"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Left_Col-convcolonly", (-6.0, -0.4, -3.2), (-3.0, 0.0, 3.0))

    dk.add_box("Floor_Center", (-1.4, -0.4, -3.2), (1.4, 0.0, 3.0),
               mats["wood_honey"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Center_Col-convcolonly", (-1.4, -0.4, -3.2), (1.4, 0.0, 3.0))

    dk.add_box("Floor_Right", (3.0, -0.4, -3.2), (6.0, 0.0, 3.0),
               mats["wood_indigo"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Right_Col-convcolonly", (3.0, -0.4, -3.2), (6.0, 0.0, 3.0))

    dk.add_flap_cutout_tray("FlapTray_1", -3.0, 0.0, 0.0, -3.2, 3.0, mats, width=1.6, depth_y=0.85)
    dk.add_flap_cutout_tray("FlapTray_2", 1.4, 0.0, 0.0, -3.2, 3.0, mats, width=1.6, depth_y=0.85)

    # Woven center runner catching moonlight straight across the room
    dk.add_rug("Prop_MoonlightRug", -1.25, 1.25, -2.85, 2.55, y_base=0.002, mats=mats, rug_key="rug_woven", fringes=True)

    # Real slatted moonlit bedroom window + pleated indigo curtains
    dk.add_bedroom_window("Prop_MoonWindow", -2.15, 2.15, 1.35, 3.82, -3.20, mats)

    # Iconic giant wooden bedroom chair centerpiece (poetic Little Nightmares scale!)
    # Top slats reach ~2.98 m so the glowing crescent moon clearly peeks past the chair!
    dk.add_giant_chair("Prop_GiantChair", 0.0, 0.0, -2.15, mats, seat_w=2.15, seat_d=1.32, seat_y=1.08, back_h=1.82)

    # 4 corner brass lantern pedestals (Lamp_Anchor_1..4 + Lamp_Bulb_1..4)
    lantern_coords = [
        (-4.90, 0.0, 1.65),   # 1 front-left
        (-4.90, 0.0, -1.95),  # 2 back-left
        (4.90, 0.0, -1.95),   # 3 back-right
        (4.90, 0.0, 1.65),    # 4 front-right
    ]
    switch_coords = [
        (-4.22, 0.0, 1.65),
        (-4.22, 0.0, -1.95),
        (4.22, 0.0, -1.95),
        (4.22, 0.0, 1.65),
    ]
    bulbs = []
    for i, (lx, ly, lz) in enumerate(lantern_coords, start=1):
        bpos = dk.add_brass_lantern(f"Prop_CornerLantern_{i}", lx, ly, lz, mats, pedestal_h=0.52, scale=0.88)
        dk.add_lamp_switch(f"Prop_LampSwitch_{i}", *switch_coords[i - 1], mats)
        bulbs.append(bpos)

    # Quiet bedtime details on left & right walls
    dk.add_book("Prop_BedtimeBook_L", (-5.55, 0.0, -0.95), (-3.85, 0.42, 0.35),
                cover_mat=mats["book_plum"], mats=mats, spine_side="right", spine_mat=mats["fabric_plum"], add_ribbon=True, add_col=False)
    dk.add_cushion("Prop_FloorCushion_R", (3.65, 0.0, -0.95), (5.55, 0.45, 0.55),
                   mats["fabric_teal"], mats, add_col=False)
    dk.add_framed_postcard("Prop_WallPostcard_L", -4.15, 2.55, -3.19, 1.15, 0.92, mats["postcard_moon"], mats)
    dk.add_framed_postcard("Prop_WallPostcard_R", 4.15, 2.55, -3.19, 1.15, 0.92, mats["postcard_sun"], mats)

    # Gentle paper-star garland along upper side margins framing the window
    dk.add_star_fairy_lights("Prop_Stars_L", -5.75, -2.55, 3.85, -3.02, sag=0.25, mats=mats, count=4)
    dk.add_star_fairy_lights("Prop_Stars_R", 2.55, 5.75, 3.85, -3.02, sag=0.25, mats=mats, count=4)

    exit_pos = (0.0, 0.0, -1.15)
    dk.add_exit_bookmark_mat("Prop_ExitMat", exit_pos[0], exit_pos[1], exit_pos[2], mats)

    cam_pos = (0.0, 6.4, 13.6)
    look_pos = (0.0, 1.45, -0.45)
    dk.add_anchor("Camera_Anchor", *cam_pos)
    dk.add_anchor("Camera_LookAt", *look_pos)
    dk.add_anchor("Spawn_P1", -0.65, 0.05, 1.75)
    dk.add_anchor("Spawn_P2", 0.65, 0.05, 1.75)
    for i, (sw, bp) in enumerate(zip(switch_coords, bulbs), start=1):
        dk.add_anchor(f"Lamp_Anchor_{i}", *sw)
        dk.add_anchor(f"Lamp_Bulb_{i}", *bp)
    dk.add_anchor("Flap_Anchor_1", -3.0, 0.0, 0.0)
    dk.add_anchor("Flap_Safe_Left_1", -3.65, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right_1", -0.75, 0.05, 0.0)
    dk.add_anchor("Flap_Anchor_2", 1.4, 0.0, 0.0)
    dk.add_anchor("Flap_Safe_Left_2", 0.75, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right_2", 3.65, 0.05, 0.0)
    dk.add_anchor("Enemy_Spawn_1", -4.45, 0.05, 0.65)
    dk.add_anchor("Enemy_Spawn_2", 4.45, 0.05, 0.65)
    dk.add_anchor("Enemy_Spawn_3", -0.80, 0.05, -0.75)
    dk.add_anchor("Enemy_Spawn_4", 0.80, 0.05, -0.75)
    dk.add_anchor("Boss_Anchor", 0.0, 0.05, -0.35)
    dk.add_anchor("Exit_Bookmark_Anchor", exit_pos[0], 0.05, exit_pos[2])

    dk.setup_preview_and_render(
        "silla_ventana",
        cam_g=cam_pos,
        look_g=look_pos,
        fov_deg=40.0,
        bulb_positions_g=bulbs,
        moon_energy=1.55,
        bulb_energy=150.0,
        ambient_rgb=(0.12, 0.14, 0.27),
    )
    dk.export_room_glb(OUT_GLB)


if __name__ == "__main__":
    build()
