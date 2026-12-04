extends CharacterBody3D

const WALK_SPEED: float = 4.0
const RUN_SPEED: float = 8.0
const FLY_SPEED: float = 15.0
const MOUSE_SENSITIVITY: float = 0.002
const GRAVITY: float = 9.81

@onready var head: Node3D = $Head
@onready var collider: CollisionShape3D = $Collision
var flying: bool = false
var spawn_position: Vector3

func _ready() -> void:
	spawn_position = global_position
	_register_inputs()
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED

func _register_inputs() -> void:
	_bind_key("walk_forward", KEY_W)
	_bind_key("walk_back", KEY_S)
	_bind_key("walk_left", KEY_A)
	_bind_key("walk_right", KEY_D)
	_bind_key("sprint", KEY_SHIFT)
	_bind_key("fly_up", KEY_SPACE)
	_bind_key("fly_down", KEY_CTRL)
	_bind_key("toggle_flight", KEY_F)
	_bind_key("reset_player", KEY_R)

func _bind_key(action: StringName, key: Key) -> void:
	if InputMap.has_action(action):
		return
	InputMap.add_action(action)
	var event := InputEventKey.new()
	event.physical_keycode = key
	InputMap.action_add_event(action, event)

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		rotate_y(-event.relative.x * MOUSE_SENSITIVITY)
		head.rotation.x = clampf(head.rotation.x - event.relative.y * MOUSE_SENSITIVITY, -1.5, 1.5)
	elif event.is_action_pressed("ui_cancel") and not event.is_echo():
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif event.is_action_pressed("toggle_flight") and not event.is_echo():
		set_flying(not flying)
	elif event.is_action_pressed("reset_player") and not event.is_echo():
		reset_player()

func set_flying(enabled: bool) -> void:
	if flying and not enabled:
		# Return to the surface, never enable collision from inside terrain.
		var probe := PhysicsRayQueryParameters3D.create(
			Vector3(global_position.x, 1000.0, global_position.z),
			Vector3(global_position.x, -1000.0, global_position.z)
		)
		probe.exclude = [get_rid()]
		var hit: Dictionary = get_world_3d().direct_space_state.intersect_ray(probe)
		if hit.is_empty():
			global_position = spawn_position
		else:
			var ground: Vector3 = hit["position"]
			global_position = ground + Vector3.UP * 0.2
	flying = enabled
	collider.set_deferred("disabled", enabled)
	velocity = Vector3.ZERO

func reset_player() -> void:
	set_flying(false)
	global_position = spawn_position
	rotation = Vector3.ZERO
	head.rotation = Vector3.ZERO
	velocity = Vector3.ZERO

func _physics_process(delta: float) -> void:
	var input_dir: Vector2 = Input.get_vector("walk_left", "walk_right", "walk_forward", "walk_back")
	var direction: Vector3 = transform.basis * Vector3(input_dir.x, 0.0, input_dir.y)
	if flying:
		direction = head.global_transform.basis * Vector3(input_dir.x, 0.0, input_dir.y)
		direction.y += Input.get_axis("fly_down", "fly_up")
		var speed: float = FLY_SPEED * (2.0 if Input.is_action_pressed("sprint") else 1.0)
		global_position += direction.limit_length(1.0) * speed * delta
		return
	var speed: float = RUN_SPEED if Input.is_action_pressed("sprint") else WALK_SPEED
	velocity.x = direction.x * speed
	velocity.z = direction.z * speed
	if not is_on_floor():
		velocity.y -= GRAVITY * delta
	else:
		velocity.y = 0.0
	move_and_slide()
	if global_position.y < -30.0 or absf(global_position.x) > 127.0 or absf(global_position.z) > 127.0:
		reset_player()
