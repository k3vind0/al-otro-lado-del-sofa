class_name FloorGenerator
extends RefCounted
## Pure, deterministic-seedable procedural floor graph generator for Chapter 1
## sub-chapters (1-1 -> 1-2 -> 1-3 -> 1-4 -> 1-5 Boss).
##
## Grid coordinate contract (Godot Y-up, North = -Z):
##   "N": Vector2i(0, -1) -> world (0, 0, -30)
##   "S": Vector2i(0,  1) -> world (0, 0, +30)
##   "E": Vector2i(1,  0) -> world (+30, 0, 0)
##   "W": Vector2i(-1, 0) -> world (-30, 0, 0)

const ROOM_PITCH: float = 30.0
const ROOM_SIZE: float = 24.0
const CORRIDOR_LENGTH: float = 6.0
const DOOR_WIDTH: float = 4.8

const DIR_ORDER: Array[String] = ["N", "S", "E", "W"]

const DIR_TO_GRID: Dictionary = {
	"N": Vector2i(0, -1),
	"S": Vector2i(0, 1),
	"E": Vector2i(1, 0),
	"W": Vector2i(-1, 0),
}

const OPPOSITE_DIR: Dictionary = {
	"N": "S",
	"S": "N",
	"E": "W",
	"W": "E",
}

const NPC_ROTATION: Array[String] = ["vela", "taro", "oraculo", "estatua", "marek"]

const ROOM_MOD_PATHS: Dictionary = {
	"start": "res://assets/models/worlds/mod_room_start.glb",
	"combat_a": "res://assets/models/worlds/mod_room_combat_a.glb",
	"combat_b": "res://assets/models/worlds/mod_room_combat_b.glb",
	"special": "res://assets/models/worlds/mod_room_special.glb",
	"boss": "res://assets/models/worlds/mod_room_boss.glb",
	"corridor": "res://assets/models/worlds/mod_room_corridor.glb",
	"door_plug": "res://assets/models/worlds/mod_door_plug.glb",
}

const SUBCHAPTER_CONFIGS: Dictionary = {
	1: {
		"combat_count": 3,
		"difficulty": 1.00,
		"elite_chance": 0.00,
		"waves_base": 2,
		"waves_extra_last": 0,
		"chest_cost": 15,
	},
	2: {
		"combat_count": 3,
		"difficulty": 1.18,
		"elite_chance": 0.12,
		"waves_base": 2,
		"waves_extra_last": 0,
		"chest_cost": 20,
	},
	3: {
		"combat_count": 4,
		"difficulty": 1.35,
		"elite_chance": 0.35,
		"waves_base": 2,
		"waves_extra_last": 1,
		"chest_cost": 25,
	},
	4: {
		"combat_count": 4,
		"difficulty": 1.55,
		"elite_chance": 0.55,
		"waves_base": 2,
		"waves_extra_last": 1,
		"chest_cost": 30,
	},
}

const COMBAT_TITLES_A: Array[String] = [
	"Sala de las Antorchas",
	"Nave de Columnas Húmedas",
	"Bóveda del Eco",
	"Claustro de Hierro",
]

const COMBAT_TITLES_B: Array[String] = [
	"Gruta de Cristales",
	"Galería Bioluminiscente",
	"Caverna de Resonancia",
	"Veta del Abismo",
]

const NPC_TITLES: Dictionary = {
	"marek": "Fragua de Marek",
	"vela": "Vigilia de Vela",
	"oraculo": "Altar del Oráculo",
	"taro": "Puesto de Taro",
	"estatua": "Estatua Antigua",
}


static func generate_floor(sub_chapter: int, seed_val: int) -> Dictionary:
	var sub: int = clampi(sub_chapter, 1, 5)
	var rng := RandomNumberGenerator.new()
	# Mix sub_chapter and seed deterministically so same run seed yields distinct floors.
	var floor_seed: int = posmod(seed_val, 1000000) * 73 + sub * 1009 + 17
	rng.seed = floor_seed

	if sub == 5:
		return _build_boss_floor(sub, seed_val, floor_seed, rng)
	return _build_procedural_floor(sub, seed_val, floor_seed, rng)


static func _build_boss_floor(sub: int, seed_val: int, floor_seed: int, rng: RandomNumberGenerator) -> Dictionary:
	var rooms: Array[Dictionary] = []
	var grid_map: Dictionary = {}
	var room_by_id: Dictionary = {}

	var start_room: Dictionary = _make_room_dict(
		"R0", 0, "START", Vector2i(0, 0), "start",
		"Campamento antes del Abismo", sub, 1.0, 0, 0.0, 0, false, "marek",
		true, rng.randi()
	)
	start_room["visited"] = true
	start_room["cleared"] = true
	start_room["bfs_depth"] = 0
	start_room["is_branch"] = false
	rooms.append(start_room)
	grid_map[Vector2i(0, 0)] = "R0"
	room_by_id["R0"] = start_room

	var boss_room: Dictionary = _make_room_dict(
		"R1", 1, "BOSS", Vector2i(0, -1), "boss",
		"Santuario del Hombre Vacío", sub, 1.65, 1, 0.0, 0, false, "",
		false, rng.randi()
	)
	boss_room["visited"] = false
	boss_room["cleared"] = false
	boss_room["bfs_depth"] = 1
	boss_room["is_branch"] = false
	rooms.append(boss_room)
	grid_map[Vector2i(0, -1)] = "R1"
	room_by_id["R1"] = boss_room

	_connect_rooms(start_room, boss_room, "N")
	var bfs_distances: Dictionary = _compute_bfs_distances(room_by_id, "R0")
	var corridors: Array[Dictionary] = _build_corridors(rooms, room_by_id)
	_finalize_room_directions(rooms, bfs_distances)

	return {
		"chapter": 1,
		"sub_chapter": sub,
		"seed": seed_val,
		"floor_seed": floor_seed,
		"floor_label": "CAPÍTULO I · 1-%d" % sub,
		"room_pitch": ROOM_PITCH,
		"room_size": ROOM_SIZE,
		"corridor_length": CORRIDOR_LENGTH,
		"start_id": "R0",
		"end_id": "R1",
		"is_boss_floor": true,
		"npc_kind": "marek",
		"rooms": rooms,
		"corridors": corridors,
		"grid_map": grid_map,
		"room_by_id": room_by_id,
		"bfs_distances": bfs_distances,
	}


static func _build_procedural_floor(sub: int, seed_val: int, floor_seed: int, rng: RandomNumberGenerator) -> Dictionary:
	var cfg: Dictionary = SUBCHAPTER_CONFIGS.get(sub, SUBCHAPTER_CONFIGS[1]) as Dictionary
	var combat_count: int = int(cfg["combat_count"])
	var base_diff: float = float(cfg["difficulty"])
	var elite_chance: float = float(cfg["elite_chance"])
	var waves_base: int = int(cfg["waves_base"])
	var waves_extra_last: int = int(cfg["waves_extra_last"])
	var chest_cost: int = int(cfg["chest_cost"])

	# Rotate across all 5 NPCs cleanly (gcd(2,5)=1 guarantees 4 distinct NPCs across 1-1..1-4
	# whether seed_val stays fixed or increments by 1 per sub-chapter).
	var npc_idx: int = posmod(seed_val + sub - 1, NPC_ROTATION.size())
	var npc_kind: String = NPC_ROTATION[npc_idx]

	var rooms: Array[Dictionary] = []
	var grid_map: Dictionary = {}
	var room_by_id: Dictionary = {}

	# 1. Place START at origin.
	var start_room: Dictionary = _make_room_dict(
		"R0", 0, "START", Vector2i(0, 0), "start",
		"Entrada del Descenso", sub, base_diff, 0, 0.0, 0, false, "",
		false, rng.randi()
	)
	start_room["visited"] = true
	start_room["cleared"] = true
	rooms.append(start_room)
	grid_map[Vector2i(0, 0)] = "R0"
	room_by_id["R0"] = start_room

	# 2. Grow main spine of COMBAT rooms as a connected spanning tree.
	var next_index: int = 1
	var combat_ids: Array[String] = []
	var current_parent: Dictionary = start_room

	for i in range(combat_count):
		var chosen_parent: Dictionary = current_parent
		var chosen_dir: String = ""

		if i == 0:
			# Strongly favor walking North out of START for immediate sightline clarity.
			var first_dirs: Array[String] = ["N", "E", "W"]
			if rng.randf() < 0.65:
				chosen_dir = "N"
			else:
				chosen_dir = first_dirs[rng.randi_range(0, first_dirs.size() - 1)]
		else:
			# Occasionally branch the combat tree from an earlier combat room for Soul Knight layouts.
			var open_candidates: Array[Dictionary] = []
			if _get_free_dirs(current_parent["grid"] as Vector2i, grid_map).size() > 0:
				open_candidates.append(current_parent)
			var use_alt_branch: bool = (i >= 2 and rng.randf() < 0.35)
			if use_alt_branch or open_candidates.is_empty():
				var pool: Array[Dictionary] = []
				for cid: String in combat_ids:
					var cr: Dictionary = room_by_id[cid] as Dictionary
					if _get_free_dirs(cr["grid"] as Vector2i, grid_map).size() > 0:
						pool.append(cr)
				if not pool.is_empty():
					chosen_parent = pool[rng.randi_range(0, pool.size() - 1)]
				elif _get_free_dirs(Vector2i(0, 0), grid_map).size() > 0:
					chosen_parent = start_room

			var free_dirs: Array[String] = _get_free_dirs(chosen_parent["grid"] as Vector2i, grid_map)
			chosen_dir = _pick_weighted_dir(free_dirs, chosen_parent["grid"] as Vector2i, rng)

		var target_grid: Vector2i = (chosen_parent["grid"] as Vector2i) + (DIR_TO_GRID[chosen_dir] as Vector2i)
		var rid: String = "R%d" % next_index
		next_index += 1

		var glb_kind: String = "combat_a" if (i % 2 == 0) else "combat_b"
		if rng.randf() < 0.25 and i > 0:
			glb_kind = "combat_b" if glb_kind == "combat_a" else "combat_a"

		var title_pool: Array[String] = COMBAT_TITLES_A if glb_kind == "combat_a" else COMBAT_TITLES_B
		var room_title: String = title_pool[posmod(i + floor_seed, title_pool.size())]
		var room_waves: int = waves_base + (waves_extra_last if i >= combat_count - 2 else 0)
		if sub == 4 and i == combat_count - 1:
			room_waves = 3
		var room_diff: float = base_diff + float(i) * 0.08
		var room_elite: float = elite_chance if i > 0 or sub >= 3 else elite_chance * 0.5

		var c_room: Dictionary = _make_room_dict(
			rid, next_index - 1, "COMBAT", target_grid, glb_kind,
			room_title, sub, room_diff, room_waves, room_elite,
			chest_cost if (i == combat_count - 1) else 0, false, "", false, rng.randi()
		)
		rooms.append(c_room)
		grid_map[target_grid] = rid
		room_by_id[rid] = c_room
		_connect_rooms(chosen_parent, c_room, chosen_dir)
		combat_ids.append(rid)
		current_parent = c_room

	# 3. Compute BFS depths and place PORTAL as a strict max-BFS leaf room.
	var bfs_pre: Dictionary = _compute_bfs_distances(room_by_id, "R0")
	var portal_parent: Dictionary = _pick_farthest_with_free_dir(combat_ids, room_by_id, grid_map, bfs_pre, rng)
	var portal_free: Array[String] = _get_free_dirs(portal_parent["grid"] as Vector2i, grid_map)
	var portal_dir: String = _pick_weighted_dir(portal_free, portal_parent["grid"] as Vector2i, rng)
	var portal_grid: Vector2i = (portal_parent["grid"] as Vector2i) + (DIR_TO_GRID[portal_dir] as Vector2i)
	var portal_id: String = "R%d" % next_index
	next_index += 1
	var portal_title: String = "Umbral hacia 1-%d" % (sub + 1)
	var portal_room: Dictionary = _make_room_dict(
		portal_id, next_index - 1, "PORTAL", portal_grid, "special",
		portal_title, sub, base_diff, 0, 0.0, 0, false, "", false, rng.randi()
	)
	portal_room["cleared"] = true
	rooms.append(portal_room)
	grid_map[portal_grid] = portal_id
	room_by_id[portal_id] = portal_room
	_connect_rooms(portal_parent, portal_room, portal_dir)

	var bfs_with_portal: Dictionary = _compute_bfs_distances(room_by_id, "R0")
	var portal_depth: int = int(bfs_with_portal.get(portal_id, 1))

	# 4. Place TREASURE vault & NPC sanctuary on clean side branches with depth <= portal_depth - 1
	#    (so PORTAL always remains the farthest or uniquely farthest room from START).
	var used_parents: Array[String] = []
	var branch_specs: Array[Dictionary] = [
		{
			"type": "TREASURE",
			"title": "Cámara del Tesoro",
			"npc_kind": "",
			"chest_cost": chest_cost,
			"chest_rare": sub >= 2,
		},
		{
			"type": "NPC",
			"title": String(NPC_TITLES.get(npc_kind, "Santuario Errante")),
			"npc_kind": npc_kind,
			"chest_cost": 0,
			"chest_rare": false,
		},
	]

	for bspec: Dictionary in branch_specs:
		var b_parent: Dictionary = _pick_branch_parent(
			rooms, room_by_id, grid_map, bfs_with_portal, portal_depth, used_parents, rng
		)
		var b_free: Array[String] = _get_free_dirs(b_parent["grid"] as Vector2i, grid_map)
		if b_free.is_empty():
			# Emergency fallback: allow any non-PORTAL room with an empty adjacent cell.
			var any_parents: Array[String] = ["R0"]
			any_parents.append_array(combat_ids)
			b_parent = _pick_branch_parent_any(any_parents, room_by_id, grid_map, rng)
			b_free = _get_free_dirs(b_parent["grid"] as Vector2i, grid_map)
		if b_free.is_empty():
			continue

		var b_dir: String = b_free[rng.randi_range(0, b_free.size() - 1)]
		var b_grid: Vector2i = (b_parent["grid"] as Vector2i) + (DIR_TO_GRID[b_dir] as Vector2i)
		var b_id: String = "R%d" % next_index
		next_index += 1
		var b_room: Dictionary = _make_room_dict(
			b_id, next_index - 1, String(bspec["type"]), b_grid, "special",
			String(bspec["title"]), sub, base_diff, 0, 0.0,
			int(bspec["chest_cost"]), bool(bspec["chest_rare"]), String(bspec["npc_kind"]),
			false, rng.randi()
		)
		b_room["cleared"] = true
		b_room["is_branch"] = true
		rooms.append(b_room)
		grid_map[b_grid] = b_id
		room_by_id[b_id] = b_room
		_connect_rooms(b_parent, b_room, b_dir)
		used_parents.append(String(b_parent["id"]))

	var bfs_distances: Dictionary = _compute_bfs_distances(room_by_id, "R0")
	var corridors: Array[Dictionary] = _build_corridors(rooms, room_by_id)
	_finalize_room_directions(rooms, bfs_distances)

	return {
		"chapter": 1,
		"sub_chapter": sub,
		"seed": seed_val,
		"floor_seed": floor_seed,
		"floor_label": "CAPÍTULO I · 1-%d" % sub,
		"room_pitch": ROOM_PITCH,
		"room_size": ROOM_SIZE,
		"corridor_length": CORRIDOR_LENGTH,
		"start_id": "R0",
		"end_id": portal_id,
		"is_boss_floor": false,
		"npc_kind": npc_kind,
		"rooms": rooms,
		"corridors": corridors,
		"grid_map": grid_map,
		"room_by_id": room_by_id,
		"bfs_distances": bfs_distances,
	}


static func validate_floor(floor_data: Dictionary) -> Array[String]:
	var errors: Array[String] = []
	var rooms: Array = floor_data.get("rooms", []) as Array
	var room_by_id: Dictionary = floor_data.get("room_by_id", {}) as Dictionary
	var start_id: String = String(floor_data.get("start_id", ""))
	var end_id: String = String(floor_data.get("end_id", ""))
	var sub: int = int(floor_data.get("sub_chapter", 1))
	var is_boss: bool = bool(floor_data.get("is_boss_floor", false))

	if rooms.is_empty():
		errors.append("Floor has zero rooms.")
		return errors
	if not room_by_id.has(start_id):
		errors.append("Missing start room '%s'." % start_id)
		return errors
	if not room_by_id.has(end_id):
		errors.append("Missing end room '%s'." % end_id)
		return errors

	# Check overlaps and bidirectional symmetry.
	var seen_grids: Dictionary = {}
	var type_counts: Dictionary = {}
	for r_var in rooms:
		var r: Dictionary = r_var as Dictionary
		var rid: String = String(r.get("id", ""))
		var g: Vector2i = r.get("grid", Vector2i.ZERO) as Vector2i
		if seen_grids.has(g):
			errors.append("Grid overlap at %s between %s and %s." % [str(g), String(seen_grids[g]), rid])
		else:
			seen_grids[g] = rid

		var rtype: String = String(r.get("type", ""))
		type_counts[rtype] = int(type_counts.get(rtype, 0)) + 1

		var neigh: Dictionary = r.get("neighbors", {}) as Dictionary
		for d_key in neigh.keys():
			var d: String = String(d_key)
			var other_id: String = String(neigh[d])
			if not room_by_id.has(other_id):
				errors.append("Room %s links %s to missing room %s." % [rid, d, other_id])
				continue
			var other: Dictionary = room_by_id[other_id] as Dictionary
			var opp: String = String(OPPOSITE_DIR.get(d, ""))
			var other_neigh: Dictionary = other.get("neighbors", {}) as Dictionary
			if String(other_neigh.get(opp, "")) != rid:
				errors.append("Asymmetric edge %s --%s--> %s." % [rid, d, other_id])
			var expected_grid: Vector2i = g + (DIR_TO_GRID[d] as Vector2i)
			if (other.get("grid", Vector2i.ZERO) as Vector2i) != expected_grid:
				errors.append("Non-adjacent edge %s (%s) --%s--> %s (%s)." % [rid, str(g), d, other_id, str(other.get("grid"))])

	# Connectivity + max BFS check.
	var bfs: Dictionary = _compute_bfs_distances(room_by_id, start_id)
	if bfs.size() != rooms.size():
		errors.append("Disconnected floor: reachable %d/%d rooms." % [bfs.size(), rooms.size()])

	var max_dist: int = 0
	for k in bfs.keys():
		max_dist = maxi(max_dist, int(bfs[k]))
	var end_dist: int = int(bfs.get(end_id, -1))
	if end_dist != max_dist:
		errors.append("End room %s is at depth %d but max BFS depth is %d." % [end_id, end_dist, max_dist])

	# Sub-chapter composition invariants.
	if int(type_counts.get("START", 0)) != 1:
		errors.append("Expected 1 START room, got %d." % int(type_counts.get("START", 0)))
	if is_boss or sub == 5:
		if int(type_counts.get("BOSS", 0)) != 1:
			errors.append("Boss floor 1-5 must have 1 BOSS room.")
		if rooms.size() != 2:
			errors.append("Boss floor 1-5 expected 2 rooms, got %d." % rooms.size())
	else:
		var combat_n: int = int(type_counts.get("COMBAT", 0))
		if combat_n < 3 or combat_n > 4:
			errors.append("Sub-chapter 1-%d expected 3..4 COMBAT rooms, got %d." % [sub, combat_n])
		if int(type_counts.get("TREASURE", 0)) != 1:
			errors.append("Sub-chapter 1-%d expected 1 TREASURE room." % sub)
		if int(type_counts.get("NPC", 0)) != 1:
			errors.append("Sub-chapter 1-%d expected 1 NPC room." % sub)
		if int(type_counts.get("PORTAL", 0)) != 1:
			errors.append("Sub-chapter 1-%d expected 1 PORTAL room." % sub)

	var corridors: Array = floor_data.get("corridors", []) as Array
	if corridors.size() != rooms.size() - 1:
		errors.append("Expected spanning tree corridor count %d, got %d." % [rooms.size() - 1, corridors.size()])

	return errors


static func grid_to_world(grid: Vector2i) -> Vector3:
	return Vector3(float(grid.x) * ROOM_PITCH, 0.0, float(grid.y) * ROOM_PITCH)


static func _make_room_dict(
	id: String,
	idx: int,
	room_type: String,
	grid: Vector2i,
	glb_kind: String,
	title: String,
	sub_chapter: int,
	difficulty: float,
	waves: int,
	elite_chance: float,
	chest_cost: int,
	chest_rare: bool,
	npc_kind: String,
	has_free_supply_chest: bool,
	room_seed: int
) -> Dictionary:
	var icon_name: String = room_type.to_lower()
	return {
		"id": id,
		"index": idx,
		"type": room_type,
		"grid": grid,
		"world_pos": grid_to_world(grid),
		"open_dirs": [] as Array[String],
		"neighbors": {},
		"bfs_depth": 0,
		"is_branch": false,
		"sub_chapter": sub_chapter,
		"glb_kind": glb_kind,
		"glb_path": String(ROOM_MOD_PATHS.get(glb_kind, ROOM_MOD_PATHS["combat_a"])),
		"title": title,
		"npc_kind": npc_kind,
		"waves": waves,
		"elite_chance": elite_chance,
		"difficulty": difficulty,
		"chest_cost": chest_cost,
		"chest_rare": chest_rare,
		"has_free_supply_chest": has_free_supply_chest,
		"room_seed": room_seed,
		"visited": false,
		"cleared": false,
		"minimap_icon": icon_name,
	}


static func _connect_rooms(a: Dictionary, b: Dictionary, dir_from_a: String) -> void:
	var opp: String = String(OPPOSITE_DIR[dir_from_a])
	(a["neighbors"] as Dictionary)[dir_from_a] = String(b["id"])
	(b["neighbors"] as Dictionary)[opp] = String(a["id"])


static func _finalize_room_directions(rooms: Array[Dictionary], bfs_distances: Dictionary) -> void:
	for r: Dictionary in rooms:
		var rid: String = String(r["id"])
		var neigh: Dictionary = r["neighbors"] as Dictionary
		var open_dirs: Array[String] = []
		for d: String in DIR_ORDER:
			if neigh.has(d):
				open_dirs.append(d)
		r["open_dirs"] = open_dirs
		r["bfs_depth"] = int(bfs_distances.get(rid, 0))


static func _build_corridors(rooms: Array[Dictionary], room_by_id: Dictionary) -> Array[Dictionary]:
	var corridors: Array[Dictionary] = []
	var seen: Dictionary = {}
	for r: Dictionary in rooms:
		var id_a: String = String(r["id"])
		var g_a: Vector2i = r["grid"] as Vector2i
		var neigh: Dictionary = r["neighbors"] as Dictionary
		for d: String in DIR_ORDER:
			if not neigh.has(d):
				continue
			var id_b: String = String(neigh[d])
			var edge_key: String = (id_a + "|" + id_b) if id_a < id_b else (id_b + "|" + id_a)
			if seen.has(edge_key):
				continue
			seen[edge_key] = true
			var b: Dictionary = room_by_id[id_b] as Dictionary
			var g_b: Vector2i = b["grid"] as Vector2i
			var mid: Vector3 = (grid_to_world(g_a) + grid_to_world(g_b)) * 0.5
			var axis: String = "NS" if (d == "N" or d == "S") else "EW"
			corridors.append({
				"from": id_a,
				"to": id_b,
				"dir": d,
				"axis": axis,
				"rot_y": 0.0 if axis == "NS" else PI * 0.5,
				"world_pos": mid,
				"grid_a": g_a,
				"grid_b": g_b,
			})
	return corridors


static func _get_free_dirs(grid: Vector2i, grid_map: Dictionary) -> Array[String]:
	var out: Array[String] = []
	for d: String in DIR_ORDER:
		var next_g: Vector2i = grid + (DIR_TO_GRID[d] as Vector2i)
		if not grid_map.has(next_g):
			out.append(d)
	return out


static func _pick_weighted_dir(free_dirs: Array[String], from_grid: Vector2i, rng: RandomNumberGenerator) -> String:
	if free_dirs.is_empty():
		return "N"
	# Slight preference for moving farther from origin (0,0) so floors expand outward cleanly.
	var best_dirs: Array[String] = []
	var weights: Array[float] = []
	var total: float = 0.0
	for d: String in free_dirs:
		var next_g: Vector2i = from_grid + (DIR_TO_GRID[d] as Vector2i)
		var dist_cur: int = abs(from_grid.x) + abs(from_grid.y)
		var dist_next: int = abs(next_g.x) + abs(next_g.y)
		var w: float = 1.0
		if dist_next > dist_cur:
			w = 2.4
		if d == "N":
			w += 0.65
		best_dirs.append(d)
		weights.append(w)
		total += w

	var roll: float = rng.randf() * total
	var acc: float = 0.0
	for i in range(best_dirs.size()):
		acc += weights[i]
		if roll <= acc:
			return best_dirs[i]
	return best_dirs[best_dirs.size() - 1]


static func _compute_bfs_distances(room_by_id: Dictionary, start_id: String) -> Dictionary:
	var dists: Dictionary = {}
	var queue: Array[String] = [start_id]
	dists[start_id] = 0
	var head: int = 0
	while head < queue.size():
		var cur_id: String = queue[head]
		head += 1
		var cur_d: int = int(dists[cur_id])
		var cur: Dictionary = room_by_id[cur_id] as Dictionary
		var neigh: Dictionary = cur.get("neighbors", {}) as Dictionary
		for d_key in neigh.keys():
			var nid: String = String(neigh[d_key])
			if not dists.has(nid) and room_by_id.has(nid):
				dists[nid] = cur_d + 1
				queue.append(nid)
	return dists


static func _pick_farthest_with_free_dir(
	combat_ids: Array[String],
	room_by_id: Dictionary,
	grid_map: Dictionary,
	bfs: Dictionary,
	rng: RandomNumberGenerator
) -> Dictionary:
	var best_depth: int = -1
	var tied: Array[Dictionary] = []
	for cid: String in combat_ids:
		var r: Dictionary = room_by_id[cid] as Dictionary
		if _get_free_dirs(r["grid"] as Vector2i, grid_map).is_empty():
			continue
		var d: int = int(bfs.get(cid, 0))
		if d > best_depth:
			best_depth = d
			tied = [r]
		elif d == best_depth:
			tied.append(r)
	if tied.is_empty():
		return room_by_id["R0"] as Dictionary
	return tied[rng.randi_range(0, tied.size() - 1)]


static func _pick_branch_parent(
	rooms: Array[Dictionary],
	_room_by_id: Dictionary,
	grid_map: Dictionary,
	bfs: Dictionary,
	portal_depth: int,
	used_parents: Array[String],
	rng: RandomNumberGenerator
) -> Dictionary:
	# Strictly keep branch parents at depth <= portal_depth - 2 when possible so
	# side branches never tie or surpass PORTAL's max BFS distance.
	var max_safe_depth: int = maxi(0, portal_depth - 2)
	var preferred: Array[Dictionary] = []
	var acceptable: Array[Dictionary] = []

	for r: Dictionary in rooms:
		var rtype: String = String(r["type"])
		if rtype != "COMBAT" and rtype != "START":
			continue
		if _get_free_dirs(r["grid"] as Vector2i, grid_map).is_empty():
			continue
		var rid: String = String(r["id"])
		var d: int = int(bfs.get(rid, 0))
		if d <= max_safe_depth:
			if not used_parents.has(rid):
				preferred.append(r)
			acceptable.append(r)

	if not preferred.is_empty():
		return preferred[rng.randi_range(0, preferred.size() - 1)]
	if not acceptable.is_empty():
		return acceptable[rng.randi_range(0, acceptable.size() - 1)]

	# Relax to portal_depth - 1 if graph was very compact.
	var relaxed: Array[Dictionary] = []
	for r: Dictionary in rooms:
		var rtype: String = String(r["type"])
		if rtype != "COMBAT" and rtype != "START":
			continue
		if _get_free_dirs(r["grid"] as Vector2i, grid_map).is_empty():
			continue
		var d: int = int(bfs.get(String(r["id"]), 0))
		if d <= portal_depth - 1:
			relaxed.append(r)
	if not relaxed.is_empty():
		return relaxed[rng.randi_range(0, relaxed.size() - 1)]
	return rooms[0]


static func _pick_branch_parent_any(
	candidate_ids: Array[String],
	room_by_id: Dictionary,
	grid_map: Dictionary,
	rng: RandomNumberGenerator
) -> Dictionary:
	var pool: Array[Dictionary] = []
	for cid: String in candidate_ids:
		var r: Dictionary = room_by_id[cid] as Dictionary
		if _get_free_dirs(r["grid"] as Vector2i, grid_map).size() > 0:
			pool.append(r)
	if pool.is_empty():
		return room_by_id["R0"] as Dictionary
	return pool[rng.randi_range(0, pool.size() - 1)]
