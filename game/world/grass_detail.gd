extends Node3D

const PATCH: float = 8.0
const RADIUS: float = 44.0
const SAMPLES_PER_PATCH: int = 900
const GRASS_COLORS: Array[Color] = [
	Color8(73, 104, 42), Color8(100, 144, 59),
	Color8(109, 155, 67), Color8(124, 169, 70)
]

func build(terrain, center: Vector3) -> void:
	if terrain.surface_image == null:
		return
	var image: Image = terrain.surface_image
	var rng := RandomNumberGenerator.new()
	rng.seed = 1203
	var mesh := _blade_mesh()
	for iz in range(-5, 6):
		for ix in range(-5, 6):
			var patch_center := Vector2(center.x + ix * PATCH, center.z + iz * PATCH)
			if patch_center.distance_to(Vector2(center.x, center.z)) > RADIUS:
				continue
			var transforms: Array[Transform3D] = []
			var colors: Array[Color] = []
			for j in range(SAMPLES_PER_PATCH):
				var p := patch_center + Vector2(rng.randf_range(-PATCH/2, PATCH/2), rng.randf_range(-PATCH/2, PATCH/2))
				if not terrain.contains(p.x, p.y, 1.0):
					continue
				var u: float = ((p.x - terrain.origin_x)/terrain.spacing + 0.5)/terrain.width
				var v: float = ((p.y - terrain.origin_z)/terrain.spacing + 0.5)/terrain.depth
				var color := image.get_pixel(clampi(int(u*image.get_width()), 0, image.get_width()-1), clampi(int(v*image.get_height()), 0, image.get_height()-1))
				var kind: int = GRASS_COLORS.find(color)
				if kind < 0 or kind == 3:
					continue # No blades on sand, water, woodland or closely mown putting greens.
				var h: float = rng.randf_range(0.045, 0.11) if kind == 0 else rng.randf_range(0.018, 0.045)
				var basis := Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(h*0.7, h, h*0.7))
				transforms.append(Transform3D(basis, Vector3(p.x, terrain.elevation(p.x, p.y)-0.006, p.y)))
				var tint: float = rng.randf_range(0.75, 1.0)
				colors.append(Color(0.25*tint, 0.42*tint, 0.10*tint))
			if transforms.is_empty():
				continue
			var batch := MultiMesh.new()
			batch.transform_format = MultiMesh.TRANSFORM_3D
			batch.use_colors = true
			batch.mesh = mesh
			batch.instance_count = transforms.size()
			for i in range(transforms.size()):
				batch.set_instance_transform(i, transforms[i])
				batch.set_instance_color(i, colors[i])
			var instance := MultiMeshInstance3D.new()
			instance.multimesh = batch
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			instance.visibility_range_end = 60.0
			instance.visibility_range_end_margin = 8.0
			instance.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
			add_child(instance)

func _blade_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(3):
		var rot := Basis(Vector3.UP, i*TAU/3.0)
		var left := rot * Vector3(-0.10, 0.0, 0.0)
		var right := rot * Vector3(0.10, 0.0, 0.0)
		var ml := rot * Vector3(-0.06, 0.58, 0.12)
		var mr := rot * Vector3(0.06, 0.58, 0.12)
		var tip := rot * Vector3(0.0, 1.0, 0.27)
		for p in [left, right, ml, right, mr, ml, ml, mr, tip]:
			st.set_normal(Vector3.UP)
			st.add_vertex(p)
	var mesh := st.commit()
	var material := StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	material.roughness = 0.95
	mesh.surface_set_material(0, material)
	return mesh
