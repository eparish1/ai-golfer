extends StaticBody3D
## Metric terrain from a deterministic fixture or a versioned imported height grid.

const HALF_SIZE: float = 128.0
const CELLS: int = 128
const SPACING: float = 2.0

const MAX_VERTICES: int = 300000
var width: int = CELLS + 1
var depth: int = CELLS + 1
var spacing: float = SPACING
var origin_x: float = -HALF_SIZE
var origin_z: float = -HALF_SIZE
var samples := PackedFloat32Array()
var course_name: String = "Synthetic practice terrain"
var imported: bool = false
var valid: bool = false
var load_error: String = ""

func contains(x: float, z: float, margin: float = 0.0) -> bool:
	return x >= origin_x + margin and x <= origin_x + (width - 1) * spacing - margin and z >= origin_z + margin and z <= origin_z + (depth - 1) * spacing - margin

func elevation(x: float, z: float) -> float:
	if imported:
		var gx: float = clampf((x - origin_x) / spacing, 0.0, width - 1)
		var gz: float = clampf((z - origin_z) / spacing, 0.0, depth - 1)
		var ix: int = mini(floori(gx), width - 2)
		var iz: int = mini(floori(gz), depth - 2)
		var u: float = gx - ix
		var v: float = gz - iz
		var a: int = iz * width + ix
		# Interpolate on the same diagonal as the collision mesh, not bilinearly.
		if u + v <= 1.0:
			return samples[a] * (1.0 - u - v) + samples[a + 1] * u + samples[a + width] * v
		return samples[a + width + 1] * (u + v - 1.0) + samples[a + 1] * (1.0 - v) + samples[a + width] * (1.0 - u)
	return _synthetic_elevation(x, z)

func _synthetic_elevation(x: float, z: float) -> float:
	return 2.2 * sin(x * 0.035) * cos(z * 0.025) + 1.6 * sin(z * 0.04) + 0.8 * cos((x + z) * 0.06)

func _surface_color(x: float, z: float) -> Color:
	if imported:
		return Color(0.24, 0.40, 0.14)
	var fairway_center: float = 9.0 * sin(z * 0.023)
	var distance: float = absf(x - fairway_center)
	var stripe: float = 0.035 * sin(z * 0.65)
	var rough := Color(0.16, 0.32, 0.09)
	var fairway := Color(0.29 + stripe, 0.48 + stripe, 0.13)
	var green := Color(0.38, 0.57, 0.18)
	var result: Color = fairway.lerp(rough, smoothstep(13.0, 17.0, distance))
	var green_distance: float = Vector2(x - 8.0, z + 65.0).length()
	result = result.lerp(green, 1.0 - smoothstep(10.0, 14.0, green_distance))
	var bunker_distance: float = Vector2((x - 23.0) / 9.0, (z + 60.0) / 5.0).length()
	return result.lerp(Color(0.72, 0.65, 0.42), 1.0 - smoothstep(0.75, 1.05, bunker_distance))

func _load_course(path: String) -> bool:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		load_error = "Cannot open course: " + path
		return false
	if file.get_length() > 16000000:
		load_error = "Course exceeds prototype file size limit"
		return false
	var json := JSON.new()
	if json.parse(file.get_as_text()) != OK or not json.data is Dictionary:
		load_error = "Invalid course JSON"
		return false
	var data: Dictionary = json.data
	var raw_width: Variant = data.get("width")
	var raw_depth: Variant = data.get("depth")
	var raw_spacing: Variant = data.get("spacing_m")
	var heights: Variant = data.get("heights_m")
	if data.get("schema_version") != 1 or not _number(raw_width) or not _number(raw_depth) or not _number(raw_spacing) or not heights is Array:
		load_error = "Invalid course schema"
		return false
	if raw_width < 2 or raw_depth < 2 or raw_width > MAX_VERTICES or raw_depth > MAX_VERTICES or floor(raw_width) != raw_width or floor(raw_depth) != raw_depth:
		load_error = "Invalid grid dimensions"
		return false
	width = int(raw_width)
	depth = int(raw_depth)
	spacing = float(raw_spacing)
	if width * depth > MAX_VERTICES or heights.size() != width * depth or spacing < 0.05 or spacing > 100.0 or (width - 1) * spacing > 10000.0 or (depth - 1) * spacing > 10000.0:
		load_error = "Invalid or oversized terrain grid"
		return false
	if (width - 1) * spacing < 4.0 or (depth - 1) * spacing < 4.0:
		load_error = "Terrain is too small for walking"
		return false
	for value in heights:
		if not _number(value) or absf(float(value)) > 10000.0:
			load_error = "Invalid terrain elevation"
			return false
		samples.append(float(value))
	origin_x = -0.5 * (width - 1) * spacing
	origin_z = -0.5 * (depth - 1) * spacing
	course_name = str(data.get("name", "Imported terrain"))
	imported = true
	return true

func _number(value: Variant) -> bool:
	return (value is float or value is int) and is_finite(float(value))

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var index: int = args.find("--course")
	if index >= 0:
		if index + 1 >= args.size():
			load_error = "Missing --course path"
			return
		if not _load_course(args[index + 1]):
			return
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	var stride: int = width
	for iz in range(depth):
		for ix in range(width):
			var x: float = origin_x + ix * spacing
			var z: float = origin_z + iz * spacing
			vertices.append(Vector3(x, elevation(x, z), z))
			var dx: float = (elevation(x + 0.05, z) - elevation(x - 0.05, z)) / 0.1
			var dz: float = (elevation(x, z + 0.05) - elevation(x, z - 0.05)) / 0.1
			normals.append(Vector3(-dx, 1.0, -dz).normalized())
			colors.append(_surface_color(x, z))
	for iz in range(depth - 1):
		for ix in range(width - 1):
			var a: int = iz * stride + ix
			var b: int = a + 1
			var c: int = a + stride
			var d: int = c + 1
			# Godot uses clockwise front-facing triangles.
			indices.append_array(PackedInt32Array([a, b, c, b, d, c]))
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var material := StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.roughness = 0.95
	var visual := MeshInstance3D.new()
	visual.name = "Surface"
	visual.mesh = mesh
	visual.material_override = material
	add_child(visual)
	var collider := CollisionShape3D.new()
	collider.name = "GroundCollision"
	collider.shape = mesh.create_trimesh_shape()
	add_child(collider)
	valid = true
