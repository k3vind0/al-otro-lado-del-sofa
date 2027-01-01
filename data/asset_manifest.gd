class_name AssetManifest
extends RefCounted

const HERO_KEYS: Array[String] = ["pinta", "clip", "borrador", "lupa"]

const HERO_TEXTURES: Dictionary = {
	"pinta": {
		"idle": "res://assets/art/heroes/pinta_idle.png",
		"walk": "res://assets/art/heroes/pinta_walk.png",
		"action": "res://assets/art/heroes/pinta_action.png",
		"plane": "res://assets/art/heroes/pinta_plane.png",
	},
	"clip": {
		"idle": "res://assets/art/heroes/clip_idle.png",
		"walk": "res://assets/art/heroes/clip_walk.png",
		"action": "res://assets/art/heroes/clip_action.png",
		"plane": "res://assets/art/heroes/clip_plane.png",
	},
	"borrador": {
		"idle": "res://assets/art/heroes/borrador_idle.png",
		"walk": "res://assets/art/heroes/borrador_walk.png",
		"action": "res://assets/art/heroes/borrador_action.png",
		"plane": "res://assets/art/heroes/borrador_plane.png",
	},
	"lupa": {
		"idle": "res://assets/art/heroes/lupa_idle.png",
		"walk": "res://assets/art/heroes/lupa_walk.png",
		"action": "res://assets/art/heroes/lupa_action.png",
		"plane": "res://assets/art/heroes/lupa_plane.png",
	},
}

const ENEMY_TEXTURES: Dictionary = {
	"pinza": {
		"shadow": "res://assets/art/enemies/pinza_shadow.png",
		"lit": "res://assets/art/enemies/pinza_lit.png",
		"calmed": "res://assets/art/enemies/pinza_calmed.png",
	},
	"pelusin": {
		"shadow": "res://assets/art/enemies/pelusin_shadow.png",
		"calmed": "res://assets/art/enemies/pelusin_calmed.png",
	},
	"nota": {
		"shadow": "res://assets/art/enemies/nota_shadow.png",
		"calmed": "res://assets/art/enemies/nota_calmed.png",
	},
	"tinta": {
		"shadow": "res://assets/art/enemies/tinta_shadow.png",
		"calmed": "res://assets/art/enemies/tinta_calmed.png",
	},
	"boton": {
		"shadow": "res://assets/art/enemies/boton_shadow.png",
		"calmed": "res://assets/art/enemies/boton_calmed.png",
	},
}

const BOSS_TEXTURES: Dictionary = {
	"rey_pinza": {
		"idle": "res://assets/art/bosses/rey_pinza_idle.png",
		"dizzy": "res://assets/art/bosses/rey_pinza_dizzy.png",
		"calmed": "res://assets/art/bosses/rey_pinza_calmed.png",
	},
	"abrigo": {
		"shadow": "res://assets/art/bosses/abrigo_shadow.png",
		"awakening": "res://assets/art/bosses/abrigo_awakening.png",
		"sweater": "res://assets/art/bosses/abrigo_sweater_revealed.png",
	},
}

const STORY_TEXTURES: Dictionary = {
	"title_cover": "res://assets/art/story/title_cover.png",
	"intro_1": "res://assets/art/story/intro_1_rain.png",
	"intro_2": "res://assets/art/story/intro_2_sketchbook.png",
	"intro_3": "res://assets/art/story/intro_3_coat_shadow.png",
	"postcard_1": "res://assets/art/story/postcard_1_mesita.png",
	"postcard_2": "res://assets/art/story/postcard_2_calcetines.png",
	"postcard_3": "res://assets/art/story/postcard_3_cojines.png",
	"postcard_4": "res://assets/art/story/postcard_4_ventana.png",
}

const UI_TEXTURES: Dictionary = {
	"sticker_sol": "res://assets/art/ui/sticker_sol.png",
	"sticker_estrella": "res://assets/art/ui/sticker_estrella.png",
	"fold_heart": "res://assets/art/ui/icon_fold_heart.png",
	"wax_seal": "res://assets/art/ui/icon_wax_seal.png",
	"lamp": "res://assets/art/ui/icon_lamp.png",
}

const DIORAMA_MODELS: Dictionary = {
	"hub": "res://assets/models/escritorio_hub.glb",
	"chapter_1": "res://assets/models/mesita_de_noche.glb",
	"chapter_2": "res://assets/models/pasillo_calcetines.glb",
	"chapter_3": "res://assets/models/fuerte_cojines.glb",
	"chapter_4": "res://assets/models/silla_ventana.glb",
}

const BGM_STREAMS: Dictionary = {
	&"hub": "res://assets/audio/bgm/bgm_hub.ogg",
	&"explore": "res://assets/audio/bgm/bgm_explore.ogg",
	&"boss": "res://assets/audio/bgm/bgm_boss.ogg",
	&"finale": "res://assets/audio/bgm/bgm_finale_warm.ogg",
}

const SFX_STREAMS: Dictionary = {
	&"jump": "res://assets/audio/sfx/sfx_jump.wav",
	&"land": "res://assets/audio/sfx/sfx_land.wav",
	&"attack": "res://assets/audio/sfx/sfx_attack.wav",
	&"lamp_on": "res://assets/audio/sfx/sfx_lamp_on.wav",
	&"lamp_off": "res://assets/audio/sfx/sfx_lamp_off.wav",
	&"flap_fold": "res://assets/audio/sfx/sfx_flap_fold.wav",
	&"sticker_pop": "res://assets/audio/sfx/sfx_sticker_pop.wav",
	&"bounce": "res://assets/audio/sfx/sfx_bounce.wav",
	&"pinta_trail": "res://assets/audio/sfx/sfx_pinta_trail.wav",
	&"clip_tether": "res://assets/audio/sfx/sfx_clip_tether.wav",
	&"borrador_roll": "res://assets/audio/sfx/sfx_borrador_roll.wav",
	&"lupa_beam": "res://assets/audio/sfx/sfx_lupa_beam.wav",
	&"enemy_stun": "res://assets/audio/sfx/sfx_enemy_stun.wav",
	&"enemy_calm": "res://assets/audio/sfx/sfx_enemy_calm.wav",
	&"player_hurt": "res://assets/audio/sfx/sfx_player_hurt.wav",
	&"paper_revive": "res://assets/audio/sfx/sfx_paper_revive.wav",
	&"page_turn": "res://assets/audio/sfx/sfx_page_turn.wav",
	&"victory_chime": "res://assets/audio/sfx/sfx_victory_chime.wav",
	&"dialogue_blip": "res://assets/audio/sfx/sfx_dialogue_blip.wav",
}

static var _tex_cache: Dictionary = {}


static func clear_cache() -> void:
	_tex_cache.clear()


static func has_file(res_path: String) -> bool:
	if ResourceLoader.exists(res_path):
		return true
	var abs_path := ProjectSettings.globalize_path(res_path)
	return FileAccess.file_exists(abs_path)


static func load_texture(res_path: String) -> Texture2D:
	if _tex_cache.has(res_path):
		return _tex_cache[res_path] as Texture2D
	if ResourceLoader.exists(res_path):
		var res := load(res_path)
		if res is Texture2D:
			_tex_cache[res_path] = res
			return res as Texture2D
	var abs_path := ProjectSettings.globalize_path(res_path)
	if FileAccess.file_exists(abs_path):
		var img := Image.load_from_file(abs_path)
		if img != null and not img.is_empty():
			var tex := ImageTexture.create_from_image(img)
			_tex_cache[res_path] = tex
			return tex
	return null


static func get_hero_frames(hero_key: String, pose: String, fallback_kind: StringName) -> Array[Texture2D]:
	var hero_dict: Dictionary = HERO_TEXTURES.get(hero_key, {})
	var path: String = str(hero_dict.get(pose, ""))
	var tex := load_texture(path) if not path.is_empty() else null
	if tex != null:
		return [tex]
	return CutoutSpriteFactory.get_frames(fallback_kind)


static func get_enemy_frames(enemy_key: String, pose: String, fallback_kind: StringName) -> Array[Texture2D]:
	var d: Dictionary = ENEMY_TEXTURES.get(enemy_key, {})
	var path: String = str(d.get(pose, ""))
	var tex := load_texture(path) if not path.is_empty() else null
	if tex != null:
		return [tex]
	return CutoutSpriteFactory.get_frames(fallback_kind)


static func get_boss_frames(boss_key: String, pose: String, fallback_kind: StringName) -> Array[Texture2D]:
	var d: Dictionary = BOSS_TEXTURES.get(boss_key, {})
	var path: String = str(d.get(pose, ""))
	var tex := load_texture(path) if not path.is_empty() else null
	if tex != null:
		return [tex]
	return CutoutSpriteFactory.get_frames(fallback_kind)


static func get_story_texture(story_key: String) -> Texture2D:
	var path: String = str(STORY_TEXTURES.get(story_key, ""))
	return load_texture(path) if not path.is_empty() else null


static func get_ui_texture(ui_key: String) -> Texture2D:
	var path: String = str(UI_TEXTURES.get(ui_key, ""))
	return load_texture(path) if not path.is_empty() else null


static func get_chapter_scene_path(chapter_num: int) -> String:
	match chapter_num:
		1:
			return "res://scenes/chapters/chapter_1_mesita.tscn"
		2:
			return "res://scenes/chapters/chapter_2_calcetines.tscn"
		3:
			return "res://scenes/chapters/chapter_3_cojines.tscn"
		4:
			return "res://scenes/chapters/chapter_4_ventana.tscn"
		_:
			return "res://scenes/chapters/chapter_1_mesita.tscn"


static func hero_name(char_idx: int) -> String:
	match char_idx:
		0:
			return UiStrings.CHAR_PINTA
		1:
			return UiStrings.CHAR_CLIP
		2:
			return UiStrings.CHAR_BORRADOR
		3:
			return UiStrings.CHAR_LUPA
		_:
			return UiStrings.CHAR_PINTA


static func hero_desc(char_idx: int) -> String:
	match char_idx:
		0:
			return UiStrings.HERO_DESC_PINTA
		1:
			return UiStrings.HERO_DESC_CLIP
		2:
			return UiStrings.HERO_DESC_BORRADOR
		3:
			return UiStrings.HERO_DESC_LUPA
		_:
			return UiStrings.HERO_DESC_PINTA


static func hero_key(char_idx: int) -> String:
	return HERO_KEYS[clampi(char_idx, 0, HERO_KEYS.size() - 1)]


static func missing_art_and_audio() -> Array[String]:
	var missing: Array[String] = []
	for h: String in HERO_TEXTURES.keys():
		var poses: Dictionary = HERO_TEXTURES[h]
		for p: String in poses.keys():
			var path: String = str(poses[p])
			if not has_file(path):
				missing.append(path)
	for e: String in ENEMY_TEXTURES.keys():
		var poses: Dictionary = ENEMY_TEXTURES[e]
		for p: String in poses.keys():
			var path: String = str(poses[p])
			if not has_file(path):
				missing.append(path)
	for b: String in BOSS_TEXTURES.keys():
		var poses: Dictionary = BOSS_TEXTURES[b]
		for p: String in poses.keys():
			var path: String = str(poses[p])
			if not has_file(path):
				missing.append(path)
	for k: String in STORY_TEXTURES.keys():
		var path: String = str(STORY_TEXTURES[k])
		if not has_file(path):
			missing.append(path)
	for k: String in UI_TEXTURES.keys():
		var path: String = str(UI_TEXTURES[k])
		if not has_file(path):
			missing.append(path)
	for k: String in DIORAMA_MODELS.keys():
		var path: String = str(DIORAMA_MODELS[k])
		if not has_file(path):
			missing.append(path)
	for k: Variant in BGM_STREAMS.keys():
		var path: String = str(BGM_STREAMS[k])
		if not has_file(path):
			missing.append(path)
	for k: Variant in SFX_STREAMS.keys():
		var path: String = str(SFX_STREAMS[k])
		if not has_file(path):
			missing.append(path)
	return missing
