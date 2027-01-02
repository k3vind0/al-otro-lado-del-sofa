class_name AssetManifest
extends RefCounted
## Central manifest of all v3 3D models, modular dungeon kits, codex pages, UI icons, and audio files.

const WORLD_GLBS: Array[String] = [
	"res://assets/models/worlds/lobby_refugio.glb",
	"res://assets/models/worlds/mod_room_start.glb",
	"res://assets/models/worlds/mod_room_combat_a.glb",
	"res://assets/models/worlds/mod_room_combat_b.glb",
	"res://assets/models/worlds/mod_room_special.glb",
	"res://assets/models/worlds/mod_room_corridor.glb",
	"res://assets/models/worlds/mod_room_boss.glb",
	"res://assets/models/worlds/mod_door_plug.glb",
]

const CHAR_GLBS: Array[String] = [
	"res://assets/models/chars/hero_nilo.glb",
	"res://assets/models/chars/hero_sera.glb",
	"res://assets/models/chars/hero_bram.glb",
	"res://assets/models/chars/npc_marek.glb",
	"res://assets/models/chars/npc_vela.glb",
	"res://assets/models/chars/npc_oraculo.glb",
	"res://assets/models/chars/npc_taro.glb",
	"res://assets/models/chars/mob_acechador.glb",
	"res://assets/models/chars/mob_escupidor.glb",
	"res://assets/models/chars/mob_golem.glb",
	"res://assets/models/chars/mob_tejedor.glb",
	"res://assets/models/chars/mob_escarabajo.glb",
	"res://assets/models/chars/boss_hombre_vacio.glb",
]

const WEAPON_GLBS: Array[String] = [
	"res://assets/models/weapons/wpn_pistola_chispa.glb",
	"res://assets/models/weapons/wpn_escopeta_cobre.glb",
	"res://assets/models/weapons/wpn_rifle_runico.glb",
	"res://assets/models/weapons/wpn_baculo_brasas.glb",
	"res://assets/models/weapons/wpn_ballesta_doble.glb",
	"res://assets/models/weapons/wpn_canon_eco.glb",
	"res://assets/models/weapons/wpn_lanza_rayo.glb",
	"res://assets/models/weapons/wpn_grimorio_eco.glb",
	"res://assets/models/weapons/wpn_revolver_vacio.glb",
]

const PROP_GLBS: Array[String] = [
	"res://assets/models/props/prop_cofre.glb",
	"res://assets/models/props/prop_moneda.glb",
	"res://assets/models/props/prop_portal.glb",
	"res://assets/models/props/prop_maniqui.glb",
	"res://assets/models/props/prop_portcullis.glb",
	"res://assets/models/props/prop_barril_brasa.glb",
	"res://assets/models/props/prop_caja_madera.glb",
	"res://assets/models/props/prop_resonador_cristal.glb",
	"res://assets/models/props/prop_estatua_eco.glb",
	"res://assets/models/props/prop_mesa_mercader.glb",
	"res://assets/models/props/prop_plataforma_ruina.glb",
	"res://assets/models/props/prop_detalles_suelo.glb",
]

const CODEX_PNGS: Array[String] = [
	"res://assets/codex/page_1_fractura.png",
	"res://assets/codex/page_2_reinos.png",
	"res://assets/codex/page_3_hombre_vacio.png",
	"res://assets/codex/page_4_errantes.png",
	"res://assets/codex/page_5_pacto.png",
]

const UI_PNGS: Array[String] = [
	"res://assets/ui/portrait_nilo.png",
	"res://assets/ui/portrait_sera.png",
	"res://assets/ui/portrait_bram.png",
	"res://assets/ui/ult_nilo.png",
	"res://assets/ui/ult_sera.png",
	"res://assets/ui/ult_bram.png",
	"res://assets/ui/wpn_pistola_chispa.png",
	"res://assets/ui/wpn_escopeta_cobre.png",
	"res://assets/ui/wpn_rifle_runico.png",
	"res://assets/ui/wpn_baculo_brasas.png",
	"res://assets/ui/wpn_ballesta_doble.png",
	"res://assets/ui/wpn_canon_eco.png",
	"res://assets/ui/wpn_lanza_rayo.png",
	"res://assets/ui/wpn_grimorio_eco.png",
	"res://assets/ui/wpn_revolver_vacio.png",
	"res://assets/ui/relic_eco_dividido.png",
	"res://assets/ui/relic_brasa.png",
	"res://assets/ui/relic_rebote.png",
	"res://assets/ui/relic_paso_fantasma.png",
	"res://assets/ui/relic_sifon.png",
	"res://assets/ui/relic_sobrecarga.png",
	"res://assets/ui/relic_salto_sismico.png",
	"res://assets/ui/relic_oro.png",
	"res://assets/ui/icon_hp.png",
	"res://assets/ui/icon_shield.png",
	"res://assets/ui/icon_coin.png",
	"res://assets/ui/icon_shard.png",
]

const BGM_OGGS: Array[String] = [
	"res://assets/audio/bgm/bgm_menu_codex.ogg",
	"res://assets/audio/bgm/bgm_lobby_forge.ogg",
	"res://assets/audio/bgm/bgm_dungeon_combat.ogg",
	"res://assets/audio/bgm/bgm_boss_hombre_vacio.ogg",
]

const SFX_WAVS: Array[String] = [
	"res://assets/audio/sfx/sfx_pistola.wav",
	"res://assets/audio/sfx/sfx_escopeta.wav",
	"res://assets/audio/sfx/sfx_rifle.wav",
	"res://assets/audio/sfx/sfx_baculo.wav",
	"res://assets/audio/sfx/sfx_ballesta.wav",
	"res://assets/audio/sfx/sfx_canon.wav",
	"res://assets/audio/sfx/sfx_lanza_rayo.wav",
	"res://assets/audio/sfx/sfx_grimorio_eco.wav",
	"res://assets/audio/sfx/sfx_revolver_vacio.wav",
	"res://assets/audio/sfx/sfx_dodge.wav",
	"res://assets/audio/sfx/sfx_jump.wav",
	"res://assets/audio/sfx/sfx_land.wav",
	"res://assets/audio/sfx/sfx_seismic_land.wav",
	"res://assets/audio/sfx/sfx_shield_hit.wav",
	"res://assets/audio/sfx/sfx_shield_break.wav",
	"res://assets/audio/sfx/sfx_shield_regen.wav",
	"res://assets/audio/sfx/sfx_hp_hit.wav",
	"res://assets/audio/sfx/sfx_player_death.wav",
	"res://assets/audio/sfx/sfx_coin.wav",
	"res://assets/audio/sfx/sfx_chest_open.wav",
	"res://assets/audio/sfx/sfx_upgrade.wav",
	"res://assets/audio/sfx/sfx_relic_pick.wav",
	"res://assets/audio/sfx/sfx_statue_blessing.wav",
	"res://assets/audio/sfx/sfx_barrel_explode.wav",
	"res://assets/audio/sfx/sfx_crate_break.wav",
	"res://assets/audio/sfx/sfx_crystal_chain.wav",
	"res://assets/audio/sfx/sfx_ult_nilo.wav",
	"res://assets/audio/sfx/sfx_ult_sera.wav",
	"res://assets/audio/sfx/sfx_ult_bram.wav",
	"res://assets/audio/sfx/sfx_enemy_hit.wav",
	"res://assets/audio/sfx/sfx_enemy_death.wav",
	"res://assets/audio/sfx/sfx_boss_roar.wav",
	"res://assets/audio/sfx/sfx_boss_slam.wav",
	"res://assets/audio/sfx/sfx_book_page.wav",
	"res://assets/audio/sfx/sfx_door_seal.wav",
	"res://assets/audio/sfx/sfx_door_open.wav",
]


static func all_paths() -> Array[String]:
	var result: Array[String] = []
	result.append_array(WORLD_GLBS)
	result.append_array(CHAR_GLBS)
	result.append_array(WEAPON_GLBS)
	result.append_array(PROP_GLBS)
	result.append_array(CODEX_PNGS)
	result.append_array(UI_PNGS)
	result.append_array(BGM_OGGS)
	result.append_array(SFX_WAVS)
	return result


static func _asset_exists(path: String) -> bool:
	return ResourceLoader.exists(path) or FileAccess.file_exists(path)


static func missing_assets() -> Array[String]:
	var missing: Array[String] = []
	for path: String in all_paths():
		if not _asset_exists(path):
			missing.append(path)
	return missing


static func missing_assets_by_category() -> Dictionary[String, Array]:
	var cats: Dictionary[String, Array] = {
		"worlds": _missing_in_list(WORLD_GLBS),
		"chars": _missing_in_list(CHAR_GLBS),
		"weapons": _missing_in_list(WEAPON_GLBS),
		"props": _missing_in_list(PROP_GLBS),
		"codex": _missing_in_list(CODEX_PNGS),
		"ui": _missing_in_list(UI_PNGS),
		"bgm": _missing_in_list(BGM_OGGS),
		"sfx": _missing_in_list(SFX_WAVS),
	}
	return cats


static func _missing_in_list(list: Array[String]) -> Array[String]:
	var out: Array[String] = []
	for p: String in list:
		if not _asset_exists(p):
			out.append(p)
	return out


static func load_texture_safe(path: String) -> Texture2D:
	if path.is_empty() or not ResourceLoader.exists(path):
		return null
	var res: Resource = ResourceLoader.load(path)
	return res as Texture2D


static func load_glb_scene(path: String, fallback_kind: String = "box", fallback_color: Color = Color(0.55, 0.50, 0.45)) -> Node3D:
	if not path.is_empty() and ResourceLoader.exists(path):
		var res: Resource = ResourceLoader.load(path)
		if res is PackedScene:
			var inst: Node = (res as PackedScene).instantiate()
			if inst is Node3D:
				return inst as Node3D
	return _build_fallback_mesh(fallback_kind, fallback_color)


static func _build_fallback_mesh(kind: String, color: Color) -> Node3D:
	var root := Node3D.new()
	root.name = "Fallback_" + kind
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mat.roughness = 0.65
	mat.metallic = 0.15

	match kind:
		"human", "npc", "enemy":
			var body := MeshInstance3D.new()
			body.name = "Body"
			var bm := CapsuleMesh.new()
			bm.radius = 0.24
			bm.height = 0.72
			body.mesh = bm
			body.material_override = mat
			body.position = Vector3(0.0, 0.60, 0.0)
			root.add_child(body)

			var head := MeshInstance3D.new()
			head.name = "Head"
			var hm := SphereMesh.new()
			hm.radius = 0.18
			head.mesh = hm
			head.material_override = mat
			head.position = Vector3(0.0, 1.06, 0.0)
			root.add_child(head)

			var arm_l := Node3D.new()
			arm_l.name = "ArmL"
			arm_l.position = Vector3(-0.30, 0.78, 0.0)
			root.add_child(arm_l)

			var arm_r := Node3D.new()
			arm_r.name = "ArmR"
			arm_r.position = Vector3(0.30, 0.78, 0.0)
			root.add_child(arm_r)

			var mount := Node3D.new()
			mount.name = "WeaponMount"
			mount.position = Vector3(0.0, -0.10, -0.22)
			arm_r.add_child(mount)

			var leg_l := Node3D.new()
			leg_l.name = "LegL"
			leg_l.position = Vector3(-0.12, 0.28, 0.0)
			root.add_child(leg_l)

			var leg_r := Node3D.new()
			leg_r.name = "LegR"
			leg_r.position = Vector3(0.12, 0.28, 0.0)
			root.add_child(leg_r)
		"boss":
			var torso := MeshInstance3D.new()
			torso.name = "Body"
			var cm := CylinderMesh.new()
			cm.top_radius = 0.45
			cm.bottom_radius = 0.72
			cm.height = 2.4
			torso.mesh = cm
			torso.material_override = mat
			torso.position = Vector3(0.0, 1.5, 0.0)
			root.add_child(torso)

			var bhead := MeshInstance3D.new()
			bhead.name = "Head"
			var bhm := SphereMesh.new()
			bhm.radius = 0.34
			bhead.mesh = bhm
			bhead.material_override = mat
			bhead.position = Vector3(0.0, 2.95, 0.0)
			root.add_child(bhead)
		"weapon":
			var bar := MeshInstance3D.new()
			bar.name = "Barrel"
			var bxm := BoxMesh.new()
			bxm.size = Vector3(0.08, 0.12, 0.50)
			bar.mesh = bxm
			bar.material_override = mat
			bar.position = Vector3(0.0, 0.0, -0.20)
			root.add_child(bar)
		"chest":
			var base := MeshInstance3D.new()
			base.name = "Base"
			var bm2 := BoxMesh.new()
			bm2.size = Vector3(1.1, 0.55, 0.75)
			base.mesh = bm2
			base.material_override = mat
			base.position = Vector3(0.0, 0.28, 0.0)
			root.add_child(base)

			var lid := MeshInstance3D.new()
			lid.name = "Lid"
			var lm := BoxMesh.new()
			lm.size = Vector3(1.12, 0.26, 0.78)
			lid.mesh = lm
			lid.material_override = mat
			lid.position = Vector3(0.0, 0.56, -0.35)
			root.add_child(lid)
		"barrel":
			var br := MeshInstance3D.new()
			var bcm := CylinderMesh.new()
			bcm.top_radius = 0.42
			bcm.bottom_radius = 0.42
			bcm.height = 1.05
			br.mesh = bcm
			br.material_override = mat
			br.position = Vector3(0.0, 0.52, 0.0)
			root.add_child(br)
		"crate":
			var cr := MeshInstance3D.new()
			var cx := BoxMesh.new()
			cx.size = Vector3(0.95, 0.95, 0.95)
			cr.mesh = cx
			cr.material_override = mat
			cr.position = Vector3(0.0, 0.48, 0.0)
			root.add_child(cr)
		"crystal":
			var cp := MeshInstance3D.new()
			var pm := CylinderMesh.new()
			pm.top_radius = 0.10
			pm.bottom_radius = 0.36
			pm.height = 1.5
			cp.mesh = pm
			cp.material_override = mat
			cp.position = Vector3(0.0, 0.75, 0.0)
			root.add_child(cp)
		"statue":
			var st := MeshInstance3D.new()
			var sm := CylinderMesh.new()
			sm.top_radius = 0.35
			sm.bottom_radius = 0.68
			sm.height = 2.1
			st.mesh = sm
			st.material_override = mat
			st.position = Vector3(0.0, 1.05, 0.0)
			root.add_child(st)
		"coin":
			var coin := MeshInstance3D.new()
			var cym := CylinderMesh.new()
			cym.top_radius = 0.20
			cym.bottom_radius = 0.20
			cym.height = 0.06
			coin.mesh = cym
			coin.material_override = mat
			coin.rotation_degrees = Vector3(90.0, 0.0, 0.0)
			root.add_child(coin)
		"portal":
			var arch := MeshInstance3D.new()
			var am := TorusMesh.new()
			am.inner_radius = 1.2
			am.outer_radius = 1.6
			arch.mesh = am
			arch.material_override = mat
			arch.rotation_degrees = Vector3(90.0, 0.0, 0.0)
			arch.position = Vector3(0.0, 1.8, 0.0)
			root.add_child(arch)
		_:
			var box := MeshInstance3D.new()
			var bx := BoxMesh.new()
			bx.size = Vector3(0.7, 0.7, 0.7)
			box.mesh = bx
			box.material_override = mat
			box.position = Vector3(0.0, 0.35, 0.0)
			root.add_child(box)

	return root
