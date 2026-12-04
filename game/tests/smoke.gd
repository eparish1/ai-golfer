extends SceneTree

var failures: int = 0

func _initialize() -> void:
	call_deferred("_run")

func _check(condition: bool, message: String) -> void:
	if not condition:
		push_error(message)
		failures += 1

func _run() -> void:
	var scene := load("res://world/main.tscn") as PackedScene
	if scene == null:
		push_error("Main scene did not load")
		quit(1)
		return
	var world := scene.instantiate()
	root.add_child(world)
	var terrain = world.get_node("Terrain")
	var player = world.get_node("Player")
	_check(terrain.valid, "Terrain failed to load")
	if not terrain.valid:
		quit(1)
		return
	if OS.get_cmdline_user_args().has("--course"):
		_check(terrain.imported, "Expected imported terrain")
		_check(terrain.width == 9 and terrain.depth == 9, "Imported grid dimensions mismatch")
		_check(absf(terrain.elevation(0, 0) - 0.0) < 0.001, "Imported center elevation mismatch")
		_check(absf(terrain.elevation(2, -2) - 0.3) < 0.001, "Imported coordinate orientation mismatch")
	_check(terrain.get_node_or_null("Surface") != null, "Terrain surface missing")
	_check(terrain.get_node_or_null("GroundCollision") != null, "Terrain collision missing")
	for i in range(100):
		await physics_frame
	_check(player.is_on_floor(), "Player failed to settle on terrain")
	_check(absf(player.position.y - terrain.elevation(player.position.x, player.position.z)) < 0.5, "Player ground height mismatch")
	var initial: Vector3 = player.position
	Input.action_press("walk_forward")
	for i in range(30):
		await physics_frame
	Input.action_release("walk_forward")
	_check(player.position.z < initial.z - 0.5, "Walking did not move player forward")
	player.set_flying(true)
	await physics_frame
	var altitude: float = player.position.y
	Input.action_press("fly_up")
	for i in range(20):
		await physics_frame
	Input.action_release("fly_up")
	_check(player.position.y > altitude + 1.0, "Flight did not increase altitude")
	player.set_flying(false)
	for i in range(60):
		await physics_frame
	_check(player.is_on_floor(), "Returning from flight failed")
	player.reset_player()
	_check(player.position.distance_to(player.spawn_position) < 0.01, "Reset position incorrect")
	print("Smoke tests: %d failure(s)" % failures)
	quit(1 if failures > 0 else 0)
