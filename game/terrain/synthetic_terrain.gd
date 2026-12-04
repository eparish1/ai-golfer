extends StaticBody3D
## Deterministic metric fixture. Rendering and collision use the same triangles.

const HALF_SIZE: float = 128.0
const CELLS: int = 128
const SPACING: float = 2.0

func elevation(x: float, z: float) -> float:
	return 2.2 * sin(x * 0.035) * cos(z * 0.025) + 1.6 * sin(z * 0.04) + 0.8 * cos((x + z) * 0.06)

func _surface_color(x: float, z: float) -> Color:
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

func _ready() -> void:
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	var stride: int = CELLS + 1
	for iz in range(stride):
		for ix in range(stride):
			var x: float = -HALF_SIZE + ix * SPACING
			var z: float = -HALF_SIZE + iz * SPACING
			vertices.append(Vector3(x, elevation(x, z), z))
			var dx: float = (elevation(x + 0.05, z) - elevation(x - 0.05, z)) / 0.1
			var dz: float = (elevation(x, z + 0.05) - elevation(x, z - 0.05)) / 0.1
			normals.append(Vector3(-dx, 1.0, -dz).normalized())
			colors.append(_surface_color(x, z))
	for iz in range(CELLS):
		for ix in range(CELLS):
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
