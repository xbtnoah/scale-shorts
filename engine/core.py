"""Shared Blender helpers: scene setup, style, materials, camera moves, anchors.

Everything here runs inside Blender (bpy). Templates import it and only
describe *what* is on screen; this file decides *how it looks*.
"""
import math
import json
import os

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


# --------------------------------------------------------------------------- style

def load_style():
    with open(os.path.join(ROOT, "style.json")) as f:
        return json.load(f)


STYLE = load_style()


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    # sRGB -> linear, because Blender colour inputs are linear
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return (*lin, a)


def color(name):
    """A colour from style.json by name, or a raw '#rrggbb'."""
    return hex_rgba(STYLE["colors"].get(name, name))


# --------------------------------------------------------------------------- scene

def reset_scene(fps, seconds, resolution, engine="BLENDER_EEVEE", quality="final"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    s = bpy.context.scene
    s.render.fps = fps
    s.frame_start = 1
    s.frame_end = max(1, int(round(seconds * fps)))
    w, h = resolution
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.resolution_percentage = 100
    s.render.film_transparent = False
    s.render.image_settings.file_format = "PNG"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.render.engine = engine
    if engine == "CYCLES":
        s.cycles.device = "CPU"
        s.cycles.samples = 12 if quality == "preview" else 64
        s.cycles.use_denoising = True
        s.cycles.max_bounces = 4
        if quality == "preview":
            # drafts: fewer light bounces, no caustics -> ~2x faster on CPU
            s.cycles.diffuse_bounces = 2
            s.cycles.glossy_bounces = 2
            s.cycles.transmission_bounces = 4
            s.cycles.transparent_max_bounces = 16
            s.cycles.caustics_reflective = False
            s.cycles.caustics_refractive = False
            s.cycles.use_adaptive_sampling = True
            s.cycles.adaptive_threshold = 0.05
    elif engine == "BLENDER_WORKBENCH":
        sh = s.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_shadows = True
        sh.show_cavity = True
    elif engine.startswith("BLENDER_EEVEE"):
        s.eevee.taa_render_samples = 16 if quality == "preview" else 24
        try:
            s.eevee.use_shadows = True
            s.eevee.use_raytracing = False
        except AttributeError:
            pass
    # new keyframes ease in and out by default -> smooth, "designed" motion
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    return s


def world(top="sky_top", bottom="sky_bottom", strength=1.0):
    """Soft gradient sky: gives the clean, evenly lit studio look."""
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = color(bottom)
    ramp.color_ramp.elements[1].color = color(top)
    nt.links.new(tex.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs[0])
    return w


def sun(rotation=(50, 0, 35), strength=3.0, angle=8):
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy = strength
    d.angle = math.radians(angle)  # wide angle = soft shadows
    o = bpy.data.objects.new("Sun", d)
    o.rotation_euler = [math.radians(a) for a in rotation]
    bpy.context.scene.collection.objects.link(o)
    return o


# --------------------------------------------------------------------------- materials

_MATS = {}


def mat(name, base, rough=0.55, metal=0.0, emit=None, emit_strength=0.0, alpha=1.0):
    key = (name, base, rough, metal, emit, emit_strength, alpha)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = color(base)
    m.diffuse_color = color(base)[:3] + (alpha,)  # what Workbench previews show
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        p.inputs["Emission Color"].default_value = color(emit)
        p.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1.0:
        p.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except AttributeError:
            m.blend_method = "BLEND"
    _MATS[key] = m
    return m


def assign(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def smooth(obj, bevel=0.0, segments=3):
    for p in obj.data.polygons:
        p.use_smooth = True
    if bevel:
        b = obj.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = segments
        b.limit_method = "ANGLE"
    return obj


# --------------------------------------------------------------------------- primitives

def box(name, size, loc=(0, 0, 0), material=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material:
        assign(o, material)
    return smooth(o, bevel)


def cylinder(name, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), material=None, verts=64):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc,
                                        rotation=[math.radians(a) for a in rot], vertices=verts)
    o = bpy.context.active_object
    o.name = name
    if material:
        assign(o, material)
    return smooth(o)


def ground(material_name="ground", size=60, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    g = bpy.context.active_object
    g.name = "Ground"
    return assign(g, mat("ground", material_name, rough=0.9))


def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    bpy.context.scene.collection.objects.link(e)
    if parent:
        e.parent = parent
    return e


# --------------------------------------------------------------------------- animation

def key(obj, path, frame, value=None):
    if value is not None:
        setattr(obj, path, value)
    obj.keyframe_insert(data_path=path, frame=frame)


def fcurves(id_data):
    """All F-curves of an object's action (Blender 4.4+ layered actions and older)."""
    ad = getattr(id_data, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    try:
        return list(act.fcurves)
    except AttributeError:
        pass
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for slot in act.slots:
                cb = strip.channelbag(slot)
                if cb:
                    out.extend(cb.fcurves)
    return out


def loop_linear(id_data):
    """Make every F-curve linear and repeat forever (conveyor belts, gears, packets)."""
    for fc in fcurves(id_data):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        if not any(m.type == "CYCLES" for m in fc.modifiers):
            fc.modifiers.new("CYCLES")


def sec(t):
    """Seconds -> frame number of the current scene."""
    return 1 + int(round(t * bpy.context.scene.render.fps))


# --------------------------------------------------------------------------- camera

def camera(lens=35, fstop=None):
    """fstop: depth of field (2.8 = soft background like the reference). The
    focus follows whatever the camera looks at (look_at / orbit target)."""
    c = bpy.data.cameras.new("Camera")
    c.lens = lens
    if fstop:
        c.dof.use_dof = True
        c.dof.aperture_fstop = fstop
    c.clip_end = 1000
    o = bpy.data.objects.new("Camera", c)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def look_at(cam, target):
    tgt = empty("CamTarget", target)
    t = cam.constraints.new("TRACK_TO")
    t.target = tgt
    t.track_axis = "TRACK_NEGATIVE_Z"
    t.up_axis = "UP_Y"
    cam.data.dof.focus_object = tgt
    return tgt


def orbit(cam, target, radius, height, start_deg, end_deg, t0, t1, steps=6):
    """Slow orbit: the camera never stops moving, like the reference channel."""
    look_at(cam, target)
    for i in range(steps + 1):
        f = i / steps
        a = math.radians(start_deg + (end_deg - start_deg) * f)
        cam.location = (target[0] + radius * math.cos(a), target[1] + radius * math.sin(a), target[2] + height)
        cam.keyframe_insert("location", frame=sec(t0 + (t1 - t0) * f))


def dolly(cam, target, frm, to, t0, t1):
    look_at(cam, target)
    key(cam, "location", sec(t0), Vector(frm))
    key(cam, "location", sec(t1), Vector(to))


# --------------------------------------------------------------------------- anchors

ANCHORS = {}


def anchor(name, obj_or_loc, offset=(0, 0, 0)):
    """Register a 3D point that a 2D label will point at."""
    if isinstance(obj_or_loc, bpy.types.Object):
        e = empty("anchor_" + name, offset, parent=obj_or_loc)
    else:
        e = empty("anchor_" + name, obj_or_loc)
    ANCHORS[name] = e
    return e


def export_anchors(path):
    """Screen position (0..1, origin top-left) of every anchor on every frame."""
    s = bpy.context.scene
    cam = s.camera
    out = {"fps": s.render.fps, "frames": {}}
    for f in range(s.frame_start, s.frame_end + 1):
        s.frame_set(f)
        row = {}
        for name, e in ANCHORS.items():
            p = world_to_camera_view(s, cam, e.matrix_world.translation)
            row[name] = [round(p.x, 4), round(1 - p.y, 4), round(p.z, 3)]
        out["frames"][f] = row
    with open(path, "w") as fh:
        json.dump(out, fh)
