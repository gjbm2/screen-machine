extends Node
## Builds the test reef from the shared layout (aquarium/scene/reef_test.json) and renders it offscreen in a
## SubViewport: stills, a frame sequence, or a timed benchmark. Run by aquarium/tools/godot_run.py.
## User args (after "--"): --manifest PATH --assets DIR --out DIR --mode still|frames|bench --t SECONDS
## --frames N --warmup N --aa taa|fsr2|msaa|none --scale F --width W --height H

var args := {}
var M: Dictionary
var asset_root := ""
var vp: SubViewport
var cam: Camera3D
var loaded := {}  # asset path -> Node3D template


func _ready() -> void:
	_parse_args()
	M = JSON.parse_string(FileAccess.get_file_as_string(args["manifest"]))
	asset_root = args["assets"].rstrip("/") + "/"
	get_window().title = "aquarium test (Godot)"
	_globals()
	vp = SubViewport.new()
	vp.size = Vector2i(int(args.get("width", M.output.width)), int(args.get("height", M.output.height)))
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	vp.positional_shadow_atlas_size = 4096
	vp.use_debanding = true
	_aa(args.get("aa", "taa"), float(args.get("scale", "1.0")))
	add_child(vp)
	_world()
	_objects()
	_schools()
	RenderingServer.viewport_set_measure_render_time(vp.get_viewport_rid(), true)
	_run.call_deferred()


func _parse_args() -> void:
	var ua := OS.get_cmdline_user_args()
	var i := 0
	while i < ua.size():
		var k: String = ua[i]
		if k.begins_with("--") and i + 1 < ua.size():
			args[k.substr(2)] = ua[i + 1]
			i += 2
		else:
			i += 1
	for need in ["manifest", "assets", "out"]:
		if not args.has(need):
			push_error("missing --" + need)
			get_tree().quit(2)


func _v3(a) -> Vector3:
	return Vector3(a[0], a[1], a[2])


func _xf(g: Dictionary) -> Transform3D:
	var c = g.basis_cols
	return Transform3D(Basis(_v3(c[0]), _v3(c[1]), _v3(c[2])), _v3(g.origin))


func _globals() -> void:
	var c = M.caustics
	var img := Image.load_from_file(asset_root + c.file)
	img.generate_mipmaps()
	RenderingServer.global_shader_parameter_set("caustic_atlas", ImageTexture.create_from_image(img))
	RenderingServer.global_shader_parameter_set("caustic_a", Vector4(c.tile_m, c.speed_mps, c.power, c.split))
	RenderingServer.global_shader_parameter_set("caustic_b", Vector4(c.strength, 0.0, M.surface_y, c.sharp_depth_m))
	RenderingServer.global_shader_parameter_set("sun_to", _v3(M.sun.to_sun).normalized())
	var w = M.water
	RenderingServer.global_shader_parameter_set("water_sigma", _v3(w.sigma_t))
	RenderingServer.global_shader_parameter_set("water_back", _v3(w.backscatter))
	RenderingServer.global_shader_parameter_set("water_sun", Vector4(w.sun_glow[0], w.sun_glow[1], w.sun_glow[2], w.g))
	RenderingServer.global_shader_parameter_set("water_shaft", Vector4(w.shafts, w.shaft_range_m, w.shaft_steps, w.shaft_lod))
	RenderingServer.global_shader_parameter_set("water_exposure", float(M.exposure))
	RenderingServer.global_shader_parameter_set("water_ray", Vector4(w.shaft_tile_m, w.sky, w.sun_disc, w.wave_slope))
	var sn = w.snow
	RenderingServer.global_shader_parameter_set("water_snow", Vector4(sn.cell_m, sn.radius_m, sn.brightness, sn.range_m))
	RenderingServer.global_shader_parameter_set("sun_col_lin", _v3(M.sun.colour))
	RenderingServer.global_shader_parameter_set("time_offset", float(args.get("t", "0")))


func _aa(mode: String, scale: float) -> void:
	vp.use_taa = false
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR
	vp.scaling_3d_scale = 1.0
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	match mode:
		"taa":
			vp.use_taa = true
		"fsr2":
			vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2
			vp.scaling_3d_scale = scale if scale < 1.0 else 0.67
		"msaa":
			vp.msaa_3d = Viewport.MSAA_4X
		"none":
			pass


func _world() -> void:
	var env := Environment.new()
	var sky := Sky.new()
	var pano := PanoramaSkyMaterial.new()
	var hdr := Image.load_from_file(asset_root + M.ambient.file)
	pano.panorama = ImageTexture.create_from_image(hdr)
	pano.energy_multiplier = float(M.ambient.intensity)
	sky.sky_material = pano
	sky.radiance_size = Sky.RADIANCE_SIZE_256
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_energy = 1.0
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.tonemap_exposure = 1.0
	env.tonemap_white = 1.0
	env.ssao_enabled = true
	env.ssao_radius = 0.6
	env.ssao_intensity = 1.6
	env.ssil_enabled = false
	env.glow_enabled = false
	env.fog_enabled = false
	env.volumetric_fog_enabled = false
	var we := WorldEnvironment.new()
	we.environment = env
	vp.add_child(we)

	var sun := DirectionalLight3D.new()
	var to_sun := _v3(M.sun.to_sun).normalized()
	sun.look_at_from_position(Vector3.ZERO, -to_sun, Vector3.FORWARD if absf(to_sun.y) > 0.99 else Vector3.UP)
	var sc = M.sun.colour
	sun.light_color = Color(sc[0], sc[1], sc[2]).linear_to_srgb()   # the layout is linear; Godot reads light colours as sRGB
	sun.light_energy = float(M.sun.irradiance)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 45.0
	sun.shadow_blur = 1.5
	sun.light_angular_distance = 0.53
	vp.add_child(sun)

	cam = Camera3D.new()
	var cm = M.camera
	cam.position = _v3(cm.position)
	cam.rotation_degrees = Vector3(cm.pitch_deg, cm.yaw_deg, 0)
	cam.keep_aspect = Camera3D.KEEP_WIDTH
	cam.fov = cm.hfov_deg
	cam.near = cm.near
	cam.far = cm.far
	cam.current = true
	vp.add_child(cam)

	var quad := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(2, 2)
	quad.mesh = qm
	var wm := ShaderMaterial.new()
	wm.shader = load("res://shaders/water.gdshader")
	quad.material_override = wm
	quad.extra_cull_margin = 16384.0
	quad.custom_aabb = AABB(Vector3(-1e5, -1e5, -1e5), Vector3(2e5, 2e5, 2e5))
	quad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	cam.add_child(quad)
	quad.position = Vector3(0, 0, -1)


func _template(rel: String) -> Node3D:
	if loaded.has(rel):
		return loaded[rel]
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	var err := doc.append_from_file(asset_root + rel, st)
	if err != OK:
		push_error("gltf load failed %s: %d" % [rel, err])
		return null
	var n: Node3D = doc.generate_scene(st)
	loaded[rel] = n
	return n


func _reef_material(src: Material, tint: Vector3) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/reef.gdshader")
	if src is BaseMaterial3D:
		var b: BaseMaterial3D = src
		if b.albedo_texture:
			m.set_shader_parameter("albedo_tex", b.albedo_texture)
		m.set_shader_parameter("albedo_factor", Vector4(b.albedo_color.r, b.albedo_color.g, b.albedo_color.b, 1))
		if b.normal_enabled and b.normal_texture:
			m.set_shader_parameter("normal_tex", b.normal_texture)
			m.set_shader_parameter("has_normal", true)
		if b.roughness_texture:
			m.set_shader_parameter("orm_tex", b.roughness_texture)
		if b.ao_enabled and b.ao_texture:
			m.set_shader_parameter("has_ao", true)
		m.set_shader_parameter("roughness_factor", b.roughness)
	m.set_shader_parameter("tint", tint)
	m.set_shader_parameter("specular_f0", float(M.materials.specular_f0))
	return m


var _mat_cache := {}


func _apply_materials(n: Node, key: String, tint: Vector3) -> void:
	if n is MeshInstance3D:
		var mi: MeshInstance3D = n
		for s in mi.mesh.get_surface_count():
			var ck := "%s/%s/%d" % [key, mi.name, s]
			if not _mat_cache.has(ck):
				_mat_cache[ck] = _reef_material(mi.mesh.surface_get_material(s), tint)
			mi.set_surface_override_material(s, _mat_cache[ck])
	for c in n.get_children():
		_apply_materials(c, key, tint)


func _objects() -> void:
	var root := Node3D.new()
	vp.add_child(root)
	var rt = M.materials.rock_tint
	var st = M.materials.sand_tint
	for o in M.objects:
		var t := _template(o.asset)
		if t == null:
			continue
		var n: Node3D = t.duplicate()
		var tint := Vector3.ONE
		if o.get("role") == "rock":
			tint = Vector3(rt[0], rt[1], rt[2])
		elif o.get("role") == "sand":
			tint = Vector3(st[0], st[1], st[2])
		_apply_materials(n, o.asset, tint)
		var holder := Node3D.new()
		holder.transform = _xf(o.godot)
		holder.add_child(n)
		root.add_child(holder)


func _first_mesh(n: Node) -> MeshInstance3D:
	if n is MeshInstance3D:
		return n
	for c in n.get_children():
		var r := _first_mesh(c)
		if r:
			return r
	return null


func _schools() -> void:
	var fm = M.fish_model
	var t := _template(fm.file)
	var src := _first_mesh(t)
	var mesh: Mesh = src.mesh
	var smat := mesh.surface_get_material(0) as BaseMaterial3D
	# the fish's own transform inside its glTF scene (normally identity)
	var local := src.global_transform if src.is_inside_tree() else src.transform
	for s in M.schools:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_custom_data = true
		mm.mesh = mesh
		mm.instance_count = int(s.count)
		var sx := _xf(s.godot)
		for i in s.instances.size():
			var r = s.instances[i]
			var scale: float = float(r[5]) / float(fm.length)
			var xf := Transform3D(sx.basis.scaled_local(Vector3.ONE * scale), sx * Vector3(r[0], r[1], r[2])) * local
			mm.set_instance_transform(i, xf)
			mm.set_instance_custom_data(i, Color(r[3], r[4], r[5], 0))
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.custom_aabb = AABB(Vector3(-60, -20, -60), Vector3(120, 40, 120))
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/fish.gdshader")
		if smat:
			if smat.albedo_texture:
				m.set_shader_parameter("albedo_tex", smat.albedo_texture)
			if smat.normal_enabled and smat.normal_texture:
				m.set_shader_parameter("normal_tex", smat.normal_texture)
				m.set_shader_parameter("has_normal", true)
			if smat.roughness_texture:
				m.set_shader_parameter("orm_tex", smat.roughness_texture)
		m.set_shader_parameter("span_m", float(s.span_m))
		m.set_shader_parameter("speed_mps", float(s.speed_mps))
		m.set_shader_parameter("school_phase", float(s.phase))
		m.set_shader_parameter("model_length", float(fm.length))
		m.set_shader_parameter("head_z", float(fm.head_z))
		mi.material_override = m
		vp.add_child(mi)


func _save(path: String) -> void:
	var img := vp.get_texture().get_image()
	img.save_png(path)


func _run() -> void:
	var mode: String = args.get("mode", "still")
	var out: String = args["out"].rstrip("/") + "/"
	DirAccess.make_dir_recursive_absolute(out)
	var warm := int(args.get("warmup", "90"))
	for i in warm:
		await RenderingServer.frame_post_draw
	var rid := vp.get_viewport_rid()
	match mode:
		"still":
			_save(out + "still.png")
		"frames":
			var n := int(args.get("frames", "60"))
			for i in n:
				await RenderingServer.frame_post_draw
				_save(out + "f%05d.png" % i)
		"bench":
			var n := int(args.get("frames", "600"))
			var gpu := PackedFloat64Array()
			var cpu := PackedFloat64Array()
			var t0 := Time.get_ticks_usec()
			for i in n:
				await RenderingServer.frame_post_draw
				gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(rid))
				cpu.append(RenderingServer.viewport_get_measured_render_time_cpu(rid))
			var wall := (Time.get_ticks_usec() - t0) / 1e6
			var f := FileAccess.open(out + "bench.json", FileAccess.WRITE)
			f.store_string(JSON.stringify({"gpu_ms": gpu, "cpu_ms": cpu, "wall_s": wall, "frames": n,
					"size": [vp.size.x, vp.size.y], "aa": args.get("aa", "taa"),
					"adapter": RenderingServer.get_video_adapter_name()}))
			f.close()
	print("AQUARIUM_DONE ", mode, " ", out)
	get_tree().quit(0)
