"""Render every shot of a short on THIS computer's GPU, started from inside the
Blender window (no terminal needed):

  Blender -> Scripting tab -> Python console, paste one line:
  exec(open(r"C:\\path\\to\\scale-shorts\\tools\\gpu_render.py").read())

Runs in the background (Blender stays usable); progress goes to
build/<short>/render.log. Set SHORT below or the SCALE_SHORT env variable.
"""
import os
import subprocess
import threading

import bpy

HERE = os.path.dirname(os.path.dirname(os.path.abspath(
    __file__ if "__file__" in globals() else bpy.path.abspath("//"))))
ROOT = globals().get("ROOT_OVERRIDE") or os.environ.get("SCALE_ROOT") or os.path.join(
    os.path.expanduser("~"), "Documents", "scale-shorts")
SHORT = os.environ.get("SCALE_SHORT", "examples/liberty-everest")


def _run():
    import json
    short_json = os.path.join(ROOT, SHORT, "short.json")
    name = os.path.basename(SHORT.rstrip("/\\"))
    log_path = os.path.join(ROOT, "build", name, "render.log")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as log:
        shots = json.load(open(short_json, encoding="utf-8"))["shots"]
        only = globals().get("ONLY")  # e.g. ONLY = ["s1"] to re-render some shots
        for shot in shots:
            if only and shot["id"] not in only:
                continue
            log.write(f"START {shot['id']}\n")
            log.flush()
            cmd = [bpy.app.binary_path, "-b", "--python-exit-code", "1", "-P",
                   os.path.join(ROOT, "engine", "render_shot.py"), "--",
                   short_json, shot["id"], "--engine", "EEVEE", "--quality", "final", "--jpeg"]
            r = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
            log.write(f"END {shot['id']} code={r.returncode}\n")
            log.flush()
        log.write("ALL DONE\n")
    # then pack every shot into frames.mp4 (easy to copy around)
    g = {"ROOT_OVERRIDE": ROOT, "__name__": "pack", "ONLY": globals().get("ONLY")}
    exec(open(os.path.join(ROOT, "tools", "pack_frames.py"), encoding="utf-8").read(), g)


threading.Thread(target=_run, daemon=True).start()
print("scale-shorts: rendering in the background, see build/<short>/render.log")
