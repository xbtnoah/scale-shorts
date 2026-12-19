# scale-shorts

Giant-scale 3D Shorts made by Claude + Blender, for free.
"How many Statues of Liberty to reach the top of Everest?" — one question, real numbers, 40–60 seconds, vertical.

![preview](docs/preview.jpg)

## What you get
- **Real-world scale.** Everything is in metres, so the numbers on screen are the numbers in the scene
  (Statue of Liberty 92.99 m ground to torch, Everest 8,848.86 m).
- **Building blocks** (`engine/scale.py`): golden-hour sky, procedural Everest massif, the Statue of Liberty
  (3D scan) on a pedestal built to real proportions, glowing measuring bars, cloud layers.
- **Political globe**: every country filled with its flag, white borders, US states, one state outlined in gold
  (`tools/make_globe_texture.py` rebuilds it, e.g. with another state).
- **Shots** (`engine/templates/liberty_everest.py`): globe dive to New York, measure the statue, a jet flies the
  great-circle route to the Himalaya drawing a gold line, measure Everest, teleport, stack statues with a climbing camera, the "15 m short" twist, the finale.
- **Compose** (`tools/compose.py`): 2–4 word captions with yellow key words, count-up callouts pinned to 3D points,
  a live counter that bumps on every landing, zoom-punch cuts, bloom, vignette.

## Install (Windows)
1. Install [Blender 5.x](https://www.blender.org/download/), Python 3 (`pip install -r requirements.txt`) and ffmpeg.
2. `git clone https://github.com/xbtnoah/scale-shorts` into `Documents`.

## Make the video
Render on your GPU from inside Blender (no terminal): **Scripting** tab → Python console:
```python
exec(open(r"C:\Users\<you>\Documents\scale-shorts\tools\gpu_render.py", encoding="utf-8").read())
```
It renders every shot with EEVEE in the background (progress in `build/liberty-everest/render.log`),
then packs each shot into `frames.mp4`. Then:
```
python tools/compose.py examples/liberty-everest/short.json
```
→ `build/liberty-everest/final.mp4`. Add a voice-over or music in any editor.

Quick look first: `tools/gpu_stills.py` renders 9 stills in about a minute.

## Make your own
Ask Claude: *"Using scale-shorts, make 'How many school buses fit inside the Great Pyramid?'"*.
Copy `examples/liberty-everest`, change the shots and the captions in `short.json`
(`captions`, `callouts`, `counter`, `flash`) and add a template next to `liberty_everest.py`.

## Credits
- Statue 3D scan: "Statue Of Liberty Bronze Model" by jerryfisher, CC BY 4.0 —
  https://sketchfab.com/3d-models/statue-of-liberty-bronze-model-5b9aa58d51624f01b9009b52379bf18a
- Borders: world-atlas / us-atlas (Natural Earth + US Census, public domain). Flags: flag-icons (MIT). Font: Inter (OFL).
- Heights: National Park Service (Statue of Liberty), China–Nepal survey 2020 (Everest).

MIT for the code.
