"""Political globe texture: countries in soft colours, white borders, chosen
countries filled with their flag, and one state outlined in gold.

  python tools/make_globe_texture.py --flags us,ca,mx,np,cn,in,bt,bd,pk,mm --state "New York"

Data: world-atlas / us-atlas (Natural Earth + US Census, public domain), flags
from flag-icons (MIT). Run once; writes assets/textures/earth_political.png
(equirectangular, longitude -180..180 left to right, latitude 90..-90 top to bottom).
"""
import argparse
import json
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = os.path.join(ROOT, "assets", "geo")

NAMES = {"us": "United States of America", "ca": "Canada", "mx": "Mexico", "np": "Nepal",
         "cn": "China", "in": "India", "bt": "Bhutan", "bd": "Bangladesh", "pk": "Pakistan",
         "mm": "Myanmar"}


def rings(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


_ZIP = None


def load_flag(code):
    """Flag PNG from assets/geo/flags/<code>.png or assets/geo/flags.zip."""
    global _ZIP
    p = os.path.join(GEO, "flags", f"{code}.png")
    if os.path.exists(p):
        return Image.open(p).convert("RGBA")
    zp = os.path.join(GEO, "flags.zip")
    if os.path.exists(zp):
        import io
        import zipfile
        if _ZIP is None:
            _ZIP = zipfile.ZipFile(zp)
        try:
            return Image.open(io.BytesIO(_ZIP.read(f"{code}.png"))).convert("RGBA")
        except KeyError:
            return None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--flags", default="all")
    ap.add_argument("--state", default="New York")
    ap.add_argument("--width", type=int, default=8192)
    ap.add_argument("--out", default=os.path.join(ROOT, "assets", "textures", "earth_political.png"))
    o = ap.parse_args()
    W, H = o.width, o.width // 2

    def px(lon, lat):
        return ((lon + 180) / 360 * W, (90 - lat) / 180 * H)

    def unwrap(ring):
        """Make longitudes continuous across the 180th meridian."""
        out, prev = [], None
        for lon, lat in ring:
            if prev is not None:
                while lon - prev > 180:
                    lon -= 360
                while lon - prev < -180:
                    lon += 360
            out.append((lon, lat))
            prev = lon
        return out

    def copies(ring):
        """Pixel rings for a ring, shifted by the map width where needed."""
        r = unwrap(ring)
        base = [px(*p) for p in r]
        lo, hi = min(x for x, _ in base), max(x for x, _ in base)
        outs = [base]
        if lo < 0:
            outs.append([(x + W, y) for x, y in base])
        if hi > W:
            outs.append([(x - W, y) for x, y in base])
        return outs

    def lines(ring):
        """Pixel polylines, broken where a ring jumps across the map edge."""
        segs, cur, prev = [], [], None
        for lon, lat in ring:
            if prev is not None and abs(lon - prev) > 180:
                segs.append(cur)
                cur = []
            cur.append(px(lon, lat))
            prev = lon
        segs.append(cur)
        return [s for s in segs if len(s) > 1]

    countries = json.load(open(os.path.join(GEO, "countries.geojson")))["features"]
    rnd = random.Random(3)
    img = Image.new("RGB", (W, H), (22, 78, 138))       # ocean
    # subtle ocean depth gradient
    d = ImageDraw.Draw(img)
    pal = [(196, 214, 160), (222, 206, 160), (206, 190, 170), (180, 204, 176), (214, 196, 150), (200, 210, 186)]
    for f in countries:
        col = pal[rnd.randrange(len(pal))]
        for poly in rings(f["geometry"]):
            for r in copies(poly[0]):
                d.polygon(r, fill=col)
            for hole in poly[1:]:
                for r in copies(hole):
                    d.polygon(r, fill=(22, 78, 138))

    # flags, clipped to each country, mapped onto its largest landmass's box
    name2iso = json.load(open(os.path.join(GEO, "name2iso.json")))
    if o.flags == "all":
        todo = [(f, name2iso.get(f["properties"]["name"])) for f in countries]
    else:
        codes = [c for c in o.flags.split(",") if c]
        todo = [(f, name2iso.get(f["properties"]["name"])) for f in countries
                if name2iso.get(f["properties"]["name"]) in codes]
    for f, code in todo:
        if not code:
            continue
        flag = load_flag(code)
        if flag is None:
            continue
        polys = rings(f["geometry"])
        main_poly = max(polys, key=lambda p: len(p[0]))
        pts = [px(*p) for p in unwrap(main_poly[0])]
        xs, ys = zip(*pts)
        x0, x1, y0, y1 = int(min(xs)), int(max(xs)) + 1, int(min(ys)), int(max(ys)) + 1
        fl = flag.resize((max(1, x1 - x0), max(1, y1 - y0)), Image.LANCZOS)
        avg = tuple(int(v) for v in np.asarray(flag.convert("RGB")).reshape(-1, 3).mean(0))
        # work in a local window around the country (fast), with wrap copies
        bx0 = min(x0, *(min(x for x, _ in r) for poly in polys for r in copies(poly[0]))) - 2
        for poly in polys:
            for r in copies(poly[0]):
                rx0 = int(min(x for x, _ in r)) - 2
                ry0 = int(min(y for _, y in r)) - 2
                rx1 = int(max(x for x, _ in r)) + 3
                ry1 = int(max(y for _, y in r)) + 3
                cx0, cy0 = max(rx0, 0), max(ry0, 0)
                cx1, cy1 = min(rx1, W), min(ry1, H)
                if cx1 <= cx0 or cy1 <= cy0:
                    continue
                w_, h_ = cx1 - cx0, cy1 - cy0
                mask = Image.new("L", (w_, h_), 0)
                ImageDraw.Draw(mask).polygon([(x - cx0, y - cy0) for x, y in r], fill=255)
                tile = Image.new("RGBA", (w_, h_), avg + (255,))
                # place the flag where it sits for this copy (shift by whole map widths)
                shift = round((min(x for x, _ in r) - min(x for x, _ in [px(*q) for q in unwrap(poly[0])])) / W) * W
                tile.paste(fl, (x0 + shift - cx0, y0 - cy0), fl)
                img.paste(tile.convert("RGB"), (cx0, cy0), mask)

    # borders: dark coast, white country lines
    d = ImageDraw.Draw(img)
    lw = max(2, W // 2600)
    for f in countries:
        for poly in rings(f["geometry"]):
            for s in lines(poly[0]):
                d.line(s, fill=(255, 255, 255), width=lw, joint="curve")

    # US states (thin) and the chosen state in gold
    st = json.load(open(os.path.join(GEO, "states.geojson")))["features"]
    for f in st:
        gold = f["properties"]["name"] == o.state
        for poly in rings(f["geometry"]):
            if gold:
                continue
            for s in lines(poly[0]):
                d.line(s, fill=(255, 255, 255), width=max(1, lw // 2))
    for f in st:
        if f["properties"]["name"] == o.state:
            for poly in rings(f["geometry"]):
                for s in lines(poly[0]):
                    d.line(s, fill=(255, 200, 40), width=lw * 3, joint="curve")

    os.makedirs(os.path.dirname(o.out), exist_ok=True)
    img.save(o.out)
    print("wrote", o.out, img.size)


if __name__ == "__main__":
    main()
