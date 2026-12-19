"""Render one shot of a short.

Works two ways:
  blender -b -P engine/render_shot.py -- shorts/my-short/short.json s1 [options]
  python engine/render_shot.py shorts/my-short/short.json s1 [options]   (pip install bpy)

options:
  --engine EEVEE|CYCLES|WORKBENCH   default EEVEE (fast on any GPU)
  --quality preview|final           default final
  --scale 50                        render at 50% resolution (quick tests)
  --still 2.5                       render only the frame at 2.5 s -> still.png
  --frames 1-48                     render only part of the shot (split long renders)
  --step 2                          draft: every 2nd frame (compose repeats frames to fill gaps)

Output: build/<short>/<shot>/frames/0001.png ... + anchors.json
"""
import argparse
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from engine import core  # noqa: E402
from engine.formats import resolution  # noqa: E402

ENGINES = {"EEVEE": "BLENDER_EEVEE", "CYCLES": "CYCLES", "WORKBENCH": "BLENDER_WORKBENCH"}


def args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    a = argparse.ArgumentParser()
    a.add_argument("short")
    a.add_argument("shot")
    a.add_argument("--engine", default="EEVEE", choices=list(ENGINES))
    a.add_argument("--quality", default="final", choices=["preview", "final"])
    a.add_argument("--scale", type=int, default=100)
    a.add_argument("--still", type=float, default=None)
    a.add_argument("--frames", default=None)
    a.add_argument("--step", type=int, default=1)
    a.add_argument("--jpeg", action="store_true", help="frames as JPEG (10x smaller, to copy them around)")
    return a.parse_args(argv)


def main():
    o = args()
    with open(o.short) as f:
        short = json.load(f)
    shot = next(s for s in short["shots"] if s["id"] == o.shot)
    fps = short.get("fps", 30)
    res = resolution(short)
    s = core.reset_scene(fps, shot["seconds"], res, ENGINES[o.engine], o.quality)
    s.render.resolution_percentage = o.scale

    tpl = importlib.import_module("engine.templates." + shot["template"])
    if shot["template"] == "custom":
        tpl.SHORT_DIR = os.path.dirname(os.path.abspath(o.short))
    core.ANCHORS.clear()
    tpl.build(shot.get("params", {}), shot["seconds"])

    name = os.path.basename(os.path.dirname(os.path.abspath(o.short)))
    out = os.path.join(ROOT, "build", name, o.shot)
    os.makedirs(os.path.join(out, "frames"), exist_ok=True)

    if o.still is not None:
        s.frame_set(core.sec(o.still))
        s.render.filepath = os.path.join(out, "still.png")
        bpy.ops.render.render(write_still=True)
        print("STILL", s.render.filepath)
        return

    core.export_anchors(os.path.join(out, "anchors.json"))
    if o.frames:
        a, b = (int(x) for x in o.frames.split("-"))
        s.frame_start, s.frame_end = a, min(b, s.frame_end)
    s.frame_step = o.step
    if o.jpeg:
        s.render.image_settings.file_format = "JPEG"
        s.render.image_settings.quality = 93
    s.render.filepath = os.path.join(out, "frames", "")
    bpy.ops.render.render(animation=True)
    print("DONE", out)


if __name__ == "__main__":
    main()
