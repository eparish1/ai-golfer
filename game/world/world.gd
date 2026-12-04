extends Node3D

@onready var player = $Player
var hud: Label
var scenery_attribution: String = ""
var scenery_tree_count: int = 0

func _ready() -> void:
	var terrain = $Terrain
	if not terrain.valid:
		push_error(terrain.load_error)
		set_process(false)
		get_tree().quit(2)
		return
	if terrain.imported:
		player.spawn_position = Vector3(0, terrain.elevation(0.0, 0.0) + 0.5, 0)
		player.reset_player()
	var args := OS.get_cmdline_user_args()
	var view_index: int = args.find("--viewpoint")
	if view_index >= 0:
		if view_index + 1 >= args.size() or not _apply_viewpoint(args[view_index + 1], terrain):
			push_error("Invalid or missing viewpoint")
			set_process(false)
			get_tree().quit(2)
			return
	var world_environment := WorldEnvironment.new()
	var environment := Environment.new()
	var sky := Sky.new()
	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color(0.18, 0.37, 0.68)
	sky_material.sky_horizon_color = Color(0.74, 0.82, 0.93)
	sky.sky_material = sky_material
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.ambient_light_energy = 0.48
	environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	environment.ssao_enabled = true
	environment.ssao_radius = 1.5
	environment.ssao_intensity = 1.5
	environment.ssr_enabled = true
	environment.fog_enabled = true
	environment.fog_density = 0.0008
	environment.fog_light_color = Color(0.65, 0.73, 0.82)
	world_environment.environment = environment
	add_child(world_environment)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48.0, -35.0, 0.0)
	sun.light_energy = 1.35
	sun.directional_shadow_max_distance = 220.0
	sun.shadow_enabled = true
	add_child(sun)
	if not terrain.imported:
		_add_marker(Vector3(0, 0, 18), Color(0.9, 0.9, 0.9), 0.45)
		_add_marker(Vector3(8, 0, -65), Color(0.9, 0.18, 0.12), 1.7)
	var scenery_index: int = args.find("--scenery")
	if scenery_index >= 0:
		if scenery_index + 1 >= args.size() or not terrain.imported:
			push_error("--scenery requires imported terrain and a JSON path")
			set_process(false)
			get_tree().quit(2)
			return
		var scenery = preload("res://world/course_scenery.gd").new()
		scenery.name = "Scenery"
		add_child(scenery)
		var tree_path: String = ""
		var tree_index: int = args.find("--tree-model")
		if tree_index >= 0:
			if tree_index + 1 >= args.size():
				push_error("Missing --tree-model path")
				set_process(false)
				get_tree().quit(2)
				return
			tree_path = args[tree_index + 1]
		if not scenery.load_scenery(args[scenery_index + 1], terrain, tree_path, player.spawn_position):
			push_error(scenery.load_error)
			set_process(false)
			get_tree().quit(2)
			return
		scenery_attribution = scenery.attribution
		scenery_tree_count = scenery.tree_count
	if args.has("--grass"):
		var grass = preload("res://world/grass_detail.gd").new()
		grass.name = "GrassDetail"
		add_child(grass)
		grass.build(terrain, player.spawn_position)
	var canvas := CanvasLayer.new()
	add_child(canvas)
	hud = Label.new()
	hud.position = Vector2(16, 16)
	hud.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	hud.add_theme_constant_override("outline_size", 5)
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	canvas.add_child(hud)

func _apply_viewpoint(path: String, terrain) -> bool:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > 64000:
		return false
	var data: Variant = JSON.parse_string(file.get_as_text())
	if not data is Dictionary or data.get("schema_version") != 1:
		return false
	for key in ["x", "z", "target_x", "target_z"]:
		var value: Variant = data.get(key)
		if not (value is float or value is int) or not is_finite(float(value)):
			return false
	var x: float = data["x"]
	var z: float = data["z"]
	var tx: float = data["target_x"]
	var tz: float = data["target_z"]
	if not terrain.contains(x, z, 1.0) or not terrain.contains(tx, tz, 1.0):
		return false
	player.spawn_position = Vector3(x, terrain.elevation(x, z) + 0.5, z)
	player.spawn_yaw = atan2(x - tx, z - tz)
	player.reset_player()
	return true

func _add_marker(at: Vector3, color: Color, height: float) -> void:
	var terrain = $Terrain
	var pole := MeshInstance3D.new()
	var cylinder := CylinderMesh.new()
	cylinder.height = height
	cylinder.top_radius = 0.045
	cylinder.bottom_radius = 0.045
	pole.mesh = cylinder
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	pole.material_override = material
	pole.position = Vector3(at.x, terrain.elevation(at.x, at.z) + height * 0.5, at.z)
	add_child(pole)

func _process(_delta: float) -> void:
	var p: Vector3 = player.global_position
	var mode: String = "FLY" if player.flying else "WALK"
	hud.text = "AI GOLFER  |  %s\n%s  |  X %.1f  Y %.1f  Z %.1f m  |  %d FPS\nWASD: move   Shift: fast   F: fly/walk   Space/Ctrl: up/down (fly)\nR: reset   Esc: release mouse   Click: capture" % [$Terrain.course_name, mode, p.x, p.y, p.z, Engine.get_frames_per_second()]
	if $Terrain.photographic_materials:
		hud.text += "\nMaterials powered by Poly Haven"
	if not scenery_attribution.is_empty():
		hud.text += "\n%d trees | %s" % [scenery_tree_count, scenery_attribution]

func _unhandled_key_input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or event.echo or hud == null:
		return
	if event.physical_keycode == KEY_H:
		hud.visible = not hud.visible
	elif event.physical_keycode == KEY_F12 and DisplayServer.get_name() != "headless":
		_capture_screenshot()

func _capture_screenshot() -> void:
	var was_visible: bool = hud.visible
	hud.hide()
	await RenderingServer.frame_post_draw
	var image := get_viewport().get_texture().get_image()
	var stamp := Time.get_datetime_string_from_system().replace(":", "-")
	var path := "user://golf-" + stamp + ".png"
	var status: Error = image.save_png(path)
	hud.visible = was_visible
	if status == OK:
		print("Screenshot saved: ", ProjectSettings.globalize_path(path))
	else:
		push_error("Screenshot save failed")
