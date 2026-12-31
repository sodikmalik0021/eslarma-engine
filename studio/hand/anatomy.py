"""Anatomy look (owner 2026-12-31): show a person, the camera goes into the body and shows the organ in its place
with the vessels and the neighbouring organs. A faceless glass figure (no face, nothing private is ever shown).
    python anatomy.py <spec.json> <first_frame> <last_frame> <outdir> [res_percent]
spec: {"fps":24, "shots":[{"t0":0,"t1":1.6,"cam":"enter"|"kidney_back"|"kidney_drop"|"chest"|"none", "glow":["kidneys"]}, ...]}
"""
import bpy, bmesh, math, sys, os, json
from mathutils import Vector

SPEC = json.load(open(sys.argv[1])); OUT = sys.argv[4]
FRAMES = [int(x) for x in open(sys.argv[3]).read().split()] if sys.argv[2] == "list" else list(range(int(sys.argv[2]), int(sys.argv[3]) + 1))
RES = int(sys.argv[5]) if len(sys.argv) > 5 else 50
FPS = SPEC.get("fps", 24)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 24; sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 24
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, RES; sc.render.fps = FPS
sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "Medium Contrast"
sc.render.image_settings.file_format = "PNG"; sc.render.film_transparent = False
W = bpy.data.worlds.new("w"); sc.world = W; W.use_nodes = True

# ---------- materials ----------
def principled(col, rough=.45, sss=0, coat=0, emit=None, es=0):
    m = bpy.data.materials.new("m"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Coat Weight"].default_value = coat
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (1, .35, .25); b.inputs["Subsurface Scale"].default_value = .01
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    return m
def noisy(m, scale=40, strength=.3, dark=.7):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links; base = b.inputs["Base Color"].default_value[:3]
    t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = 10
    rp = nt.nodes.new("ShaderNodeValToRGB"); rp.color_ramp.elements[0].color = (*[c * dark for c in base], 1); rp.color_ramp.elements[1].color = (*base, 1)
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength
    L.new(t.outputs[0], rp.inputs[0]); L.new(rp.outputs[0], b.inputs["Base Color"]); L.new(t.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m
def glass_skin():
    """x-ray glass: transparent face-on, glowing pale blue at the edges"""
    m = bpy.data.materials.new("skin"); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    for n in list(N): N.remove(n)
    out = N.new("ShaderNodeOutputMaterial"); mix = N.new("ShaderNodeMixShader"); tr = N.new("ShaderNodeBsdfTransparent"); em = N.new("ShaderNodeEmission")
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = .32; ramp = N.new("ShaderNodeMath"); ramp.operation = "POWER"; ramp.inputs[1].default_value = 1.6
    fade = N.new("ShaderNodeValue"); fade.name = "fade"; fade.outputs[0].default_value = 1; mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    em.inputs["Color"].default_value = (.55, .8, 1, 1); em.inputs["Strength"].default_value = 2.2
    L.new(lw.outputs["Facing"], ramp.inputs[0]); L.new(ramp.outputs[0], mul.inputs[0]); L.new(fade.outputs[0], mul.inputs[1]); L.new(mul.outputs[0], mix.inputs[0])
    L.new(tr.outputs[0], mix.inputs[1]); L.new(em.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0]);
    return m
SKIN = glass_skin()
M = {"lung": noisy(principled((.7, .3, .32), .55, sss=.3), 60, .3, .7), "heart": noisy(principled((.55, .06, .06), .35, sss=.2, coat=.3), 30, .3),
     "liver": noisy(principled((.33, .08, .05), .3, sss=.15, coat=.4), 25, .2), "stomach": noisy(principled((.75, .38, .35), .45, sss=.3), 40, .3),
     "gut": noisy(principled((.78, .45, .4), .45, sss=.3), 50, .35), "kidney": noisy(principled((.32, .035, .03), .38, sss=.08, coat=.3), 30, .25),
     "artery": principled((.75, .05, .05), .3, coat=.3), "vein": principled((.12, .22, .65), .3, coat=.3), "ureter": principled((.9, .78, .55), .4, sss=.2),
     "bone": noisy(principled((.93, .9, .82), .5), 30, .2, .85), "glow": principled((1, .3, .2), .3, emit=(1, .25, .15), es=0),
     "drop": principled((1, .9, .45), .1, emit=(1, .85, .3), es=6)}

def smooth(o, lv=2):
    for p in o.data.polygons: p.use_smooth = True
    if lv: s = o.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = lv
    return o
def blob(loc, size, mat, rot=(0, 0, 0), deform=None, seg=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1, location=loc, rotation=rot); o = bpy.context.object
    if deform:
        for v in o.data.vertices: v.co = Vector(deform(*v.co))
    o.scale = size; o.data.materials.append(mat); return smooth(o, 1)
def tube(pts, r, mat):
    cu = bpy.data.curves.new("c", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 4; cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for p, q in zip(sp.bezier_points, pts): p.co = q; p.handle_left_type = p.handle_right_type = "AUTO"
    o = bpy.data.objects.new("t", cu); sc.collection.objects.link(o); cu.materials.append(mat); return o

# ---------- the faceless figure (skin modifier mannequin) ----------
def figure():
    me = bpy.data.meshes.new("body"); o = bpy.data.objects.new("body", me); sc.collection.objects.link(o)
    bm = bmesh.new(); V = {}
    pts = {"pelvis": (0, 0, .98), "waist": (0, 0, 1.12), "chest": (0, 0, 1.32), "neck": (0, 0, 1.52), "head": (0, 0, 1.6),
           "shL": (.2, 0, 1.45), "elL": (.3, .02, 1.17), "haL": (.34, 0, .92), "shR": (-.2, 0, 1.45), "elR": (-.3, .02, 1.17), "haR": (-.34, 0, .92),
           "hiL": (.1, 0, .93), "knL": (.12, -.01, .52), "ftL": (.13, .03, .07), "hiR": (-.1, 0, .93), "knR": (-.12, -.01, .52), "ftR": (-.13, .03, .07)}
    for k, p in pts.items(): V[k] = bm.verts.new(p)
    for a, b in [("pelvis", "waist"), ("waist", "chest"), ("chest", "neck"), ("neck", "head"), ("chest", "shL"), ("shL", "elL"), ("elL", "haL"), ("chest", "shR"), ("shR", "elR"), ("elR", "haR"),
                 ("pelvis", "hiL"), ("hiL", "knL"), ("knL", "ftL"), ("pelvis", "hiR"), ("hiR", "knR"), ("knR", "ftR")]: bm.edges.new((V[a], V[b]))
    bm.to_mesh(me); bm.free(); sk = o.modifiers.new("sk", "SKIN"); rad = {"pelvis": (.17, .11), "waist": (.14, .1), "chest": (.17, .11), "neck": (.05, .05), "head": (.05, .05),
           "shL": (.06, .06), "elL": (.045, .045), "haL": (.035, .035), "shR": (.06, .06), "elR": (.045, .045), "haR": (.035, .035), "hiL": (.08, .08), "knL": (.055, .055), "ftL": (.04, .04),
           "hiR": (.08, .08), "knR": (.055, .055), "ftR": (.04, .04)}
    for i, k in enumerate(pts): o.data.skin_vertices[0].data[i].radius = rad[k]
    o.data.skin_vertices[0].data[0].use_root = True
    s = o.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = 2; o.data.materials.append(SKIN)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=1, location=(0, 0, 1.72)); h = bpy.context.object; h.scale = (.095, .11, .125); smooth(h, 1); h.data.materials.append(SKIN)
    return [o, h]
BODY = figure()

# ---------- organs (body faces -y; the person's right side is -x) ----------
lungs = [blob((s * .085, .01, 1.36), (.075, .065, .13), M["lung"], deform=lambda x, y, z: (x, y, z - .25 * max(0, -z) ** 2)) for s in (-1, 1)]
heart = blob((.025, -.035, 1.31), (.05, .045, .06), M["heart"], rot=(0, .5, .3))
liver = blob((-.055, -.01, 1.19), (.11, .07, .055), M["liver"], rot=(0, -.25, 0), deform=lambda x, y, z: (x, y, z * (1 - .5 * x)))
stomach = blob((.07, -.03, 1.17), (.06, .04, .05), M["stomach"], rot=(0, .6, 0))
gut = tube([(-.07, -.05, 1.08), (.07, -.06, 1.07), (.08, -.06, 1.0), (-.08, -.06, 1.0), (-.07, -.06, .94), (.06, -.06, .93)], .025, M["gut"])
def kidney(x, flip):
    def d(px, py, pz): px *= .55; py *= .38; px -= .17 * math.exp(-(pz * pz) / .07) * max(0, px + .25) * 1.6; return (px * flip, py, pz)
    return blob((x, .055, 1.1), (.05, .05, .055), M["kidney"], deform=d)
kL, kR = kidney(.075, -1), kidney(-.075, 1)   # inner side (hilum) faces the spine
spine = []
for i in range(16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=.022, depth=.024, location=(0, .085, .98 + i * .032)); v = bpy.context.object; v.data.materials.append(M["bone"]); smooth(v, 1); spine.append(v)
aorta = tube([(.01, .04, 1.45), (.012, .04, 1.25), (.012, .045, 1.05), (.012, .045, .96)], .009, M["artery"])
cava = tube([(-.016, .035, 1.4), (-.018, .04, 1.2), (-.018, .045, 1.05), (-.018, .045, .96)], .011, M["vein"])
renal = [tube([(.012, .045, 1.105), (.04, .05, 1.108), (.06, .055, 1.1)], .004, M["artery"]), tube([(-.018, .045, 1.095), (-.04, .05, 1.096), (-.06, .055, 1.09)], .005, M["vein"]),
         tube([(.012, .045, 1.112), (-.03, .05, 1.115), (-.06, .055, 1.112)], .004, M["artery"]), tube([(-.018, .045, 1.09), (.03, .05, 1.088), (.06, .055, 1.085)], .005, M["vein"])]
ureters = [tube([(s * .055, .05, 1.07), (s * .05, .04, 1.0), (s * .035, .02, .93)], .0035, M["ureter"]) for s in (1, -1)]
drop = blob((.055, .05, 1.07), (.007, .007, .009), M["drop"]); drop.hide_render = True
ORG = lungs + [heart, liver, stomach, gut, kL, kR, aorta, cava] + spine + renal + ureters


# ---------- head and nerves (lesson 0124 / 0122) ----------
M.update({"brain": noisy(principled((.82, .5, .5), .5, sss=.3), 90, .9, .7), "eyewhite": principled((.95, .95, .93), .2, coat=.8),
          "iris": principled((.25, .45, .35), .3, emit=(.3, .7, .5), es=0), "pupil": principled((.02, .02, .02), .2), "nerve": principled((1, .85, .3), .4, emit=(1, .8, .25), es=0),
          "cochlea": principled((.95, .8, .62), .35, sss=.2, emit=(1, .7, .3), es=0), "cart": principled((.9, .86, .8), .45, emit=(.6, .8, 1), es=0), "hair": noisy(principled((.16, .1, .06), .55, coat=.3), 400, .6, .45)})
brain = blob((0, .01, 1.75), (.072, .085, .06), M["brain"], deform=lambda x, y, z: (x, y, z - .25 * max(0, -z) ** 2))
eyes = []
for s in (-1, 1):
    e = blob((s * .033, -.075, 1.70), (.0125, .0125, .0125), M["eyewhite"], seg=32)
    ir = blob((s * .033, -.087, 1.70), (.0065, .0015, .0065), M["iris"], seg=24); pu = blob((s * .033, -.0885, 1.70), (.003, .0008, .003), M["pupil"], seg=16)
    on = tube([(s * .033, -.062, 1.70), (s * .02, -.03, 1.705), (0, -.005, 1.71)], .0025, M["nerve"]); eyes += [e, ir, pu, on]
coch = []
for s in (-1, 1):
    pts = [(s * (.075 + .004 * math.cos(a)) , .012 + (.004 + .0022 * a / 6.28) * math.sin(a), 1.695 + (.004 + .0022 * a / 6.28) * math.cos(a)) for a in [i * .45 for i in range(30)]]
    pts = [(s * .078, .012 + (.0025 + .0011 * a) * math.sin(a), 1.695 + (.0025 + .0011 * a) * math.cos(a)) for a in [i * .5 for i in range(28)]]
    coch.append(tube(pts, .0016, M["cochlea"])); coch.append(tube([(s * .1, 0, 1.69), (s * .09, .006, 1.692), (s * .08, .012, 1.695)], .003, M["cochlea"]))
trachea = tube([(0, -.04, 1.6), (0, -.035, 1.5), (0, -.02, 1.42), (0, -.01, 1.39)], .011, M["cart"])
bronchi = [tube([(0, -.01, 1.39), (s * .03, 0, 1.37), (s * .06, .005, 1.36)], .006, M["cart"]) for s in (-1, 1)]
def nerve_paths():
    P = [[(0, .07, 1.62), (0, .075, 1.3), (0, .075, .98)]]
    for s in (-1, 1):
        P += [[(0, .07, 1.47), (s * .12, .02, 1.46), (s * .2, 0, 1.45), (s * .3, .02, 1.17), (s * .34, 0, .92)],
              [(0, .075, .98), (s * .06, .03, .93), (s * .11, 0, .75), (s * .12, -.01, .52), (s * .13, .02, .1)],
              [(0, .075, 1.2), (s * .08, 0, 1.18), (s * .14, -.02, 1.12)], [(0, .075, 1.35), (s * .09, -.01, 1.36), (s * .15, -.02, 1.32)],
              [(s * .34, 0, .92), (s * .345, -.01, .88)], [(s * .34, 0, .92), (s * .33, .01, .87)], [(s * .13, .02, .1), (s * .13, -.05, .06)]]
    for k in range(7):   # small nerves of the scalp: they end under the skin, never in the hair
        u = -1.2 + k * .4; P.append([(0, .02, 1.8), (.06 * math.sin(u), .06 * math.cos(u) + .01, 1.83), (.088 * math.sin(u), .1 * math.cos(u) + .005, 1.8)])
    return P
nerves = [tube(pts, .007, M["nerve"]) for pts in nerve_paths()]
def hair_obj():
    """hair as a soft cap of short strands' volume (owner: details, no sticks): a shell over the skull, open at the face"""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=40, radius=1, location=(0, 0, 1.72)); o = bpy.context.object
    bm = bmesh.new(); bm.from_mesh(o.data)
    kill = [v for v in bm.verts if v.co.z < -.05 or (v.co.y < -.35 and v.co.z < .55) or (abs(v.co.x) > .8 and v.co.z < .2)]
    bmesh.ops.delete(bm, geom=kill, context="VERTS"); bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.04); bm.to_mesh(o.data); bm.free()
    o.scale = (.101, .117, .131); o.data.materials.append(M["hair"]); return smooth(o, 1)
hair = hair_obj()
HEAD = [brain] + eyes + coch + [trachea] + bronchi
ORG += HEAD + nerves + [hair]

# light: bright clinical
bg = W.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (.62, .74, .9, 1); bg.inputs["Strength"].default_value = .7
def area(loc, energy, size=2, col=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc); l = bpy.context.object; l.data.energy = energy; l.data.size = size; l.data.color = col
    d = Vector((0, 0, 1.15)) - l.location; l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); return l
area((1.5, -2.5, 2.2), 130); area((-2, -1.5, 1.6), 60, 3, (.85, .92, 1)); area((0, 2.5, 2), 100, 2, (1, .95, .9))
camd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", camd); sc.collection.objects.link(cam); sc.camera = cam; camd.lens = 50; camd.clip_start = .005
camd.dof.use_dof = True; camd.dof.aperture_fstop = 2.8

def look(pos, tgt): cam.location = Vector(pos); cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler(); camd.dof.focus_distance = (Vector(tgt) - cam.location).length
def lerp(a, b, f): return tuple(x + (y - x) * f for x, y in zip(a, b))
def ez(f): f = max(0, min(1, f)); return f * f * (3 - 2 * f)
skin_fade = SKIN.node_tree.nodes["fade"].outputs[0]
G = {}

def place(t):
    sh = next((s for s in SPEC["shots"] if s["t0"] <= t < s["t1"]), SPEC["shots"][-1]); f = (t - sh["t0"]) / max(.01, sh["t1"] - sh["t0"]); kind = sh["cam"]
    glow = 0.0; drop.hide_render = True; G.clear()
    for o in BODY + ORG: o.hide_render = False
    if kind == "enter":     # the whole person, then the camera goes in to the kidneys
        e = ez(f * 1.15); look(lerp((0, -3.3, 1.15), (.0, -.55, 1.1), e), lerp((0, 0, 1.1), (0, .05, 1.1), e)); skin_fade.default_value = 1 - .6 * e; glow = ez((f - .55) / .45)
    elif kind == "kidney_back":  # from behind: kidneys either side of the spine, with their vessels
        a = -.5 + .5 * f; look((.55 * math.sin(a), .65 * math.cos(a) + .1, 1.13), (0, .05, 1.1)); skin_fade.default_value = .35; glow = .6
    elif kind == "kidney_drop":  # one kidney close, a drop runs down the ureter every 1.2 s
        look(lerp((.2, .38, 1.12), (.16, .32, 1.09), f), (.06, .05, 1.07)); skin_fade.default_value = .2; glow = .35
        u = ((t - sh["t0"]) % 1.2) / 1.2; drop.hide_render = False; drop.location = lerp((.055, .05, 1.07), (.05, .04, 1.0), min(1, u * 1.6)) if u < .62 else lerp((.05, .04, 1.0), (.035, .02, .93), (u - .62) / .38)
    elif kind == "head_enter":   # whole person, then into the head (brain, eyes, ears)
        e = ez(f * 1.15); look(lerp((1.2, -3.0, 1.5), (.32, -.22, 1.73), e), lerp((0, 0, 1.2), (0, -.01, 1.71), e)); skin_fade.default_value = 1 - .55 * e; G["brain"] = .5 * e
    elif kind == "eyes":         # both eyes from the side, the optic nerves going back to the brain
        a = .55 + .2 * f; look((.33 * math.sin(a), -.33 * math.cos(a), 1.72), (0, -.05, 1.70)); skin_fade.default_value = .5; G["eye"] = 1
    elif kind == "eye_one":      # one eye covered: it goes dark
        look((.3, -.2, 1.72), (.02, -.06, 1.70)); skin_fade.default_value = .5; G["eye"] = 1; G["one"] = ez(f * 3)
    elif kind == "ear":          # the inner ear (cochlea) glows
        look(lerp((.32, .06, 1.72), (.24, .05, 1.71), f), (.08, .01, 1.695)); skin_fade.default_value = .45; G["ear"] = 1
    elif kind == "brain":
        a = -.4 + .6 * f; look((.32 * math.sin(a), -.32 * math.cos(a), 1.9), (0, .01, 1.75)); skin_fade.default_value = .45; G["brain"] = 1
    elif kind == "throat":       # speaking: the windpipe and voice box
        look(lerp((.36, -.18, 1.58), (.3, -.14, 1.54), f), (0, -.03, 1.52)); skin_fade.default_value = .5; G["throat"] = 1
    elif kind == "nerves":       # the nervous system lights up (organs dimmed so the nerves read), a signal runs along it
        a = -.25 + .5 * f; look((1.6 * math.sin(a), -1.6 * math.cos(a), 1.3), (0, 0, 1.15)); skin_fade.default_value = .55; G["nerve"] = 1.2 + .8 * math.sin(t * 5) ** 2
        for o in ORG:
            if o not in nerves and o not in spine and o is not brain: o.hide_render = True
    elif kind == "hair":         # head from behind and above: the hair has no nerves, the nerves stop under the skin
        a = .35 * f - .2; look((.55 * math.sin(a), .55 * math.cos(a), 1.95), (0, 0, 1.72)); skin_fade.default_value = .7; G["nerve"] = 1.0; G["brain"] = .3
    elif kind == "figure":   # the whole person from outside, slow turn (walking calmly, the body as a whole)
        a = -.35 + .7 * f; look((3.0 * math.sin(a), -3.0 * math.cos(a), 1.15), (0, 0, 1.0)); skin_fade.default_value = 1
    elif kind == "chest":
        look(lerp((.25, -.9, 1.35), (.15, -.6, 1.3), f), (0, 0, 1.3)); skin_fade.default_value = .4
    else:                   # "none": text only (owner: private places are never shown)
        for o in BODY + ORG: o.hide_render = True
    for k in (kL, kR):
        b = k.data.materials[0].node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = (1, .3, .15, 1); b.inputs["Emission Strength"].default_value = 1.6 * glow
    def em(m, v, col=None):
        b = M[m].node_tree.nodes["Principled BSDF"]; b.inputs["Emission Strength"].default_value = v
        if col: b.inputs["Emission Color"].default_value = (*col, 1)
    em("brain", 1.2 * G.get("brain", 0), (1, .45, .5)); em("iris", 2.5 * G.get("eye", 0) * (1 - G.get("one", 0) * .5)); em("cochlea", 2.0 * G.get("ear", 0)); em("cart", 1.5 * G.get("throat", 0)); em("nerve", 3.0 * G.get("nerve", 0))
    if kind in ("eyes", "eye_one", "ear", "brain", "throat"): hair.hide_render = True
    if G.get("one", 0) > .5: eyes[5].hide_render = eyes[6].hide_render = True   # the covered eye: no light comes in

os.makedirs(OUT, exist_ok=True)
for fr in FRAMES:
    place(fr / FPS); sc.render.filepath = os.path.join(OUT, f"f{fr:05d}.png"); bpy.ops.render.render(write_still=True); print("DONE", fr, flush=True)
