# scale-shorts — notes for Claude

Goal: vertical 40–60 s Shorts that answer one absurd giant-scale question with real numbers.

Rules
- Units are metres. Look up every number (official sources) and list it in short.json "sources".
- Hook in the first 2 s: the question as a caption + the most spectacular frame.
- One cut every 1–3 s; the camera never stops moving; flash or zoom-punch on cuts.
- Captions 2–4 words, key word in yellow. Big numbers as callouts that count up.
- Twist near the end (e.g. "95… still 15 m short"), then the payoff.
- Render: GPU (EEVEE) on the user's PC via tools/gpu_render.py; check stills first with tools/gpu_stills.py.
- No music baked in; the user adds sound.
