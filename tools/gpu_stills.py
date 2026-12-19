"""Quick look on this computer's GPU: a few EEVEE stills per shot.
Blender -> Scripting -> Python console:
  exec(open(r"C:\\Users\\User\\Documents\\scale-shorts\\tools\\gpu_stills.py").read())
Output: build/<short>/stills/<shot>_<t>.png, log in build/<short>/stills.log
"""
import os
import subprocess
import threading

import bpy

ROOT = globals().get("ROOT_OVERRIDE") or os.path.join(os.path.expanduser("~"), "Documents", "scale-shorts")
SHORT = "examples/liberty-everest"
PICKS = [("g1", 0.5), ("n1", 4.4), ("g2", 2.0), ("e1", 4.0), ("t1", 2.9), ("s1", 3.0), ("s1", 11.5), ("s2", 3.0), ("f1", 4.9)]


def _run():
    import shutil
    name = os.path.basename(SHORT)
    out = os.path.join(ROOT, "build", name, "stills")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(ROOT, "build", name, "stills.log"), "w", encoding="utf-8") as log:
        for shot, t in PICKS:
            cmd = [bpy.app.binary_path, "-b", "-P", os.path.join(ROOT, "engine", "render_shot.py"), "--",
                   os.path.join(ROOT, SHORT, "short.json"), shot, "--engine", "EEVEE", "--quality", "final",
                   "--scale", "50", "--still", str(t)]
            r = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
            src = os.path.join(ROOT, "build", name, shot, "still.png")
            if os.path.exists(src):
                shutil.copy(src, os.path.join(out, f"{shot}_{t}.png"))
            log.write(f"STILL {shot} {t} code={r.returncode}\n")
            log.flush()
        log.write("STILLS DONE\n")


threading.Thread(target=_run, daemon=True).start()
print("scale-shorts: rendering stills in the background")
