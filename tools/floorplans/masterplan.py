"""Masterplan for the brochure: the four plots rendered as one site, plus the plot outlines.

Usage: python3 tools/floorplans/masterplan.py <architect pdf> brochure/img
Writes masterplan.webp (the rendered site, no text) and prints the plot outlines as
percentages of the image, ready for the SITE_PLOTS table in brochure/index.html.

Plot outlines: the site boundary from the masterplan sheet (A.01.01), split at the centre of
the party walls between villas. Each plot runs from the north boundary down through its stretch
of the access road and green buffer; the areas this gives match the price list
(A1 147.6, A2 121.6, A3 114.1, A4 110.8 sqm).
"""
import os
import sys
import pymupdf as fitz
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
import plans  # noqa: E402
from render import Plan  # noqa: E402

CLIP = (50, 98, 1072, 594)
SITE = [(58.2, 123.0), (87.0, 109.9), (206.2, 105.9), (352.9, 118.6), (446.5, 123.1), (574.7, 133.9),
        (666.0, 149.4), (787.6, 174.2), (864.1, 205.8), (972.9, 252.3), (1017.1, 291.7), (1029.9, 330.9),
        (1047.8, 429.5), (1063.7, 506.1), (1060.4, 586.0), (135.8, 586.0), (158.4, 423.9), (115.3, 299.5),
        (87.1, 212.6)]
PARTY_WALLS = [369.7, 582.2, 794.8]          # centre lines between A1|A2, A2|A3, A3|A4
ROAD = (501.0, 569.0)                         # access road band (y), below the villa parking
PT2M = 25.4 / 72 / 1000 * 100                 # 1 pt on the 1:100 sheet = 0.03528 m


def clip_x(poly, x, keep_left):
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        ina = a[0] <= x if keep_left else a[0] >= x
        inb = b[0] <= x if keep_left else b[0] >= x
        if ina:
            out.append(a)
        if ina != inb:
            t = (x - a[0]) / (b[0] - a[0])
            out.append((x, a[1] + t * (b[1] - a[1])))
    return out


def area(p):
    return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2


def plots():
    out, rest = [], SITE
    for x in PARTY_WALLS:
        out.append(clip_x(rest, x, True))
        rest = clip_x(rest, x, False)
    return out + [rest]


def main(pdf, outdir):
    doc = fitz.open(pdf)
    F = plans.fonts()
    zones, decor = [], []
    for n in (1, 2, 3, 4):
        gz, _, gd = (plans.villa_123(n) if n < 4 else plans.villa_4())[0]
        zones += gz
        decor += gd or []
    # shared strips along the south edge, painted over whatever region the flood fill joined them to
    zones = [("poly", "concrete", [(136, ROAD[0]), (794.8, ROAD[0]), (794.8, ROAD[1]), (136, ROAD[1])]),
             ("poly", "planting", [(136, ROAD[1]), (1061, ROAD[1]), (1061, 582), (136, 582)])] + zones
    plan = Plan(doc[0], CLIP)
    img, _ = plan.render(zones, [], F, decor, raw=True)
    # outside the site boundary: plain paper
    from PIL import ImageDraw, ImageChops
    S = img.width / (CLIP[2] - CLIP[0])
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).polygon([((x - CLIP[0]) * S, (y - CLIP[1]) * S) for x, y in SITE], fill=255)
    mask = mask.filter(__import__("PIL.ImageFilter", fromlist=["x"]).MaxFilter(9))   # keep the boundary wall
    img = img.convert("RGBA")
    img.putalpha(mask)                         # transparent outside the site: it sits on the page itself
    os.makedirs(outdir, exist_ok=True)
    img.save(os.path.join(outdir, "masterplan-full.png"))
    web = img.copy()
    web.thumbnail((2000, 2000), Image.LANCZOS)
    web.save(os.path.join(outdir, "masterplan.webp"), quality=86, method=6)
    w, h = CLIP[2] - CLIP[0], CLIP[3] - CLIP[1]
    print("image", web.size, "aspect", round(w / h, 4))
    for n, p in enumerate(plots(), 1):
        pts = " ".join(f"{(x - CLIP[0]) / w * 100:.2f},{(y - CLIP[1]) / h * 100:.2f}" for x, y in p)
        cx = sum(x for x, _ in p) / len(p)
        print(f"A{n}  {area(p) * PT2M ** 2:.1f} sqm  centre-x {(cx - CLIP[0]) / w * 100:.1f}%  '{pts}'")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
