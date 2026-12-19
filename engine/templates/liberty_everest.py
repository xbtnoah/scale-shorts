"""'How many Statues of Liberty to reach the top of Everest?'

One module, one shot per params["shot"]:
  globe_in   globe -> dive into New York
  nyc        the statue in the harbour, measured (93 m)
  globe_fly  pull out, spin the globe to the Himalaya, dive in
  everest    the mountain, measured (8,849 m)
  teleport   the statue appears at the foot of Everest: tiny
  stack      statues drop on top of each other, camera climbs with them
  short      95 statues: still 15 m short of the summit
  final      the 96th goes over the top

All sizes are real: statue 92.99 m ground-to-torch (NPS), Everest 8,848.86 m.
"""
import math

import bpy
from mathutils import Vector

from engine import core, scale
from engine.core import sec, empty, hex_rgba
from engine.scale import TOTAL_H, liberty, measure_bar, material

SUMMIT = 8848.86
NYC = (40.6892, -74.0445)
EVEREST = (27.9881, 86.9250)
STACK_AT = Vector((-11500.0, -5200.0, 0.0))   # flat plain beside the massif
N_FULL = 96
TO_PEAK = Vector((-STACK_AT.x, -STACK_AT.y, 0)).normalized()   # from tower towards Everest
SIDE = Vector((-TO_PEAK.y, TO_PEAK.x, 0))


def behind(back, up, side=0.0):
    """A point on the far side of the tower from Everest, so Everest is the backdrop."""
    return STACK_AT - TO_PEAK * back + SIDE * side + Vector((0, 0, up))


def aura(height_keys, width=90.0, t_on=None):
    """Thin glowing column hugging the tower so it reads in wide shots."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    a = bpy.context.active_object
    a.name = "Aura"
    a.data.transform(__import__("mathutils").Matrix.Translation((0, 0, 0.5)))
    a.location = STACK_AT
    a.data.materials.append(scale.glow("AuraGlow", "#FFD36A", 6))
    a.visible_shadow = False
    for t, h in height_keys:
        a.scale = (width, width, max(h, 1))
        a.keyframe_insert("scale", frame=sec(t))
    if t_on is not None:
        scale.visible(a, t_on=t_on)
    return a


# --------------------------------------------------------------------------- helpers

def cam_path(keys, lens=30, ease=True):
    """keys: [(t, cam_xyz, target_xyz), ...]  -> smooth camera move."""
    cam = core.camera(lens=lens)
    cam.data.clip_start = 1.0
    cam.data.clip_end = 400000
    tgt = empty("CamTarget", keys[0][2])
    tr = cam.constraints.new("TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    for t, c, g in keys:
        cam.location = c
        cam.keyframe_insert("location", frame=sec(t))
        tgt.location = g
        tgt.keyframe_insert("location", frame=sec(t))
    for o in (cam, tgt):
        for fc in core.fcurves(o):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    return cam, tgt


def lens_key(cam, pairs):
    for t, l in pairs:
        cam.data.lens = l
        cam.data.keyframe_insert("lens", frame=sec(t))


def ll(lat, lon, r):
    la, lo = math.radians(lat), math.radians(lon)
    return Vector((r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la)))


# --------------------------------------------------------------------------- globe

R = 100.0


def day_earth():
    import os
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R, segments=160, ring_count=80)
    e = bpy.context.active_object
    e.name = "Earth"
    for p in e.data.polygons:
        p.use_smooth = True
    m = bpy.data.materials.new("EarthDay")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(90))
    mp.inputs["Scale"].default_value = (0.5 / R,) * 3
    mp.inputs["Location"].default_value = (0.5, 0.5, 0.5)
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(os.path.join(core.ROOT, "assets", "textures", "earth_land_mask.png"))
    img.image.colorspace_settings.name = "Non-Color"
    img.projection = "SPHERE"
    img.interpolation = "Cubic"
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], img.inputs["Vector"])
    # land colour: green -> brown by noise, white near the poles
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.06
    nz.inputs["Detail"].default_value = 6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    landc = nt.nodes.new("ShaderNodeValToRGB")
    els = landc.color_ramp.elements
    els[0].position, els[0].color = 0.42, hex_rgba("#3E7A33")
    els[1].position, els[1].color = 0.62, hex_rgba("#B39461")
    nt.links.new(nz.outputs["Fac"], landc.inputs["Fac"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    absz = nt.nodes.new("ShaderNodeMath")
    absz.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["Z"], absz.inputs[0])
    polar = nt.nodes.new("ShaderNodeMapRange")
    polar.inputs["From Min"].default_value = R * 0.86
    polar.inputs["From Max"].default_value = R * 0.9
    nt.links.new(absz.outputs[0], polar.inputs["Value"])
    ice = nt.nodes.new("ShaderNodeMix")
    ice.data_type = "RGBA"
    ice.inputs["B"].default_value = hex_rgba("#F2F6FA")
    nt.links.new(polar.outputs["Result"], ice.inputs["Factor"])
    nt.links.new(landc.outputs["Color"], ice.inputs["A"])
    # ocean vs land
    mask = nt.nodes.new("ShaderNodeMapRange")
    mask.inputs["From Min"].default_value = 0.45
    mask.inputs["From Max"].default_value = 0.55
    nt.links.new(img.outputs["Color"], mask.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = hex_rgba("#0E4C8A")
    nt.links.new(mask.outputs["Result"], mix.inputs["Factor"])
    nt.links.new(ice.outputs["Result"], mix.inputs["B"])
    pol_path = os.path.join(core.ROOT, "assets", "textures", "earth_political.png")
    if os.path.exists(pol_path):
        # political map: soft country colours, white borders, flags (tools/make_globe_texture.py)
        pol = nt.nodes.new("ShaderNodeTexImage")
        pol.image = bpy.data.images.load(pol_path)
        pol.projection = "SPHERE"
        pol.interpolation = "Cubic"
        nt.links.new(mp.outputs["Vector"], pol.inputs["Vector"])
        nt.links.new(pol.outputs["Color"], p.inputs["Base Color"])
    else:
        nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.25
    rough.inputs["To Max"].default_value = 0.9
    nt.links.new(mask.outputs["Result"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], p.inputs["Roughness"])
    e.data.materials.append(m)

    # clouds
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R * 1.012, segments=128, ring_count=64)
    c = bpy.context.active_object
    c.name = "CloudShell"
    for p_ in c.data.polygons:
        p_.use_smooth = True
    cm = bpy.data.materials.new("CloudShell")
    cm.use_nodes = True
    cn = cm.node_tree
    cp = cn.nodes["Principled BSDF"]
    ctc = cn.nodes.new("ShaderNodeTexCoord")
    cnz = cn.nodes.new("ShaderNodeTexNoise")
    cnz.inputs["Scale"].default_value = 0.045
    cnz.inputs["Detail"].default_value = 12
    cnz.inputs["Roughness"].default_value = 0.62
    cn.links.new(ctc.outputs["Object"], cnz.inputs["Vector"])
    cr = cn.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.60
    cr.color_ramp.elements[1].position = 0.74
    cn.links.new(cnz.outputs["Fac"], cr.inputs["Fac"])
    cn.links.new(cr.outputs["Color"], cp.inputs["Alpha"])
    cp.inputs["Base Color"].default_value = (1, 1, 1, 1)
    cp.inputs["Roughness"].default_value = 1
    cm.surface_render_method = "BLENDED"
    c.data.materials.append(cm)

    # atmosphere glow
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R * 1.035, segments=96, ring_count=48)
    a = bpy.context.active_object
    a.name = "Atmosphere"
    for p_ in a.data.polygons:
        p_.use_smooth = True
    am = bpy.data.materials.new("Atmo")
    am.use_nodes = True
    an = am.node_tree
    an.nodes.clear()
    lw = an.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    em = an.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_rgba("#6DB8FF")
    tr = an.nodes.new("ShaderNodeBsdfTransparent")
    mx = an.nodes.new("ShaderNodeMixShader")
    pw = an.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.2
    an.links.new(lw.outputs["Facing"], pw.inputs[0])
    an.links.new(pw.outputs[0], mx.inputs[0])
    em.inputs["Strength"].default_value = 1.6
    an.links.new(tr.outputs[0], mx.inputs[1])
    an.links.new(em.outputs[0], mx.inputs[2])
    out = an.nodes.new("ShaderNodeOutputMaterial")
    an.links.new(mx.outputs[0], out.inputs[0])
    am.surface_render_method = "BLENDED"
    a.data.materials.append(am)
    return e


def space_world():
    w = bpy.data.worlds.new("Space")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Color"].default_value = hex_rgba("#02040A")
    # sparse stars
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 400
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.0
    rmp.color_ramp.elements[0].color = (1, 1, 1, 1)
    rmp.color_ramp.elements[1].position = 0.03
    rmp.color_ramp.elements[1].color = hex_rgba("#02040A")
    nt.links.new(vor.outputs["Distance"], rmp.inputs["Fac"])
    nt.links.new(rmp.outputs["Color"], bg.inputs["Color"])
    sunl = bpy.data.lights.new("Sun", "SUN")
    sunl.energy = 4.5
    o = bpy.data.objects.new("Sun", sunl)
    o.rotation_euler = (math.radians(60), 0, math.radians(-40))
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.view_settings.look = "AgX - Punchy"
    return o


def pin(name, lat, lon, t_on, size=1.0):
    """Glowing pin + pulse ring on the globe surface."""
    p = ll(lat, lon, R * 1.001)
    n = p.normalized()
    gold = scale.glow("PinGlow", "#FFC83A", 25)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=3.0, location=p + n * 1.5)
    stick = bpy.context.active_object
    stick.rotation_euler = n.to_track_quat("Z", "Y").to_euler()
    stick.data.materials.append(gold)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=p + n * 3.1)
    head = bpy.context.active_object
    head.data.materials.append(gold)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.06, location=p + n * 0.05)
    ring = bpy.context.active_object
    ring.rotation_euler = n.to_track_quat("Z", "Y").to_euler()
    ring.data.materials.append(gold)
    ring.scale = (0.01,) * 3
    ring.keyframe_insert("scale", frame=sec(t_on))
    ring.scale = (2.2 * size,) * 3
    ring.keyframe_insert("scale", frame=sec(t_on + 0.8))
    for o in (stick, head):
        o.scale = (0.01,) * 3
        o.keyframe_insert("scale", frame=sec(t_on))
        o.scale = (size,) * 3
        o.keyframe_insert("scale", frame=sec(t_on + 0.35))
    core.anchor(name, p + n * 3.4)


def shot_globe_in(seconds):
    space_world()
    day_earth()
    pin("NYC", *NYC, 1.6)
    ny = ll(*NYC, R)
    side = ll(NYC[0] - 10, NYC[1] - 35, 1).normalized()
    cam, _ = cam_path([
        (0.0, side * R * 4.2 + Vector((0, 0, 60)), Vector((0, 0, 0))),
        (1.8, ny.normalized() * R * 2.2, ny * 0.6),
        (seconds, ny.normalized() * R * 1.32 + Vector((0, 0, 4)), ny),
    ], lens=35)


def great_circle(a, b, n=200, lift=0.10):
    """Points on the great circle from a to b (lat, lon), arching up off the surface."""
    va, vb = ll(*a, 1).normalized(), ll(*b, 1).normalized()
    om = math.acos(max(-1, min(1, va.dot(vb))))
    pts = []
    for i in range(n + 1):
        f = i / n
        v = (va * math.sin((1 - f) * om) + vb * math.sin(f * om)) / math.sin(om)
        pts.append(v.normalized() * R * (1.006 + lift * math.sin(math.pi * f)))
    return pts


def route_arc(pts, t0, t1, colour="#FFC83A"):
    """Glowing flight path that draws itself from t0 to t1."""
    cu = bpy.data.curves.new("Route", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.22
    cu.bevel_resolution = 3
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p_, v in zip(sp.points, pts):
        p_.co = (v.x, v.y, v.z, 1)
    o = bpy.data.objects.new("Route", cu)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(scale.glow("RouteGlow", colour, 5))
    cu.bevel_factor_end = 0.0
    cu.keyframe_insert("bevel_factor_end", frame=sec(t0))
    cu.bevel_factor_end = 1.0
    cu.keyframe_insert("bevel_factor_end", frame=sec(t1))
    # faint full-length guide under it
    cu2 = cu.copy()
    cu2.animation_data_clear()
    cu2.bevel_factor_end = 1.0
    cu2.bevel_depth = 0.12
    g = bpy.data.objects.new("RouteGuide", cu2)
    bpy.context.scene.collection.objects.link(g)
    cu2.materials.clear()
    cu2.materials.append(scale.glow("GuideGlow", "#FFFFFF", 2.5))
    return o


def jet():
    """Small stylised airliner, nose along +Y, wings along X."""
    mat = material("Jet", "#F4F6FA", rough=0.3)
    acc = scale.glow("JetLight", "#FFC83A", 20)
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=3.2, vertices=16, rotation=(math.pi / 2, 0, 0))
    parts.append(bpy.context.active_object)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.28, location=(0, 1.6, 0))
    nose = bpy.context.active_object
    nose.scale = (1, 1.6, 1)
    parts.append(nose)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.1, 0))
    w = bpy.context.active_object
    w.scale = (3.6, 0.7, 0.07)
    parts.append(w)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -1.45, 0))
    tw = bpy.context.active_object
    tw.scale = (1.4, 0.35, 0.05)
    parts.append(tw)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -1.45, 0.4))
    fin = bpy.context.active_object
    fin.scale = (0.05, 0.45, 0.8)
    parts.append(fin)
    for o in parts:
        o.data.materials.append(mat)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(0, -1.75, 0.75))
    light = bpy.context.active_object
    light.data.materials.append(acc)
    parts.append(light)
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    j = bpy.context.active_object
    j.name = "Jet"
    j.rotation_mode = "QUATERNION"
    return j


def himalaya_range():
    """A snowy ridge of small peaks along the Himalaya, so the destination reads on the globe."""
    import random
    rnd = random.Random(4)
    snow = material("RangeSnow", "#F3F6FA", rough=0.6)
    pts = [(35.8, 74.5), (33.5, 77.0), (31.0, 79.5), (29.5, 82.0), (28.5, 84.5), (28.0, 86.9), (27.8, 89.0), (28.0, 91.5), (29.0, 94.5)]
    for (a1, o1), (a2, o2) in zip(pts, pts[1:]):
        for s in range(6):
            f = s / 6
            la = a1 + (a2 - a1) * f + rnd.uniform(-0.6, 0.6)
            lo = o1 + (o2 - o1) * f + rnd.uniform(-0.6, 0.6)
            p = ll(la, lo, R * 0.998)
            n = p.normalized()
            h = rnd.uniform(0.5, 0.9) * (1.5 if abs(la - 28.0) < 0.5 and abs(lo - 86.9) < 1 else 1)
            bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=rnd.uniform(0.35, 0.6), depth=h,
                                            location=p + n * h / 2)
            c = bpy.context.active_object
            c.rotation_euler = n.to_track_quat("Z", "Y").to_euler()
            c.data.materials.append(snow)


def shot_globe_fly(seconds):
    """A jet flies the great-circle route New York -> Everest (over the Arctic),
    drawing a glowing line; the camera chases it."""
    sun = space_world()
    # daylight over the whole route and the Himalaya (light comes from above Asia)
    mid = (ll(*EVEREST, 1).normalized() * 1.4 + ll(70, 0, 1).normalized()).normalized()
    sun.rotation_mode = "QUATERNION"
    sun.rotation_quaternion = (-mid).to_track_quat("-Z", "Y")
    day_earth()
    himalaya_range()
    pin("NYC2", *NYC, -1.0, size=0.5)
    pin("EVEREST", *EVEREST, seconds * 0.62, size=1.1)
    pts = great_circle(NYC, EVEREST)
    t_fly0, t_fly1 = 0.4, seconds * 0.64
    route_arc(pts, t_fly0, t_fly1)
    j = jet()
    j.scale = (2.0,) * 3
    from mathutils import Quaternion
    n = len(pts) - 1
    f0, f1 = sec(t_fly0), sec(t_fly1)
    cam = core.camera(lens=30)
    cam.data.clip_start = 0.5
    cam.data.clip_end = 400000
    cam.rotation_mode = "QUATERNION"
    total = sec(seconds)
    for fr in range(1, total + 1):
        k = min(1.0, max(0.0, (fr - f0) / max(1, f1 - f0)))
        k = k * k * (3 - 2 * k)  # ease in/out
        i = min(n - 1, int(k * n))
        p, q = pts[i], pts[i + 1]
        fwd = (q - p).normalized()
        up = p.normalized()
        side = fwd.cross(up).normalized()
        fwd = up.cross(side).normalized()
        from mathutils import Matrix
        m = Matrix((side, fwd, up)).transposed()
        j.location = p
        j.rotation_quaternion = m.to_quaternion()
        j.keyframe_insert("location", frame=fr)
        j.keyframe_insert("rotation_quaternion", frame=fr)
        # chase camera: high above and behind, pulled further out mid-flight
        hop = math.sin(math.pi * k)
        back = 24 + 55 * hop
        height = 16 + 60 * hop
        c = p - fwd * back + up * height + side * (6 + 20 * hop)
        look = p + fwd * (10 + 30 * hop) - up * 4
        # after landing: rise to a clear overview of the Himalaya with the whole
        # route behind, so it's obvious where on the map we are
        ev = ll(*EVEREST, R)
        ev_up = ev.normalized()
        north = Vector((0, 0, 1))
        east = north.cross(ev_up).normalized()
        nrt = ev_up.cross(east).normalized()
        over = ev + ev_up * R * 0.75 - nrt * R * 0.35
        u = min(1.0, max(0.0, (fr - f1) / max(1, total - f1)))
        u = u * u * (3 - 2 * u)
        c = c.lerp(over, u)
        look = look.lerp(ev, u)
        up_ref = up.lerp(nrt, u).normalized()
        d = (look - c).normalized()
        r = up_ref - d * up_ref.dot(d)
        cam.location = c
        cam.rotation_quaternion = Matrix((d.cross(r).normalized(), r.normalized(), -d)).transposed().to_quaternion()
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_quaternion", frame=fr)
    core.anchor("Jet", pts[n // 2])


# --------------------------------------------------------------------------- New York

def harbour():
    bpy.ops.mesh.primitive_plane_add(size=60000, location=(0, 0, 0))
    sea = bpy.context.active_object
    sea.name = "Sea"
    m = bpy.data.materials.new("Sea")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_rgba("#16405E")
    p.inputs["Roughness"].default_value = 0.08
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 900
    nz.inputs["Detail"].default_value = 4
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    sea.data.materials.append(m)

    # Liberty Island + the 11-point star of Fort Wood
    bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=6, vertices=64, location=(-60, 20, 0))
    isl = bpy.context.active_object
    isl.name = "Island"
    isl.scale = (240, 150, 1)
    isl.data.materials.append(material("Lawn", "#5E8F45", rough=0.9))
    import bmesh
    s = bpy.data.meshes.new("Fort")
    bm = bmesh.new()
    ring = []
    for i in range(22):
        a = 2 * math.pi * i / 22
        r = 62 if i % 2 == 0 else 40
        ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), 3.5)))
    f = bm.faces.new(ring)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    for v in [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.z = 9
    bm.to_mesh(s)
    bm.free()
    fort = bpy.data.objects.new("Fort", s)
    bpy.context.scene.collection.objects.link(fort)
    s.materials.append(material("FortStone", "#BDAE95", rough=0.85))
    return sea


def skyline(seed=3):
    """Lower Manhattan and Jersey City across the water: boxes with glass."""
    import random
    rnd = random.Random(seed)
    glass = material("Glass", "#2B3A4A", rough=0.15, metal=0.6)
    stone = material("Tower", "#9AA3AD", rough=0.5)
    warm = material("TowerWarm", "#C9B79C", rough=0.6)
    mats = [glass, glass, stone, warm]
    for i in range(260):
        # Manhattan tip ~2.6 km north-east of the statue
        x = rnd.uniform(1200, 4200)
        y = rnd.uniform(1500, 6500)
        if x + y * 0.3 < 2600:
            continue
        near_tip = math.exp(-((x - 2400) ** 2 + (y - 2800) ** 2) / (900 ** 2))
        h = rnd.uniform(40, 140) + near_tip * rnd.uniform(120, 420)
        if i == 0:
            x, y, h = 2300, 2700, 541  # One World Trade Center
        w = rnd.uniform(30, 70)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2))
        b = bpy.context.active_object
        b.scale = (w, w * rnd.uniform(0.7, 1.3), h)
        b.data.materials.append(mats[rnd.randrange(len(mats))])
    # Jersey side, lower
    for i in range(120):
        x = rnd.uniform(-5500, -1500)
        y = rnd.uniform(1500, 6000)
        h = rnd.uniform(25, 110)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2))
        b = bpy.context.active_object
        b.scale = (rnd.uniform(30, 60), rnd.uniform(30, 60), h)
        b.data.materials.append(mats[rnd.randrange(len(mats))])


def shot_nyc(seconds):
    scale.golden_hour(sun_elev=11, sun_rot=255, strength=0.4, sun_strength=4.5)
    harbour()
    skyline()
    liberty("Liberty", (0, 0, 9.0 - 9.0), rot_z=math.radians(-130))
    bar_x = Vector((-34, 22, 9))
    measure_bar("Ruler", bar_x, TOTAL_H, 1.1, 2.6, width=0.9)
    core.anchor("RulerTop", bar_x + Vector((0, 0, TOTAL_H + 6)))
    core.anchor("Statue", (0, 0, 60))
    cam_path([
        (0.0, Vector((-260, -900, 900)), Vector((0, 0, 30))),
        (1.2, Vector((-170, -260, 110)), Vector((0, 0, 50))),
        (seconds, Vector((-95, -125, 28)), Vector((-12, 6, 58))),
    ], lens=30)


# --------------------------------------------------------------------------- Everest

def everest_world(clouds=True):
    scale.golden_hour(sun_elev=12, sun_rot=115, strength=0.45, sun_strength=6.0)
    scale.everest(res=560)
    scale.snow_plain()


def stack_schedule(n_last, t0, t1, first_gap=0.55, accel=0.93):
    """Times at which statues 2..n_last land: slow at first, then faster."""
    gaps = []
    g = first_gap
    for i in range(n_last - 1):
        gaps.append(g)
        g = max(g * accel, 0.04)
    k = (t1 - t0) / sum(gaps)
    t, out = t0, []
    for gp in gaps:
        t += gp * k
        out.append(t)
    return out


def build_stack(n, land_times, drop=220.0, fall=0.35, upto=None):
    """Statue i (0-based) stands on the torch of statue i-1, turned half a
    turn each time so the tower stays straight. Statues with a land time fall
    in from `drop` metres above."""
    pos = STACK_AT.copy()
    tops = []
    for i in range(n):
        root, tip = liberty(f"L{i:03d}", pos, rot_z=math.radians(35) + math.pi * (i % 2))
        if i > 0 and land_times and i - 1 < len(land_times):
            tl = land_times[i - 1]
            root.location = pos + Vector((0, 0, drop))
            root.keyframe_insert("location", frame=max(1, sec(tl - fall)))
            root.location = pos
            root.keyframe_insert("location", frame=sec(tl))
            # tiny settle bounce
            root.location = pos + Vector((0, 0, 3))
            root.keyframe_insert("location", frame=sec(tl) + 2)
            root.location = pos
            root.keyframe_insert("location", frame=sec(tl) + 4)
            for fc in core.fcurves(root):
                kps = fc.keyframe_points
                kps[0].interpolation = "QUAD"
                kps[0].easing = "EASE_IN"
            scale.visible(root, t_on=tl - fall)
        pos = pos + tip
        tops.append(pos.copy())
    return tops


def summit_line(t0, t1, thick=6.0):
    """Gold line at summit height from the peak to the tower."""
    a = Vector((0, 0, SUMMIT))
    b = Vector((STACK_AT.x, STACK_AT.y, SUMMIT))
    d = b - a
    bpy.ops.mesh.primitive_cube_add(size=1)
    ln = bpy.context.active_object
    ln.name = "SummitLine"
    ln.data.transform(__import__("mathutils").Matrix.Translation((0.5, 0, 0)))
    ln.location = a
    ln.rotation_euler = (0, 0, math.atan2(d.y, d.x))
    ln.data.materials.append(scale.glow("LineGlow", "#FFC83A", 14))
    ln.scale = (0.001, thick, thick)
    ln.keyframe_insert("scale", frame=sec(t0))
    ln.scale = (d.length + 400, thick, thick)
    ln.keyframe_insert("scale", frame=sec(t1))
    return ln


def shot_everest(seconds):
    everest_world()
    # the 8,849 m ruler stands on the plain in front of the mountain
    base = Vector((STACK_AT.x, STACK_AT.y, 0))
    measure_bar("Ruler", base, SUMMIT, 1.0, 3.2, width=60)
    summit_line(3.0, 3.9)
    core.anchor("RulerTop", base + Vector((0, 0, SUMMIT + 350)))
    core.anchor("Summit", (0, 0, SUMMIT + 200))
    cam_path([
        (0.0, Vector((-6000, -26000, 2500)), Vector((-3000, 0, 5200))),
        (seconds, Vector((-14000, -36000, 4200)), Vector((-5500, -2000, 4500))),
    ], lens=26)


def shot_teleport(seconds):
    everest_world()
    root, _ = liberty("L000", STACK_AT, rot_z=math.radians(35))
    root.scale = (0.01,) * 3
    root.keyframe_insert("scale", frame=sec(0.3))
    root.scale = (1.15,) * 3
    root.keyframe_insert("scale", frame=sec(0.55))
    root.scale = (1,) * 3
    root.keyframe_insert("scale", frame=sec(0.75))
    # flash ring on the ground
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.04, location=STACK_AT + Vector((0, 0, 1)))
    ring = bpy.context.active_object
    ring.data.materials.append(scale.glow("Flash", "#FFE7A0", 30))
    ring.scale = (5,) * 3
    ring.keyframe_insert("scale", frame=sec(0.3))
    ring.scale = (140,) * 3
    ring.keyframe_insert("scale", frame=sec(0.9))
    scale.visible(ring, t_on=0.3, t_off=0.95)
    core.anchor("Statue", STACK_AT + Vector((0, 0, 60)))
    s = STACK_AT
    cam_path([
        (0.0, behind(260, 40, 90), s + Vector((0, 0, 55))),
        (1.2, behind(330, 45, 110), s + Vector((0, 0, 60))),
        (seconds, behind(6500, 900, side=2000), s + TO_PEAK * 6000 + Vector((0, 0, 2600))),
    ], lens=28)


def shot_stack(seconds, params):
    everest_world()
    n_end = params.get("upto", 95)
    lt = stack_schedule(n_end, 0.6, seconds - 0.8)
    tops = build_stack(n_end, lt)
    s = STACK_AT
    # camera climbs with the top of the tower, Everest behind it
    keys = []
    steps = 12
    hk = []
    for k in range(steps + 1):
        t = seconds * k / steps
        landed = sum(1 for x in lt if x <= t) + 1
        h = tops[min(landed, len(tops)) - 1].z
        back = 260 + h * 0.55
        keys.append((t, behind(back, h * 0.92 + 40, side=back * 0.25), STACK_AT + Vector((0, 0, h * 0.86))))
        hk.append((t, h))
    cam_path(keys, lens=30)
    core.anchor("Top", tops[-1])


def red_line(a, b, keys, colour="#6E0000"):
    """Solid red line from a to b; keys = [(t, thickness_m), ...] so it stays
    readable from far away and thin up close."""
    d = b - a
    bpy.ops.mesh.primitive_cube_add(size=1)
    ln = bpy.context.active_object
    ln.name = "RedLine"
    ln.data.transform(__import__("mathutils").Matrix.Translation((0.5, 0, 0)))
    ln.location = a
    ln.rotation_euler = (0, 0, math.atan2(d.y, d.x))
    m = material("Red", colour, rough=0.7)
    ln.data.materials.append(m)
    ln.visible_shadow = False
    for t_, th in keys:
        ln.scale = (d.length, th, th)
        ln.keyframe_insert("scale", frame=sec(t_))
    return ln


def shot_short(seconds):
    """95 statues: a red line at summit height runs from Everest's peak to the
    tower. Wide side view first, then the camera flies along the line to the
    torch and shows the gap."""
    everest_world()
    tops = build_stack(95, None)
    top = tops[-1]
    gap = SUMMIT - top.z  # ~15 m
    a = Vector((0, 0, SUMMIT))
    b = Vector((top.x, top.y, SUMMIT)) - TO_PEAK * 400
    # grows out from the summit towards the tower
    ln = red_line(a, b, [(0.0, 110), (1.8, 110), (3.4, 2.6)])
    full = ln.scale.x
    ln.scale.x = 0.001
    ln.keyframe_insert("scale", frame=1)
    ln.scale = (full, 110, 110)
    ln.keyframe_insert("scale", frame=sec(1.1))
    # red gap marker between the torch and the line
    measure_bar("Gap", top + SIDE * 6, gap, 3.4, 3.9, width=2.0, colour="#FF0000")
    core.anchor("Gap", top + SIDE * 6 + Vector((0, 0, gap * 0.5)))
    core.anchor("Summit", a)
    core.anchor("Torch", top)
    mid = (a * 0.6 + Vector((top.x, top.y, SUMMIT)) * 0.4)
    far = mid - SIDE * 15000 + Vector((0, 0, 3200))
    near = top - SIDE * 230 - TO_PEAK * 40 + Vector((0, 0, -4))
    cam, _ = cam_path([
        (0.0, far, mid),
        (1.7, far - TO_PEAK * 1500 - Vector((0, 0, 800)), mid - TO_PEAK * 2500),
        (3.4, near, top + Vector((0, 0, 6))),
        (seconds, near + SIDE * 40, top + Vector((0, 0, 7))),
    ], lens=20)
    lens_key(cam, [(1.7, 20), (3.4, 32)])


def shot_final(seconds):
    everest_world()
    tops = build_stack(96, [0.0] * 94 + [0.9], drop=400, fall=0.5)
    summit_line(0.0, 0.01, thick=2.0)
    top = tops[-1]
    core.anchor("Top", top)
    # burst when the torch passes the line
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=top)
    b = bpy.context.active_object
    b.data.materials.append(scale.glow("Burst", "#FFF1C0", 40))
    b.scale = (2,) * 3
    b.keyframe_insert("scale", frame=sec(0.9))
    b.scale = (160,) * 3
    b.keyframe_insert("scale", frame=sec(1.4))
    scale.visible(b, t_on=0.9, t_off=1.45)
    aura([(0, top.z)], width=110, t_on=1.6)
    cam_path([
        (0.0, top - TO_PEAK * 520 + SIDE * 200 + Vector((0, 0, -40)), top + Vector((0, 0, -10))),
        (1.3, top - TO_PEAK * 700 + SIDE * 260, top),
        (seconds, behind(26000, 5600, side=9000), STACK_AT + TO_PEAK * 5000 + Vector((0, 0, 4300))),
    ], lens=30)


def build(params, seconds):
    shot = params["shot"]
    if shot == "globe_in":
        shot_globe_in(seconds)
    elif shot == "globe_fly":
        shot_globe_fly(seconds)
    elif shot == "nyc":
        shot_nyc(seconds)
    elif shot == "everest":
        shot_everest(seconds)
    elif shot == "teleport":
        shot_teleport(seconds)
    elif shot == "stack":
        shot_stack(seconds, params)
    elif shot == "short":
        shot_short(seconds)
    elif shot == "final":
        shot_final(seconds)
    s = bpy.context.scene
    s.render.use_motion_blur = False
