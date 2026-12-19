"""Put the rendered shots together in the giant-scale style:

  - captions: 2-4 words at a time, white with a black outline, key words in yellow
  - callouts: big yellow numbers that count up ("93 M", "8,849 M"), optionally
    pinned to a 3D point (anchor) and joined to it by a thin line
  - counter: a live statue counter that bumps every time one lands
  - flashes, a zoom-punch on every cut, bloom and a soft vignette

  python tools/compose.py examples/liberty-everest/short.json
Output: build/<short>/final.mp4  (silent; add a voice or music in your editor)
Needs: Pillow, numpy, opencv-python, ffmpeg.
"""
import argparse
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine.formats import resolution  # noqa: E402

FONT = os.path.join(ROOT, "assets", "fonts", "InterDisplay-Black.otf")
YELLOW = (255, 210, 63, 255)
WHITE = (255, 255, 255, 255)
BLACK = (0, 0, 0, 255)
_FONTS = {}


def font(size):
    size = max(8, int(size))
    if size not in _FONTS:
        _FONTS[size] = ImageFont.truetype(FONT, size)
    return _FONTS[size]


def ease_out_back(x):
    x = max(0.0, min(1.0, x))
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


# --------------------------------------------------------------------------- drawing

def text_block(d, xy, words, size, hl=()):
    """Draw a line of words centred on xy; words in `hl` are yellow."""
    f = font(size)
    stroke = max(3, int(size * 0.13))
    space = f.getlength(" ") + stroke * 1.2
    widths = [f.getlength(w) for w in words]
    total = sum(widths) + space * (len(words) - 1)
    x = xy[0] - total / 2
    for w, wd in zip(words, widths):
        clean = re.sub(r"[^\w']", "", w).lower()
        col = YELLOW if clean in hl else WHITE
        d.text((x, xy[1]), w, font=f, fill=col, stroke_width=stroke, stroke_fill=BLACK, anchor="lm")
        x += wd + space


def wrap(words, size, max_w):
    f = font(size)
    lines, cur = [], []
    for w in words:
        test = cur + [w]
        if cur and f.getlength(" ".join(test)) > max_w:
            lines.append(cur)
            cur = [w]
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def draw_caption(img, cap, t, k):
    W, H = img.size
    if not (cap["from"] <= t < cap["to"]):
        return
    g = ease_out_back((t - cap["from"]) / 0.22)
    size = cap.get("size", 76) * k * (0.75 + 0.25 * g)
    hl = [h.lower() for h in cap.get("hl", [])]
    d = ImageDraw.Draw(img, "RGBA")
    lines = wrap(cap["text"].split(), size, W * 0.86)
    y = H * cap.get("y", 0.72) - (len(lines) - 1) * size * 0.6
    for ln in lines:
        text_block(d, (W / 2, y), ln, size, hl)
        y += size * 1.18


def fmt_number(template, value):
    """'8,849 M' -> same template with the number replaced by value."""
    m = re.search(r"[\d,\.]+", template)
    if not m:
        return template
    num = m.group(0)
    decimals = len(num.split(".")[1]) if "." in num else 0
    s = f"{value:,.{decimals}f}" if "," in num else f"{value:.{decimals}f}"
    return template[:m.start()] + s + template[m.end():]


def draw_callout(img, c, t, k, anchors):
    W, H = img.size
    t0, t1 = c["from"], c.get("to", 1e9)
    if not (t0 <= t < t1):
        return
    g = ease_out_back((t - t0) / 0.3)
    text = c["text"]
    m = re.search(r"[\d,\.]+", text)
    if m and c.get("count", True):
        target = float(m.group(0).replace(",", ""))
        text = fmt_number(text, target * ease_out((t - t0) / c.get("count_for", 0.8)))
    size = c.get("size", 120) * k * max(0.05, g)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = W / 2, H * c.get("y", 0.2)
    pt = anchors.get(c.get("anchor")) if c.get("anchor") else None
    if pt and 0 < pt[0] < 1 and 0 < pt[1] < 1 and pt[2] > 0:
        px, py = pt[0] * W, pt[1] * H
        a = int(230 * min(1, max(0, g)))
        d.line([(cx, cy + size * 0.55), (px, py)], fill=(255, 210, 63, a), width=max(2, int(5 * k)))
        r = 9 * k
        d.ellipse([px - r, py - r, px + r, py + r], fill=YELLOW, outline=BLACK, width=max(1, int(3 * k)))
    col = YELLOW if c.get("color", "yellow") == "yellow" else (255, 80, 64, 255)
    d.text((cx, cy), text, font=font(size), fill=col, stroke_width=max(3, int(size * 0.09)),
           stroke_fill=BLACK, anchor="mm")
    if c.get("sub"):
        fs = 46 * k * max(0.05, g)
        d.text((cx, cy + size * 0.66), c["sub"], font=font(fs), fill=WHITE,
               stroke_width=max(2, int(fs * 0.12)), stroke_fill=BLACK, anchor="mm")


def draw_counter(img, c, t, k):
    if not (c.get("from", 0) <= t < c.get("to", 1e9)):
        return
    W, H = img.size
    times = c.get("times", [])
    n = c.get("start", 1) + sum(1 for x in times if x <= t)
    last = max([x for x in times if x <= t], default=-9)
    bump = max(0.0, 1 - (t - last) / 0.18)
    size = c.get("size", 150) * k * (1 + 0.18 * bump)
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = W / 2, H * c.get("y", 0.12)
    d.text((cx, cy), f"{n}", font=font(size), fill=YELLOW, stroke_width=max(3, int(size * 0.08)),
           stroke_fill=BLACK, anchor="mm")
    lab = c.get("label", "")
    if lab:
        fs = 42 * k
        d.text((cx, cy + 105 * k), lab, font=font(fs), fill=WHITE, stroke_width=4, stroke_fill=BLACK, anchor="mm")


# --------------------------------------------------------------------------- image fx

def bloom(arr, strength=0.35, thresh=242):
    small = cv2.resize(arr, (arr.shape[1] // 4, arr.shape[0] // 4), interpolation=cv2.INTER_AREA)
    lum = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    mask = (lum > thresh).astype(np.uint8) * 255
    bright = cv2.bitwise_and(small, small, mask=mask)
    glow = cv2.addWeighted(cv2.GaussianBlur(bright, (0, 0), 10), 0.6, cv2.GaussianBlur(bright, (0, 0), 3), 0.6, 0)
    glow = cv2.resize(glow, (arr.shape[1], arr.shape[0]), interpolation=cv2.INTER_LINEAR)
    return cv2.add(arr, cv2.convertScaleAbs(glow, alpha=strength))


_VIG = {}


def vignette(arr, amount=0.25):
    h, w = arr.shape[:2]
    if (w, h) not in _VIG:
        y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
        v = 1 - amount * np.clip((x * x * 0.6 + y * y * 0.8) - 0.15, 0, 1)
        _VIG[(w, h)] = (np.dstack([v] * 3) * 256).astype(np.uint16)
    return ((arr.astype(np.uint16) * _VIG[(w, h)]) >> 8).astype(np.uint8)


def punch(img, j, n=5, amount=0.07):
    """Zoom-punch on the first frames of a cut."""
    if j >= n:
        return img
    z = 1 + amount * (1 - j / n) ** 2
    W, H = img.size
    w2, h2 = int(W / z), int(H / z)
    x0, y0 = (W - w2) // 2, (H - h2) // 2
    return img.crop((x0, y0, x0 + w2, y0 + h2)).resize((W, H), Image.BICUBIC)


# --------------------------------------------------------------------------- main

def frame_files(folder):
    out = {}
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            m = re.match(r"(\d+)\.(png|jpg|jpeg)$", f.lower())
            if m:
                out[int(m.group(1))] = os.path.join(folder, f)
    return out


def unpack_mp4(sd):
    """Frames packed as frames.mp4 (tools/pack_frames.py) -> frames/ folder."""
    mp4 = os.path.join(sd, "frames.mp4")
    fd = os.path.join(sd, "frames")
    if os.path.exists(mp4) and not frame_files(fd):
        os.makedirs(fd, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-q:v", "2", os.path.join(fd, "%04d.jpg")], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("short")
    ap.add_argument("--scale", type=float, default=1.0, help="output size factor (0.5 for drafts)")
    ap.add_argument("--out", default=None)
    o = ap.parse_args()
    short = json.load(open(o.short))
    name = os.path.basename(os.path.dirname(os.path.abspath(o.short)))
    build = os.path.join(ROOT, "build", name)
    fps = short.get("fps", 24)
    W, H = resolution(short)
    W, H = int(W * o.scale) // 2 * 2, int(H * o.scale) // 2 * 2
    k = W / 1080
    out = o.out or os.path.join(build, "final.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
                           "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", out],
                          stdin=subprocess.PIPE)
    for si, shot in enumerate(short["shots"]):
        sd = os.path.join(build, shot["id"])
        unpack_mp4(sd)
        by_num = frame_files(os.path.join(sd, "frames"))
        n = int(round(shot["seconds"] * fps))
        anchors = {}
        apath = os.path.join(sd, "anchors.json")
        if os.path.exists(apath):
            anchors = json.load(open(apath))["frames"]
        last = by_num[min(by_num)] if by_num else None
        cache = (None, None)
        for j in range(n):
            fn = j + 1
            if fn in by_num:
                last = by_num[fn]
            if cache[0] != last:
                base = Image.open(last).convert("RGB").resize((W, H), Image.BICUBIC) if last else Image.new("RGB", (W, H))
                cache = (last, base)
            img = cache[1]
            t = j / fps
            if si > 0:
                img = punch(img, j)
            arr = vignette(bloom(np.asarray(img)))
            img = Image.fromarray(arr).convert("RGBA")
            for fl in shot.get("flash", []):
                if 0 <= t - fl < 0.3:
                    a = 1 - (t - fl) / 0.3
                    img = Image.alpha_composite(img, Image.new("RGBA", img.size, (255, 250, 235, int(255 * a))))
            anc = anchors.get(str(fn), {})
            for c in shot.get("callouts", []):
                draw_callout(img, c, t, k, anc)
            if shot.get("counter"):
                draw_counter(img, shot["counter"], t, k)
            for cap in shot.get("captions", []):
                draw_caption(img, cap, t, k)
            ff.stdin.write(img.convert("RGB").tobytes())
        print("shot", shot["id"], "done", flush=True)
    ff.stdin.close()
    ff.wait()
    print("OUT", out)


if __name__ == "__main__":
    main()
