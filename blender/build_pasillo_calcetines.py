"""Cap. 2 Diorama Builder: Pasillo de Calcetines — Corte del Rey Pinza.

Run with:
  blender.exe --background --python blender/build_pasillo_calcetines.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diorama_kit as dk

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_GLB = REPO_ROOT / "assets" / "models" / "pasillo_calcetines.glb"


def build() -> None:
    dk.ensure_textures()
    dk.clear_scene()
    mats = dk.MaterialLib().defaults()

    dk.add_shoebox_room(
        x_min=-6.0, x_max=6.0, z_min=-3.2, z_max=3.0, wall_h=4.1,
        mats=mats, wallpaper_key="wallpaper_warm", trim_key="wood_walnut",
        side_left_key="wallpaper_hub", side_right_key="wallpaper_night",
    )

    # 3 floor segments separated by 2 symmetrical foldable flap gaps (width 1.6 m each!)
    dk.add_box("Floor_Left", (-6.0, -0.4, -3.2), (-2.3, 0.0, 3.0),
               mats["wood_honey"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Left_Col-convcolonly", (-6.0, -0.4, -3.2), (-2.3, 0.0, 3.0))

    dk.add_box("Floor_Center", (-0.7, -0.4, -3.2), (2.1, 0.0, 3.0),
               mats["wood_honey"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Center_Col-convcolonly", (-0.7, -0.4, -3.2), (2.1, 0.0, 3.0))

    dk.add_box("Floor_Right", (3.7, -0.4, -3.2), (6.0, 0.0, 3.0),
               mats["wood_indigo"], side_mat=mats["wood_walnut"], bevel=0.025, uv_scale=0.38)
    dk.add_collider("Floor_Right_Col-convcolonly", (3.7, -0.4, -3.2), (6.0, 0.0, 3.0))

    # Recessed quilted under-floor trays beneath both flap gaps
    dk.add_flap_cutout_tray("FlapTray_1", -2.3, 0.0, 0.0, -3.2, 3.0, mats, width=1.6, depth_y=0.85)
    dk.add_flap_cutout_tray("FlapTray_2", 2.1, 0.0, 0.0, -3.2, 3.0, mats, width=1.6, depth_y=0.85)

    # Royal patchwork arena runner rug in the center court for El Rey Pinza
    dk.add_rug("Prop_RoyalRunner", -0.55, 1.95, -2.05, 2.25, y_base=0.002, mats=mats, rug_key="quilt_plaid", fringes=True)
    dk.add_rug("Prop_LeftRunner", -5.65, -2.65, 0.25, 2.15, y_base=0.002, mats=mats, rug_key="rug_woven", fringes=False)

    # Giant wooden thread spools as jumpable vertical platforms (height 0.65 m <= 0.70 m!)
    dk.add_thread_spool("Platform_Spool_L", -4.40, 0.0, -1.65, height=0.65, radius=0.82,
                        thread_mat=mats["fabric_coral"], mats=mats, add_col=True)
    dk.add_thread_spool("Platform_Spool_R", 4.85, 0.0, -1.60, height=0.65, radius=0.82,
                        thread_mat=mats["fabric_teal"], mats=mats, add_col=True)
    # Back center royal folded-towel / cushion throne step for boss framing
    dk.add_cushion("Platform_RoyalStep", (-0.45, 0.0, -2.85), (1.85, 0.62, -1.65), mats["fabric_plum"], mats, add_col=True)

    # Two articulated cozy lamps seated flush on the spool tops + switches on floor
    bulb_1 = dk.add_desk_lamp("Prop_Lamp_1", -4.45, 0.65, -1.75, mats, aim_dir_g=(1.0, 0.45), scale=0.82, shade_key="lamp_enamel_teal")
    bulb_2 = dk.add_desk_lamp("Prop_Lamp_2", 4.90, 0.65, -1.70, mats, aim_dir_g=(-1.0, 0.45), scale=0.82, shade_key="lamp_enamel_terra")
    lamp_sw_1 = (-3.65, 0.0, -0.75)
    lamp_sw_2 = (4.35, 0.0, -0.75)
    dk.add_lamp_switch("Prop_LampSwitch_1", *lamp_sw_1, mats)
    dk.add_lamp_switch("Prop_LampSwitch_2", *lamp_sw_2, mats)

    # Overflowing woven wicker laundry baskets flanking the corridor
    dk.add_laundry_basket("Prop_Basket_L", -5.20, 0.0, -2.35, mats, scale=0.88)
    dk.add_laundry_basket("Prop_Basket_R", 5.15, 0.0, -2.35, mats, scale=0.88)

    # Iconic festive sock bunting banner + fairy lights cleanly layered ABOVE the crest!
    dk.add_sock_bunting("Prop_SockBunting_Upper", -5.45, 5.45, 3.48, -2.78, sag=0.30, mats=mats, count=9)
    dk.add_star_fairy_lights("Prop_FairyLights", -5.65, 5.65, 3.92, -2.92, sag=0.22, mats=mats, count=9)

    # Giant scarf banner draped symmetrically framing the back crest below the sock bunting
    dk.add_draped_curtain("Prop_RoyalScarf_L", -0.65, 0.05, 0.85, 2.75, -3.14, mats["socks_striped"], pleats=3)
    dk.add_draped_curtain("Prop_RoyalScarf_R", 1.35, 2.05, 0.85, 2.75, -3.14, mats["socks_striped"], pleats=3)
    dk.add_framed_postcard("Prop_RoyalCrest", 0.70, 1.98, -3.19, 1.05, 1.00, mats["postcard_sun"], mats)

    # Scattered buttons/crayons craft touches
    dk.add_crayon("Prop_Crayon_1", -3.45, 0.0, 2.35, 0.44, mats["crayon_gold"], mats)
    dk.add_crayon("Prop_Crayon_2", 4.75, 0.0, 2.25, -0.52, mats["crayon_plum"], mats)

    exit_pos = (5.05, 0.0, -0.10)
    dk.add_exit_bookmark_mat("Prop_ExitMat", exit_pos[0], exit_pos[1], exit_pos[2], mats)

    cam_pos = (0.0, 6.4, 13.4)
    look_pos = (0.0, 1.25, -0.35)
    dk.add_anchor("Camera_Anchor", *cam_pos)
    dk.add_anchor("Camera_LookAt", *look_pos)
    dk.add_anchor("Spawn_P1", -4.75, 0.05, 1.20)
    dk.add_anchor("Spawn_P2", -3.65, 0.05, 1.20)
    dk.add_anchor("Lamp_Anchor_1", *lamp_sw_1)
    dk.add_anchor("Lamp_Anchor_2", *lamp_sw_2)
    dk.add_anchor("Lamp_Bulb_1", *bulb_1)
    dk.add_anchor("Lamp_Bulb_2", *bulb_2)
    dk.add_anchor("Flap_Anchor_1", -2.3, 0.0, 0.0)
    dk.add_anchor("Flap_Safe_Left_1", -2.95, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right_1", -0.05, 0.05, 0.0)
    dk.add_anchor("Flap_Anchor_2", 2.1, 0.0, 0.0)
    dk.add_anchor("Flap_Safe_Left_2", 1.45, 0.05, 0.0)
    dk.add_anchor("Flap_Safe_Right_2", 4.35, 0.05, 0.0)
    dk.add_anchor("Enemy_Spawn_1", -4.15, 0.05, 0.15)
    dk.add_anchor("Enemy_Spawn_2", 0.05, 0.05, 1.20)
    dk.add_anchor("Enemy_Spawn_3", 1.35, 0.05, -0.95)
    dk.add_anchor("Enemy_Spawn_4", 4.60, 0.05, 1.15)
    dk.add_anchor("Boss_Anchor", 0.70, 0.05, -0.15)
    dk.add_anchor("Exit_Bookmark_Anchor", exit_pos[0], 0.05, exit_pos[2])

    dk.setup_preview_and_render(
        "pasillo_calcetines",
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
