extends Node3D

var valid: bool = false
var load_error: String = ""
var tree_count: int = 0
var attribution: String = ""

func load_scenery(path: String, terrain, tree_path: String = "", focus: Vector3 = Vector3.ZERO) -> bool:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > 4000000:
		load_error = "Missing or oversized scenery file"
		return false
	var json := JSON.new()
	if json.parse(file.get_as_text()) != OK or not json.data is Dictionary:
		load_error = "Invalid scenery JSON"
		return false
	var data: Dictionary = json.data
	if data.get("schema_version") != 1 or not data.get("trees") is Array:
		load_error = "Invalid scenery schema"
		return false
	var trees: Array = data["trees"]
	if trees.size() > 8000:
		load_error = "Scenery exceeds tree limit"
		return false
	attribution = str(data.get("attribution", ""))
	var positions: Array[Vector3] = []
	var heights: Array[float] = []
	for tree in trees:
		if not tree is Dictionary:
			load_error = "Invalid tree record"
			return false
		for key in ["x", "z", "height"]:
			var value: Variant = tree.get(key)
			if not (value is int or value is float) or not is_finite(float(value)):
				load_error = "Invalid tree coordinate or height"
				return false
		var x: float = tree["x"]
		var z: float = tree["z"]
		var h: float = tree["height"]
		if h < 2.0 or h > 40.0 or not terrain.contains(x, z, 0.5):
			load_error = "Tree outside terrain or invalid height"
			return false
		positions.append(Vector3(x, terrain.elevation(x, z), z))
		heights.append(h)
	var trunk := CylinderMesh.new()
	trunk.top_radius = 0.09
	trunk.bottom_radius = 0.19
	trunk.height = 1.0
	trunk.radial_segments = 7
	var trunk_material := StandardMaterial3D.new()
	trunk_material.albedo_color = Color(0.22, 0.15, 0.08)
	trunk.material = trunk_material
	var crown := CylinderMesh.new()
	crown.top_radius = 0.0
	crown.bottom_radius = 0.43
	crown.height = 1.0
	crown.radial_segments = 9
	var crown_material := StandardMaterial3D.new()
	crown_material.albedo_color = Color(0.13, 0.29, 0.08)
	crown_material.vertex_color_use_as_albedo = true
	crown.material = crown_material
	var deciduous := SphereMesh.new()
	deciduous.radius = 0.5
	deciduous.height = 1.0
	deciduous.radial_segments = 10
	deciduous.rings = 5
	var leaf_material := StandardMaterial3D.new()
	leaf_material.albedo_color = Color(0.23, 0.37, 0.10)
	leaf_material.vertex_color_use_as_albedo = true
	deciduous.material = leaf_material
	var asset = null
	var detail_ids: Dictionary = {}
	if not tree_path.is_empty():
		asset = preload("res://world/tree_asset.gd").new()
		if not asset.load_model(tree_path):
			load_error = asset.load_error
			return false
		# Limit high-detail assets to nearest 120 trees within 100 m of tee.
		var nearest: Array = []
		for i in range(positions.size()):
			if positions[i].distance_to(focus) <= 100.0:
				nearest.append(i)
		nearest.sort_custom(func(a, b): return positions[a].distance_squared_to(focus) < positions[b].distance_squared_to(focus))
		for i in range(mini(120, nearest.size())):
			detail_ids[nearest[i]] = true
	# Group instances spatially so whole distant groups can be culled.
	var groups: Dictionary = {}
	for i in range(positions.size()):
		var pos: Vector3 = positions[i]
		var key := Vector2i(floori(pos.x / 128.0), floori(pos.z / 128.0))
		if not groups.has(key):
			groups[key] = []
		groups[key].append(i)
	for key in groups:
		var ids: Array = groups[key]
		var real_ids: Array = []
		var proxy_ids: Array = []
		for id in ids:
			if detail_ids.has(id):
				real_ids.append(id)
			else:
				proxy_ids.append(id)
		if not real_ids.is_empty():
			asset.add_batch(self, real_ids, positions, heights)
		if proxy_ids.is_empty():
			continue
		ids = proxy_ids
		_add_batch(trunk, ids, positions, heights, 0)
		var pine_ids: Array = []
		var broadleaf_ids: Array = []
		for id in ids:
			if int(id) % 4 == 0:
				broadleaf_ids.append(id)
			else:
				pine_ids.append(id)
		if not pine_ids.is_empty():
			_add_batch(crown, pine_ids, positions, heights, 1)
			_add_batch(crown, pine_ids, positions, heights, 2)
		if not broadleaf_ids.is_empty():
			_add_batch(deciduous, broadleaf_ids, positions, heights, 3)
	tree_count = positions.size()
	valid = true
	return true

func _add_batch(mesh: Mesh, ids: Array, positions: Array[Vector3], heights: Array[float], part: int) -> void:
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.mesh = mesh
	multimesh.instance_count = ids.size()
	for local_index in range(ids.size()):
		var i: int = ids[local_index]
		var h: float = heights[i]
		var pos: Vector3 = positions[i]
		var scale := Vector3(h * 0.15, h * 0.48, h * 0.15)
		var offset: float = 0.24
		match part:
			1:
				scale = Vector3(h * 0.52, h * 0.48, h * 0.52)
				offset = 0.55
			2:
				scale = Vector3(h * 0.35, h * 0.48, h * 0.35)
				offset = 0.76
			3:
				scale = Vector3(h * 0.65, h * 0.63, h * 0.61)
				offset = 0.685
		pos.y += h * offset
		multimesh.set_instance_transform(local_index, Transform3D(Basis.IDENTITY.scaled(scale), pos))
		var tint: float = 0.86 + 0.14 * sin(float(i) * 12.9898)
		multimesh.set_instance_color(local_index, Color(tint, tint, tint))
	var instance := MultiMeshInstance3D.new()
	instance.multimesh = multimesh
	add_child(instance)
