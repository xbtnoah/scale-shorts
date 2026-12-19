"""Pack each shot's frames into one near-lossless video (build/<short>/<shot>/frames.mp4)
so they are easy to copy to another machine. compose.py reads frames.mp4 when
the frames folder is missing.

Inside Blender's Python console:
  exec(open(r"C:\\...\\scale-shorts\\tools\\pack_frames.py").read())
It waits until gpu_render.py writes ALL DONE, then packs in the background.
"""
import os
import subprocess
import threading
import time

import bpy

ROOT = globals().get("ROOT_OVERRIDE") or os.environ.get("SCALE_ROOT") or os.path.join(
    os.path.expanduser("~"), "Documents", "scale-shorts")
SHORT = os.environ.get("SCALE_SHORT", "examples/liberty-everest")

PACK_EXPR = r'''
import bpy, os, sys
d, out, fps = sys.argv[-3], sys.argv[-2], int(sys.argv[-1])
files = sorted(f for f in os.listdir(d) if f.endswith((".jpg", ".png")))
sc = bpy.context.scene
sc.render.fps = fps
img = bpy.data.images.load(os.path.join(d, files[0]))
sc.render.resolution_x, sc.render.resolution_y = img.size
sc.render.resolution_percentage = 100
se = sc.sequence_editor_create()
strips = se.strips if hasattr(se, "strips") else se.sequences
st = strips.new_image("f", os.path.join(d, files[0]), 1, 1)
for f in files[1:]:
    st.elements.append(f)
sc.frame_start, sc.frame_end = 1, len(files)
r = sc.render
if hasattr(r.image_settings, "media_type"):
    r.image_settings.media_type = "VIDEO"
r.image_settings.file_format = "FFMPEG"
r.ffmpeg.format = "MPEG4"
r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = "PERC_LOSSLESS"
r.ffmpeg.ffmpeg_preset = "GOOD"
r.ffmpeg.audio_codec = "NONE"
sc.view_settings.view_transform = "Standard"
r.filepath = out
bpy.ops.render.render(animation=True)
'''


def _run():
    import json
    name = os.path.basename(SHORT.rstrip("/\\"))
    build = os.path.join(ROOT, "build", name)
    log_path = os.path.join(build, "render.log")
    while True:  # wait for the GPU render to finish
        try:
            if "ALL DONE" in open(log_path, encoding="utf-8", errors="ignore").read():
                break
        except OSError:
            pass
        time.sleep(10)
    short = json.load(open(os.path.join(ROOT, SHORT, "short.json"), encoding="utf-8"))
    with open(os.path.join(build, "pack.log"), "w", encoding="utf-8") as log:
        only = globals().get("ONLY")
        for shot in short["shots"]:
            if only and shot["id"] not in only:
                continue
            d = os.path.join(build, shot["id"], "frames")
            out = os.path.join(build, shot["id"], "frames.mp4")
            cmd = [bpy.app.binary_path, "-b", "--factory-startup", "--python-expr", PACK_EXPR,
                   "--", d, out, str(short.get("fps", 24))]
            r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
            log.write(f"PACKED {shot['id']} code={r.returncode}\n")
            log.flush()
        log.write("PACK DONE\n")


threading.Thread(target=_run, daemon=True).start()
print("scale-shorts: will pack frames into frames.mp4 after the render finishes")
