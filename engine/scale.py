"""Building blocks for giant-scale comparison shorts.

Units are real metres, so numbers on screen match the 3D world exactly.
Everything here runs inside Blender (bpy).
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

from engine.core import ROOT, hex_rgba, sec, empty

MODELS = os.path.join(ROOT, "assets", "models")


# --------------------------------------------------------------------------- look

def golden_hour(sun_elev=14, sun_rot=235, strength=0.35, sun_strength=4.0, haze=True):
    """Physical sky + matching sun. Low sun = long shadows and warm light."""
    s = bpy.context.scene
    w = bpy.data.worlds.new("Sky")
    s.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_elevation = math.radians(sun_elev)
    sky.sun_rotation = math.radians(sun_rot)
    sky.sun_disc = True
    sky.altitude = 1200
    sky.air_density = 1.0
    sky.aerosol_density = 1.6 if haze else 1.0
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])

    d = bpy.data.lights.new("Sun", "SUN")
    d.energy = sun_strength
    d.angle = math.radians(1.5)
    d.color = (1.0, 0.78, 0.56)
    o = bpy.data.objects.new("Sun", d)
    # light travels opposite to where the sun sits in the sky
    o.rotation_euler = (math.radians(90 - sun_elev), 0, math.radians(sun_rot + 90))
    s.collection.objects.link(o)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Punchy"
    s.view_settings.exposure = -0.45
    return o


def material(name, base, rough=0.6, metal=0.0, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_rgba(base)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = hex_rgba(emit)
        p.inputs["Emission Strength"].default_value = emit_strength
    m.diffuse_color = hex_rgba(base)
    return m


def glow(name="Glow", colour="#FFC83A", strength=12.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = hex_rgba(colour)
    e.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], out.inputs[0])
    return m


def copper():
    """Oxidised copper with a darker cavity tone, like the real statue."""
    m = bpy.data.materials.new("Copper")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 1.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = hex_rgba("#2F6B5C")
    ramp.color_ramp.elements[1].color = hex_rgba("#8FD1BC")
    nt.links.new(ao.outputs["AO"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.45
    p.inputs["Metallic"].default_value = 0.25
    m.diffuse_color = hex_rgba("#6FB3A0")
    return m


# --------------------------------------------------------------------------- the statue

_LIB = {}


def _liberty_data():
    """Statue mesh (3D scan, CC BY) + a pedestal built to the real proportions."""
    if _LIB:
        return _LIB
    info = json.load(open(os.path.join(MODELS, "liberty.json")))
    with bpy.data.libraries.load(os.path.join(MODELS, "liberty.blend")) as (src, dst):
        dst.meshes = [n for n in src.meshes]
    fig = dst.meshes[0]
    fig.materials.clear()
    fig.materials.append(copper())

    # pedestal: 46.94 m tall, 19 m square at the ground, 12 m at the top
    import bmesh
    me = bpy.data.meshes.new("Pedestal")
    bm = bmesh.new()
    granite = material("Granite", "#A8977C", rough=0.8)
    rings = [(0, 19.0), (6, 19.0), (6, 17.0), (30, 13.4), (31.5, 14.6), (33, 14.6),
             (33, 12.6), (45, 12.6), (45, 13.6), (46.94, 13.6)]
    prev = None
    for z, wdt in rings:
        h = wdt / 2
        ring = [bm.verts.new((x, y, z)) for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]
        if prev:
            for i in range(4):
                bm.faces.new((prev[i], prev[(i + 1) % 4], ring[(i + 1) % 4], ring[i]))
        else:
            bm.faces.new(list(reversed(ring)))
        prev = ring
    bm.faces.new(prev)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(granite)
    _LIB.update(fig=fig, ped=me, info=info, ped_h=46.94)
    return _LIB


TOTAL_H = 92.99  # ground to torch tip, National Park Service


def liberty(name, loc=(0, 0, 0), rot_z=0.0, parent=None):
    """One full Statue of Liberty (pedestal + figure) standing at loc.
    Returns (root, torch_tip_world_offset)."""
    d = _liberty_data()
    root = empty(name, loc)
    root.rotation_euler = (0, 0, rot_z)
    if parent:
        root.parent = parent
    ped = bpy.data.objects.new(name + "_ped", d["ped"])
    fig = bpy.data.objects.new(name + "_fig", d["fig"])
    for o in (ped, fig):
        bpy.context.scene.collection.objects.link(o)
        o.parent = root
    fig.location = (0, 0, d["ped_h"])
    t = d["info"]["torch"]
    c, s_ = math.cos(rot_z), math.sin(rot_z)
    tip = Vector((t[0] * c - t[1] * s_, t[0] * s_ + t[1] * c, TOTAL_H))
    return root, tip


# --------------------------------------------------------------------------- measuring bar

def measure_bar(name, base, height, t0, t1, width=None, colour="#FFC83A"):
    """Glowing gold bar that grows from base to base+height between t0 and t1,
    with a cap at the top. Anchor '<name>_top' rides the tip for the label."""
    width = width or max(0.6, height * 0.004)
    bpy.ops.mesh.primitive_cube_add(size=1)
    bar = bpy.context.active_object
    bar.name = name
    bar.data.transform(__import__("mathutils").Matrix.Translation((0, 0, 0.5)))
    bar.location = base
    bar.scale = (width, width, 0.001)
    bar.data.materials.append(glow(name + "_glow", colour))
    bar.keyframe_insert("scale", frame=sec(t0))
    bar.scale = (width, width, height)
    bar.keyframe_insert("scale", frame=sec(t1))
    cap = bpy.data.objects.new(name + "_cap", None)
    bpy.ops.mesh.primitive_cube_add(size=1)
    cap = bpy.context.active_object
    cap.name = name + "_cap"
    cap.scale = (width * 3.5, width * 3.5, width * 0.6)
    cap.data.materials.append(bar.data.materials[0])
    cap.location = Vector(base)
    cap.keyframe_insert("location", frame=sec(t0))
    cap.location = Vector(base) + Vector((0, 0, height))
    cap.keyframe_insert("location", frame=sec(t1))
    foot = bpy.data.objects.new(name + "_foot", cap.data)
    foot.scale = cap.scale
    foot.location = base
    bpy.context.scene.collection.objects.link(foot)
    for o in (bar, cap):
        _ease(o)
    return bar, cap


def _ease(obj, kind="EXPO"):
    from engine.core import fcurves
    for fc in fcurves(obj):
        for kp in fc.keyframe_points:
            kp.interpolation = kind
            kp.easing = "EASE_OUT"


def visible(obj, t_on=None, t_off=None):
    """Pop an object (and its children) in/out at given seconds."""
    objs = [obj] + list(obj.children_recursive)
    for o in objs:
        if t_on is not None:
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=1)
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=sec(t_on))
        if t_off is not None:
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=max(1, sec(t_off) - 1))
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=sec(t_off))
        for fc in __import__("engine.core", fromlist=["fcurves"]).fcurves(o):
            if fc.data_path == "hide_render":
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"


# --------------------------------------------------------------------------- terrain

def _noise(shape, cells, rng):
    """Smooth value noise on a grid."""
    gy, gx = cells + 1, cells + 1
    g = rng.random((gy + 1, gx + 1))
    h, w = shape
    y = np.linspace(0, cells, h)
    x = np.linspace(0, cells, w)
    yi, xi = np.floor(y).astype(int), np.floor(x).astype(int)
    yf, xf = y - yi, x - xi
    yf = yf * yf * (3 - 2 * yf)
    xf = xf * xf * (3 - 2 * xf)
    a = g[yi][:, xi]
    b = g[yi][:, xi + 1]
    c = g[yi + 1][:, xi]
    d = g[yi + 1][:, xi + 1]
    xf, yf = xf[None, :], yf[:, None]
    return (a * (1 - xf) + b * xf) * (1 - yf) + (c * (1 - xf) + d * xf) * yf


def fbm(shape, base_cells=4, octaves=6, seed=1, ridged=False):
    rng = np.random.default_rng(seed)
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        n = _noise(shape, base_cells * 2 ** o, rng)
        if ridged:
            n = 1 - np.abs(n * 2 - 1)
            n = n * n
        out += n * amp
        tot += amp
        amp *= 0.5
    return out / tot


def _hash(ix, iy, seed):
    h = (ix * 374761393 + iy * 668265263 + seed * 982451653) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return (h & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    """Value noise at arbitrary coordinates (vectorised)."""
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    a = _hash(ix, iy, seed)
    b = _hash(ix + 1, iy, seed)
    c = _hash(ix, iy + 1, seed)
    d = _hash(ix + 1, iy + 1, seed)
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm2(x, y, octaves=6, seed=0, ridged=False, gain=0.5):
    out = np.zeros_like(x)
    amp, tot, f = 1.0, 0.0, 1.0
    for o in range(octaves):
        n = vnoise(x * f, y * f, seed + o * 17)
        if ridged:
            n = (1 - np.abs(n * 2 - 1)) ** 2
        out += n * amp
        tot += amp
        amp *= gain
        f *= 2.03
    return out / tot


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def everest(size=40000, res=480, summit=8848.86, seed=7, clear=((-11500, -5200),), clear_r=3500):
    """The Everest massif on a flat snowy plain at sea level: a sharp summit
    pyramid with its three great ridges, Lhotse and Nuptse beside it, radial
    gullies carved by erosion, and lower peaks around."""
    n = res
    xs = np.linspace(-size / 2, size / 2, n)
    X, Y = np.meshgrid(xs, xs)
    # domain warp so nothing looks like a perfect cone
    wx = (fbm2(X / 6000, Y / 6000, 4, seed) - 0.5) * 2500
    wy = (fbm2(X / 6000 + 9, Y / 6000 + 9, 4, seed + 1) - 0.5) * 2500
    Xw, Yw = X + wx, Y + wy

    def massif(px, py, h, r, ridges, seed2):
        dx, dy = Xw - px, Yw - py
        d = np.sqrt(dx * dx + dy * dy) + 1e-6
        ang = np.arctan2(dy, dx)
        body = h * (1 - _smooth(d / r)) ** 2.2
        rid = np.zeros_like(d)
        for a in ridges:
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            along = dx * ca + dy * sa
            perp = np.abs(-dx * sa + dy * ca)
            on = (along > 0) * np.exp(-perp / (r * 0.07))
            rid = np.maximum(rid, on * h * (1 - _smooth(along / (r * 1.05))) ** 1.15)
        hgt = np.maximum(body, rid)
        # radial gullies: noise stretched along the fall line
        g = fbm2(ang * 5 + seed2, d / 2600.0, 3, seed2, ridged=True)
        hgt *= 1 - 0.24 * (1 - g) * _smooth(d / (r * 0.12))
        return hgt

    peaks = [
        massif(0, 0, 1.0, 12500, [40, 160, 285], 1),          # Everest: NE, SE, W ridges
        massif(600, -3200, 8516 / summit, 8000, [200, 300], 2),   # Lhotse
        massif(-2100, -2300, 7861 / summit, 7000, [190, 250], 3),  # Nuptse
        massif(-11000, 6000, 0.66, 9500, [60, 170, 290], 4),
        massif(10500, 7000, 0.58, 9000, [20, 140, 250], 5),
        massif(12000, -9000, 0.48, 8000, [100, 230, 330], 7),
    ]
    H = np.maximum.reduce(peaks)
    H += fbm2(X / 1600, Y / 1600, 3, seed + 9, ridged=True) * 0.03 * _smooth(H / 0.15)
    ci = np.unravel_index(np.argmin(np.abs(X) + np.abs(Y)), X.shape)
    H = H / H.max() * summit
    # the highest vertex is the summit: move the grid so it sits at the origin
    mi = np.unravel_index(np.argmax(H), H.shape)
    X = X - X[mi]
    Y = Y - Y[mi]
    H[mi] = summit
    for cx, cy in clear:
        dd = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        H *= _smooth((dd - clear_r * 0.4) / (clear_r * 0.6))

    me = bpy.data.meshes.new("Everest")
    verts = np.column_stack([X.ravel(), Y.ravel(), H.ravel()])
    idx = np.arange(n * n).reshape(n, n)
    quads = np.column_stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(),
                             idx[1:, 1:].ravel(), idx[1:, :-1].ravel()])
    me.from_pydata(verts.tolist(), [], quads.tolist())
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("Everest", me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(snow_rock())
    return o


def snow_rock():
    """Snow on gentle slopes, dark rock on steep faces."""
    m = bpy.data.materials.new("SnowRock")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.004
    nz.inputs["Detail"].default_value = 8
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.25
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e0, e1 = ramp.color_ramp.elements
    e0.position, e1.position = 0.74, 0.80
    e0.color = hex_rgba("#2E2F33")
    e1.color = hex_rgba("#F4F7FB")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], add.inputs[0])
    nt.links.new(sep.outputs["Z"], add.inputs[2])
    nt.links.new(add.outputs[0], ramp.inputs["Fac"])
    # MULTIPLY_ADD gives noise*0.25 + normal.z: shift into ramp range
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange")
    nt.links.new(add.outputs[0], rr.inputs["Value"])
    rr.inputs["From Min"].default_value = 0.8
    rr.inputs["From Max"].default_value = 0.9
    rr.inputs["To Min"].default_value = 0.85
    rr.inputs["To Max"].default_value = 0.35
    nt.links.new(rr.outputs["Result"], p.inputs["Roughness"])
    m.diffuse_color = hex_rgba("#E8ECF2")
    return m


def cloud_sea(z, size=60000, density=0.55, scale=0.00025, seed=0):
    """A layer of cloud tops (a textured plane: cheap, reads well from above)."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    o = bpy.context.active_object
    o.name = "Clouds"
    m = bpy.data.materials.new("Clouds")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale * size / 2
    nz.inputs["Detail"].default_value = 10
    nz.inputs["Roughness"].default_value = 0.6
    nz.noise_dimensions = "4D"
    nz.inputs["W"].default_value = seed
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = density
    ramp.color_ramp.elements[1].position = density + 0.12
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Alpha"])
    p.inputs["Base Color"].default_value = (1, 1, 1, 1)
    p.inputs["Roughness"].default_value = 1.0
    p.inputs["Subsurface Weight"].default_value = 0.0
    m.surface_render_method = "BLENDED"
    o.data.materials.append(m)
    return o


def snow_plain(size=200000):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, -1))
    o = bpy.context.active_object
    o.name = "Plain"
    o.data.materials.append(material("Plain", "#EEF2F7", rough=0.7))
    return o
