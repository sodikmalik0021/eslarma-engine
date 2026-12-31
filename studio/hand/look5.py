"""Five realistic looks for one lesson opening (kidneys -> a drop -> the bladder), rendered by Blender Cycles (bpy).
    python look5.py <look 1..5> <first_frame> <last_frame> <outdir>
Shots on a 24 fps clock (seconds): 0-1.6 two kidneys, 1.6-6.5 one kidney gives a drop, 6.5-end the bladder fills.
"""
import bpy, math, sys, os, random
from mathutils import Vector

LOOK, F0, F1, OUT = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
FPS, DUR = 24, 10.4
S1, S2 = 1.6, 6.5   # shot changes
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 16; sc.render.resolution_percentage = 50; sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8; sc.cycles.transmission_bounces = 8; sc.cycles.caustics_reflective = False
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920; sc.render.fps = FPS
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.image_settings.file_format = "PNG"
W = bpy.data.worlds.new("w"); sc.world = W; W.use_nodes = True

def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; return m, m.node_tree.nodes["Principled BSDF"], m.node_tree
def mat(col, rough=.4, metal=0, trans=0, ior=1.45, sss=0, coat=0, alpha=1):
    m, b, _ = node_mat("m"); b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = trans; b.inputs["IOR"].default_value = ior; b.inputs["Coat Weight"].default_value = coat
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (1, .3, .2); b.inputs["Subsurface Scale"].default_value = .05
    b.inputs["Alpha"].default_value = alpha; return m
def bumpy(m, scale=18, strength=.25, dark=.75):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links
    t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = 10
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; L.new(t.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    base = b.inputs["Base Color"].default_value[:3]; rp = nt.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (*[c * dark for c in base], 1); rp.color_ramp.elements[1].color = (*base, 1)
    L.new(t.outputs[0], rp.inputs[0]); L.new(rp.outputs[0], b.inputs["Base Color"]); return m
def wood(m):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links
    co = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.2, 18, 1.2)
    w = nt.nodes.new("ShaderNodeTexNoise"); w.inputs["Scale"].default_value = 4; w.inputs["Detail"].default_value = 12; w.inputs["Distortion"].default_value = 1.5
    rp = nt.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (.25, .12, .05, 1); rp.color_ramp.elements[1].color = (.55, .32, .15, 1)
    L.new(co.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], w.inputs["Vector"]); L.new(w.outputs[0], rp.inputs[0]); L.new(rp.outputs[0], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .15; L.new(w.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m
def marble(m):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links
    t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 2.5; t.inputs["Detail"].default_value = 14; t.inputs["Distortion"].default_value = 4
    rp = nt.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].position = .48; rp.color_ramp.elements[1].position = .52
    rp.color_ramp.elements[0].color = (.92, .9, .86, 1); rp.color_ramp.elements[1].color = (.55, .52, .5, 1)
    L.new(t.outputs[0], rp.inputs[0]); L.new(rp.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .18; return m
def smooth(o, sub=2):
    for p in o.data.polygons: p.use_smooth = True
    if sub: o.modifiers.new("s", "SUBSURF").levels = sub; o.modifiers["s"].render_levels = sub
    return o
def add(o, m): o.data.materials.append(m); return o
def kidney(name, loc, flip, m, size=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=1, location=(0, 0, 0)); o = bpy.context.object; o.name = name
    for v in o.data.vertices:
        x, y, z = v.co; x *= .56; y *= .36; z *= 1.0
        x -= .17 * math.exp(-(z * z) / .07) * max(0, x + .25) * 1.6   # the hilum: the bean's inner notch
        x += .08 * (1 - z * z)
        v.co = Vector((x * flip, y, z))
    o.scale = (size, size, size); o.location = loc; smooth(o, 1); add(o, m); return o
def tube(points, r, m):
    cu = bpy.data.curves.new("c", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 6
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(points) - 1)
    for p, q in zip(sp.bezier_points, points): p.co = q; p.handle_left_type = p.handle_right_type = "AUTO"
    o = bpy.data.objects.new("t", cu); bpy.context.collection.objects.link(o); cu.materials.append(m); return o
def drop_obj(m, s=.12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=s); o = bpy.context.object
    for v in o.data.vertices:
        if v.co.z > 0: v.co.x *= 1 - .75 * (v.co.z / s) ** 1.4; v.co.y *= 1 - .75 * (v.co.z / s) ** 1.4; v.co.z *= 1.6
    smooth(o, 1); add(o, m); return o
def bladder(m_wall, m_liq):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=.9); w = bpy.context.object
    for v in w.data.vertices: v.co.z *= .95; v.co.z += -.15 * math.exp(-((v.co.z + .9) ** 2) / .05)
    smooth(w, 1); add(w, m_wall)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=48, radius=.84); l = bpy.context.object; smooth(l, 1); add(l, m_liq)
    bpy.ops.mesh.primitive_cube_add(size=2); cut = bpy.context.object; cut.hide_render = True; cut.hide_viewport = True
    bo = l.modifiers.new("b", "BOOLEAN"); bo.object = cut; bo.operation = "INTERSECT"
    return w, l, cut

# ---------- the set and the light for each look ----------
def world_color(col, strength=1.0):
    bg = W.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (*col, 1); bg.inputs["Strength"].default_value = strength
def area(loc, rot, size, energy, col=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc, rotation=rot); l = bpy.context.object; l.data.size = size; l.data.energy = energy; l.data.color = col; return l
def look_at(o, target):
    d = Vector(target) - o.location; o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
def plane(size, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc, rotation=rot); o = bpy.context.object; add(o, m); return o
def sweep(m):  # infinite studio backdrop
    bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object; me = o.data
    import bmesh; bm = bmesh.new(); prof = [(0, -8, 0)] + [(0, 3 + 2 * math.sin(a), 2 - 2 * math.cos(a)) for a in [i / 12 * math.pi / 2 for i in range(13)]] + [(0, 5, 12)]
    vs = [[bm.verts.new((x, y, z)) for (_, y, z) in prof] for x in (-15, 15)]
    for i in range(len(prof) - 1): bm.faces.new((vs[0][i], vs[1][i], vs[1][i + 1], vs[0][i + 1]))
    bm.to_mesh(me); bm.free(); smooth(o, 0); add(o, m); o.location.z = -1.45; return o

KID = (.26, .04, .03); kid_m = bumpy(mat(KID, .42, sss=.08, coat=.15), 22, .2, .65)
uret_m = mat((.85, .62, .35), .35, sss=.3)
water_m = mat((.85, .93, 1), .02, trans=1, ior=1.33)
wall_m = mat((.95, .72, .68), .25, trans=.75, ior=1.38, sss=.3)
liq_m = mat((.98, .88, .35), .05, trans=.9, ior=1.33)
if LOOK == 4:  # clay: everything modelled in plasticine
    kid_m = bumpy(mat((.78, .2, .18), .75, sss=.15), 60, .5, .85); uret_m = bumpy(mat((.95, .72, .3), .75), 60, .5, .85)
    water_m = bumpy(mat((.35, .65, .95), .5, sss=.1), 50, .4, .9); wall_m = bumpy(mat((.98, .78, .74), .7), 50, .4, .9); liq_m = bumpy(mat((.98, .85, .3), .55), 50, .4, .9)

if LOOK == 1:   # bright studio, white sweep, soft shadows
    world_color((1, 1, 1), .6); sweep(mat((.92, .92, .93), .6)); area((3, -3, 4), (math.radians(50), 0, math.radians(45)), 5, 900); area((-4, -2, 3), (math.radians(60), 0, math.radians(-60)), 6, 400); area((0, 4, 5), (math.radians(-40), 0, 0), 4, 300)
elif LOOK == 2:  # clinical: glossy white floor, cool rim light, blue-white haze
    world_color((.78, .87, 1), .8); plane(40, (0, 0, -1.3), mat((.95, .97, 1), .08, coat=1)); area((0, 3, 3), (math.radians(-45), 0, 0), 4, 900, (.7, .85, 1)); area((3, -3, 2), (math.radians(60), 0, math.radians(45)), 3, 500); area((-3, -2, 1), (math.radians(70), 0, math.radians(-55)), 3, 300, (.8, .9, 1))
elif LOOK == 3:  # warm desk, morning sun through a window
    world_color((.9, .75, .6), .35); plane(30, (0, 0, -1.3), wood(mat((.5, .3, .15), .45))); plane(30, (0, 6, 5), mat((.85, .78, .68), .8), (math.radians(90), 0, 0))
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(55), 0, math.radians(-35))); s = bpy.context.object; s.data.energy = 4.5; s.data.color = (1, .82, .6); s.data.angle = math.radians(3)
    area((-3, -4, 3), (math.radians(60), 0, math.radians(-40)), 6, 250, (.9, .9, 1))
elif LOOK == 4:  # clay set: pastel card backdrop
    world_color((1, .95, .9), .7); sweep(bumpy(mat((.98, .83, .7), .85), 8, .2, .95)); area((3, -3, 4), (math.radians(50), 0, math.radians(45)), 4, 700, (1, .95, .88)); area((-4, -2, 3), (math.radians(60), 0, math.radians(-60)), 6, 300)
else:            # museum: marble plinth, glass bell jar, spotlight
    world_color((.95, .92, .86), .5); plane(40, (0, 0, -2.3), marble(mat((.9, .9, .88)))); plane(40, (0, 7, 5), mat((.93, .9, .84), .9), (math.radians(90), 0, 0))
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.6, depth=1, location=(0, 0, -1.8)); add(smooth(bpy.context.object, 0), marble(mat((.9, .9, .88))))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=1.5, location=(0, 0, -.2)); jar = bpy.context.object
    for v in jar.data.vertices:
        if v.co.z < 0: v.co.z = max(v.co.z * 1.5, -1.1)
    smooth(jar, 1); add(jar, mat((1, 1, 1), .01, trans=1, ior=1.5))
    bpy.ops.object.light_add(type="SPOT", location=(0, -1.5, 6)); sp = bpy.context.object; sp.data.energy = 3500; sp.data.spot_size = math.radians(40); sp.data.spot_blend = .5; look_at(sp, (0, 0, -.5))
    area((4, -4, 2), (math.radians(70), 0, math.radians(45)), 6, 300, (1, .93, .85))

# ---------- actors ----------
KS = .62 if LOOK == 5 else 1.0
kL = kidney("kL", (-.95, 0, .1), 1, kid_m, KS); kR = kidney("kR", (.95, 0, .1), -1, kid_m, KS)
uL = tube([(-.62, 0, .05), (-.4, 0, -.6), (-.12, 0, -1.2)], .05, uret_m); uR = tube([(.62, 0, .05), (.4, 0, -.6), (.12, 0, -1.2)], .05, uret_m)
uL.scale = uR.scale = (KS, KS, KS)
drops = [drop_obj(water_m if LOOK != 4 else water_m, .13) for _ in range(3)]
bw, bl, cut = bladder(wall_m, liq_m)
for o in (bw, bl): o.location = (0, 0, 0); o.scale = (KS * 1.1,) * 3 if LOOK == 5 else (1, 1, 1)
cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.lens = 50; cam_d.dof.use_dof = LOOK in (2, 3, 5); cam_d.dof.aperture_fstop = 2.2

def kf(o, path, frame, val):
    setattr(o, path, val); o.keyframe_insert(path, frame=frame)

def place(t):
    """put everything where it is at second t (the whole film is a function of time)"""
    show = lambda objs, on: [setattr(o, "hide_render", not on) for o in objs]
    clay_step = LOOK == 4
    if clay_step: t = math.floor(t * 12) / 12   # stop-motion: 12 poses a second
    if t < S1:     # two kidneys, slow push in
        show([kL, kR, uL, uR], True); show(drops + [bw, bl], False)
        f = t / S1; kL.location = (-.95 * KS, 0, .1); kR.location = (.95 * KS, 0, .1); kL.rotation_euler = kR.rotation_euler = (0, 0, .15 * math.sin(t))
        cam.location = Vector((0, -11.5 + 1.2 * f, .4)); look_at(cam, (0, 0, -.1)); cam_d.dof.focus_distance = (cam.location - Vector((0, 0, 0))).length
    elif t < S2:   # one kidney, a drop forms and falls every 1.2 s
        show([kL, uL], True); show([kR, uR, bw, bl], False)
        f = (t - S1) / (S2 - S1); kL.location = (0, 0, .5); kL.rotation_euler = (0, 0, .25 * math.sin(t * .6))
        uL.location = (.95 * KS, 0, .45)
        for i, d in enumerate(drops):
            ph = (t - S1 - i * .4) % 1.2 / 1.2; d.hide_render = t - S1 < i * .4
            d.location = (.83 * KS - .2 * ph, 0, .4 - 1.2 * KS - 2.8 * ph ** 1.6); sc_ = .55 + .45 * min(1, ph * 5); d.scale = (sc_, sc_, sc_ * (1 + .25 * ph))
        cam.location = Vector((1.4 * math.sin(f * .8), -9.5 + .9 * f, .1)); look_at(cam, (.3, 0, -.6)); cam_d.dof.focus_distance = (cam.location - Vector((0, 0, -.2))).length
    else:          # the bladder slowly fills
        show([bw, bl], True); show([kL, kR, uL, uR] + drops, False)
        f = (t - S2) / (DUR - S2); level = -.75 + 1.05 * min(1, f * 1.1)
        cut.location = (0, 0, level - 1); bw.rotation_euler = bl.rotation_euler = (0, 0, t * .2)
        cam.location = Vector((6.2 * math.sin(.6 + f * .5), -6.2 * math.cos(.6 + f * .5), .6)); look_at(cam, (0, 0, -.1)); cam_d.dof.focus_distance = (cam.location - Vector((0, 0, 0))).length

os.makedirs(OUT, exist_ok=True)
for fr in range(F0, F1 + 1):
    place(fr / FPS); sc.render.filepath = os.path.join(OUT, f"f{fr:05d}.png"); bpy.ops.render.render(write_still=True); print("DONE", fr, flush=True)
