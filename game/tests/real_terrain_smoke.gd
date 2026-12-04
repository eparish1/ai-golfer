extends SceneTree

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var scene := load("res://world/main.tscn") as PackedScene
	if scene == null:
		quit(1)
		return
	var world := scene.instantiate() as Node3D
	root.add_child(world)
	var terrain = world.get_node("Terrain")
	var player = world.get_node("Player")
	if not terrain.valid or not terrain.imported:
		push_error("Expected valid imported terrain")
		quit(1)
		return
	for i in range(90):
		await physics_frame
	var height: float = terrain.elevation(0.0, 0.0)
	var ray := PhysicsRayQueryParameters3D.create(Vector3(0, height + 100, 0), Vector3(0, height - 100, 0))
	ray.exclude = [player.get_rid()]
	var hit: Dictionary = world.get_world_3d().direct_space_state.intersect_ray(ray)
	if hit.is_empty():
		push_error("No collision at imported terrain center")
		quit(1)
		return
	var position: Vector3 = hit["position"]
	if absf(position.y - height) > 0.05:
		push_error("Collision elevation differs from height query")
		quit(1)
		return
	if not terrain.contains(player.position.x, player.position.z) or not player.is_on_floor():
		push_error("Player did not settle on imported terrain")
		quit(1)
		return
	# Probe both sides of an internal seam and the seam itself.
	var seam_x: float = terrain.origin_x + 128.0 * terrain.spacing
	if terrain.width > 129:
		for offset in [-0.15, 0.0, 0.15]:
			var x: float = seam_x + offset
			var h: float = terrain.elevation(x, 0.0)
			var seam_ray := PhysicsRayQueryParameters3D.create(Vector3(x, h + 100, 0), Vector3(x, h - 100, 0))
			seam_ray.exclude = [player.get_rid()]
			var seam_hit: Dictionary = world.get_world_3d().direct_space_state.intersect_ray(seam_ray)
			if seam_hit.is_empty() or absf(seam_hit["position"].y - h) > 0.05:
				push_error("Terrain collision seam mismatch")
				quit(1)
				return
	print("Terrain tiles: %d" % terrain.tile_count)
	print("Real terrain smoke test passed: %d x %d at %.2f m" % [terrain.width, terrain.depth, terrain.spacing])
	quit(0)
