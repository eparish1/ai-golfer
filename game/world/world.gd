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
	environment.ambient_light_energy = 0.7
	world_environment.environment = environment
	add_child(world_environment)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48.0, -35.0, 0.0)
	sun.light_energy = 1.1
	sun.shadow_enabled = true
	add_child(sun)
	if not terrain.imported:
		_add_marker(Vector3(0, 0, 18), Color(0.9, 0.9, 0.9), 0.45)
		_add_marker(Vector3(8, 0, -65), Color(0.9, 0.18, 0.12), 1.7)
	var args := OS.get_cmdline_user_args()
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
		if not scenery.load_scenery(args[scenery_index + 1], terrain):
			push_error(scenery.load_error)
			set_process(false)
			get_tree().quit(2)
			return
		scenery_attribution = scenery.attribution
		scenery_tree_count = scenery.tree_count
	var canvas := CanvasLayer.new()
	add_child(canvas)
	hud = Label.new()
	hud.position = Vector2(16, 16)
	hud.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	hud.add_theme_constant_override("outline_size", 5)
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	canvas.add_child(hud)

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
	if not scenery_attribution.is_empty():
		hud.text += "\n%d trees | %s" % [scenery_tree_count, scenery_attribution]
