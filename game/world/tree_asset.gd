extends RefCounted

var parts: Array[Dictionary] = []
var bounds: AABB
var triangles: int = 0
var load_error: String = ""

func load_model(path: String) -> bool:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(path, state) != OK:
		load_error = "Cannot import tree glTF: " + path
		return false
	var root := doc.generate_scene(state)
	if root == null:
		load_error = "Cannot generate tree scene"
		return false
	_collect(root, Transform3D.IDENTITY)
	root.free()
	if parts.is_empty() or bounds.size.y < 0.01 or triangles > 30000:
		load_error = "Tree asset must have nonzero height and at most 30,000 triangles; optimize it before use"
		return false
	return true

func _collect(node: Node, parent: Transform3D) -> void:
	var local := parent
	if node is Node3D:
		local = parent * node.transform
	if node is MeshInstance3D and node.mesh != null:
		var mesh: Mesh = node.mesh
		var box: AABB = local * mesh.get_aabb()
		bounds = box if parts.is_empty() else bounds.merge(box)
		parts.append({"mesh": mesh, "transform": local})
		for i in range(mesh.get_surface_count()):
			var arrays := mesh.surface_get_arrays(i)
			var count: int = arrays[Mesh.ARRAY_INDEX].size() if arrays[Mesh.ARRAY_INDEX] != null else arrays[Mesh.ARRAY_VERTEX].size()
			triangles += int(ceil(count / 3.0))
	for child in node.get_children():
		_collect(child, local)

func add_batch(parent: Node3D, ids: Array, positions: Array[Vector3], heights: Array[float]) -> void:
	var bottom := bounds.position + Vector3(bounds.size.x * 0.5, 0.0, bounds.size.z * 0.5)
	for part in parts:
		var batch := MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.mesh = part["mesh"]
		batch.instance_count = ids.size()
		for i in range(ids.size()):
			var id: int = ids[i]
			var scale: float = heights[id] / bounds.size.y
			var basis := Basis(Vector3.UP, fmod(float(id) * 2.39996, TAU)).scaled(Vector3.ONE * scale)
			var model := Transform3D(basis, positions[id] - basis * bottom)
			batch.set_instance_transform(i, model * part["transform"])
		var instance := MultiMeshInstance3D.new()
		instance.multimesh = batch
		parent.add_child(instance)
