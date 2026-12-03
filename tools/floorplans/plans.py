"""Definitions for every villa and floor, and the build driver.

Coordinates are PDF points on the A3 sheets of the architect's drawing: the masterplan DWG,
revision RCD 30.11.2026, converted with dwg2pdf.py into the frame of the first drawing PDF
(2026_0109 Villa Matteo Luas Bangunan, 05.01.2026), so positions read the same in both.
Villas 1-3 sit on a 7.5 m module (212.6 pt at 1:100), so most of Villa 1's and 3's
zones are Villa 2's shifted; pools and gardens differ and are defined per villa.

Zone forms:
  (material, x, y)            seed: the region under the point (pools, rugs, skylights)
  (material, x0, y0, x1, y1)  every region whose centroid falls inside; first match wins
Regions enclosed by furniture lines become furniture automatically.
"""
import os
import sys
import pymupdf as fitz
from PIL import Image, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
from render import Plan, frame  # noqa: E402

MODULE = 212.6
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONTS = os.path.join(ROOT, "assets", "fonts")

CLIPS = {1: (55, 100, 372, 508), 2: (362, 100, 586, 508), 3: (575, 100, 799, 508), 4: (790, 172, 1068, 595)}
# Site-layer lines that are not the plot boundary (setback line ending at Villa 4's boundary)
SITE_EXCLUDE = {(4, 1): [(978, 462, 1050, 472)], (4, 2): [(978, 462, 1050, 472)]}
FLOORS = [("ground", "Ground Floor", 0), ("second", "Second Floor", 1), ("rooftop", "Rooftop", 2)]


def shift(zones, labels, dx):
    z2 = []
    for z in zones:
        if len(z) == 3:
            z2.append((z[0], z[1] + dx, z[2]))
        else:
            z2.append((z[0], z[1] + dx, z[2], z[3] + dx, z[4]) + tuple(z[5:]))
    l2 = [dict(l, at=(l["at"][0] + dx, l["at"][1])) for l in labels]
    return z2, l2


def L(name, x, y, sub="", **kw):
    return dict(name=name, at=(x, y), sub=sub, **kw)


# ---------------- Villa 2 (template for the 7.5 m module) ----------------
V2_GF_HOUSE = [
    ("rug", 410, 278),
    ("furn:walnut", 370, 365, 392, 435), ("furn:walnut", 419, 413, 447, 436), ("furn:walnut", 490, 413, 516, 436),
    ("terrazzo", 364, 222, 408, 262),
    ("polished_concrete", 405, 225, 586, 262), ("marble", 408, 221.7, 582, 262.8, "paint"),
    ("terrazzo", 364, 432, 442, 466),
    ("stair", 442, 432, 500, 466),
    ("marble", 364, 262, 586, 466),
    ("pavers", 362, 466, 586, 508, "edge"),
]
V2_GF_HOUSE_LABELS = [
    L("Shower", 391, 243), L("Terrace", 495, 242),
    L("Living", 548, 330, "25 m²"), L("Dining + Kitchen", 432, 409, "15 m²"),
    L("Powder", 398, 447, "3 m²"),
]
V2_2F = [
    ("furn", 441, 265), ("furn", 530, 265), ("marble", 440, 302), ("marble", 520, 302),
    ("furn", 398, 318, 426, 342), ("furn", 521, 318, 558, 342),
    ("furn:walnut", 398, 318, 426, 342), ("furn:walnut", 521, 318, 558, 342),
    ("terrazzo", 400, 331, 476, 405, "paint"), ("terrazzo", 477, 331, 551, 405, "paint"),
    ("marble", 364, 222, 586, 404), ("marble", 364, 404, 586, 436), ("stair", 364, 436, 586, 466),
]
V2_2F_LABELS = [
    L("Bedroom", 422, 266, "14 m²"), L("Bedroom", 530, 266, "14 m²"),
    L("Bathroom", 437, 368, "6 m²"), L("Bathroom", 526, 368, "6 m²"), L("Hallway", 476, 420),
]
V2_RT = [
    ("water", 401, 292), ("glass", 489, 421), ("furn:teak", 451.6, 337, 527.6, 366),
    ("pavers", 439, 228, 491, 269, "paint"),          # pump room (raised, FFL +8.400)
    ("stair", 439, 270, 490, 311, "paint"),           # steps down to the jacuzzi (+7.950 / +7.700 / +7.450)
    ("polished_concrete", 364, 218, 586, 404),
    ("polished_concrete", 364, 404, 400, 440), ("stair", 364, 438, 586, 470),
]
V2_RT_LABELS = [L("Rooftop", 545, 393, "33 m²"), L("Jacuzzi", 404, 292, "Optional add-on", light=True),
                L("Pump Room", 465, 248), L("Skylight", 489, 421)]


# ---------------- furniture (decor.py), Villa 2 module ----------------
V2_GF_DECOR = [  # inside the 7.5 m module (same in every villa, Villa 4 shifted)
    ("rug", 403, 270, 494, 348, "#d6cab2"),
    ("console", 374, 270, 383, 340, "#5e4533"),
    ("ottoman", 412, 320, 446, 341),
    ("table_round", 459, 298.5, 11, "#8f6848"),
    ("sofa", 481, 274, 501, 343, 90), ("sofa", 461, 321, 482, 343, 180),
    ("tall_units", 374, 369, 391, 433, 4),
    ("island", 416, 369, 463, 395),
    ("chair", 428, 364, 10, 10, 0, "#9b7250"), ("chair", 449, 364, 10, 10, 0, "#9b7250"),
    ("table", 463, 369, 510, 395, "#b48a62"),
    ("chair", 476.5, 364, 13, 12, 0), ("chair", 498.5, 364, 13, 12, 0),
    ("chair", 476.5, 400, 13, 12, 180), ("chair", 498.5, 400, 13, 12, 180),
    ("tall_units", 421, 416, 445, 433, 1), ("tall_units", 492, 416, 514, 433, 1),
    ("counter", 445, 416, 492, 433, 180, [("sink", 0.3), ("hob", 0.72)]),
    ("pot_plant", 577, 350, 9),
]
STRIP = [("shrub", 373, 128, 9, 0), ("palm", 372, 160, 20), ("shrub", 373, 192, 9, 2), ("shrub", 373, 214, 9, 1)]
GF_OUTSIDE = {  # loungers at the centre and angle of the drawing's own (from its lounger outlines), planting
    1: [("lounger", 233.4, 237.1, 137), ("lounger", 270.1, 237.1, 137),
        ("palm", 92, 152, 15), ("shrub", 101, 195, 9, 1), ("palm", 114, 238, 16), ("shrub", 124, 282, 10, 2),
        ("shrub", 134, 320, 9, 0), ("palm", 141, 360, 14), ("shrub", 149, 400, 7, 1)],
    2: [("lounger", 552.3, 160.9, 72.7), ("lounger", 552.3, 192.9, 72.7)] + STRIP,
    3: [("lounger", 656.7, 240.9, 130.6), ("lounger", 699.0, 239.7, 130.4)],
    4: [("lounger", 879.5, 308.9, 130.6), ("lounger", 922.2, 308.6, 130.5),
        ("palm", 1022, 330, 18), ("shrub", 1026, 380, 12, 1), ("palm", 1030, 440, 20), ("shrub", 1030, 498, 12, 2),
        ("palm", 1034, 546, 18), ("shrub", 812, 581, 10, 0), ("shrub", 852, 582, 10, 2), ("shrub", 892, 581, 10, 1),
        ("shrub", 932, 582, 10, 0), ("shrub", 972, 581, 10, 2), ("shrub", 1012, 582, 10, 1)],
}
V2_2F_DECOR = [
    ("rug", 392, 234, 452, 296, "#d3c6ac"), ("rug", 512, 234, 572, 296, "#d3c6ac"),
    ("bed", 404, 244, 474, 286, 90), ("bed", 492, 244, 560, 286, 270),
    ("nightstand", 462, 230, 474, 242), ("nightstand", 462, 288, 474, 300),
    ("nightstand", 492, 230, 504, 242), ("nightstand", 492, 288, 504, 300),
    ("desk", 374, 244, 382, 286, 270), ("chair", 388, 258, 13, 12, 90),
    ("desk", 575, 244, 583, 286, 90), ("chair", 568, 258, 13, 12, 270),
    ("tall_units", 399, 314, 425, 331, 2), ("tall_units", 527, 314, 552, 331, 2),
]
V2_RT_DECOR = [
    ("lounge_chair", 518.6, 279, -25), ("lounge_chair", 555.6, 279, 25), ("table_round", 537, 289, 6, "#9b7250"),
    ("table", 451.6, 337, 527.6, 366, "#9b7250"),
    ("chair", 460.6, 330, 13, 12, 0, "#9b7250"), ("chair", 479.6, 330, 13, 12, 0, "#9b7250"),
    ("chair", 497.6, 330, 13, 12, 0, "#9b7250"), ("chair", 516.6, 330, 13, 12, 0, "#9b7250"),
    ("chair", 460.6, 374, 13, 12, 180, "#9b7250"), ("chair", 479.6, 374, 13, 12, 180, "#9b7250"),
    ("chair", 497.6, 374, 13, 12, 180, "#9b7250"), ("chair", 516.6, 374, 13, 12, 180, "#9b7250"),
    ("counter", 563, 312, 579, 405, 90, [("sink", 0.14), ("hob", 0.55)]),
    ("pot_plant", 376, 322, 8),
]
CENTRED = {"palm", "shrub", "pot_plant", "toilet", "lounger", "lounge_chair", "basin_round", "table_round", "chair", "scooter"}


def shift_decor(items, dx, dy=0):
    out = []
    for it in items:
        it = list(it)
        it[1] += dx
        it[2] += dy
        if it[0] not in CENTRED:
            it[3] += dx
            it[4] += dy
        out.append(tuple(it))
    return out


V4_SHIFT = (425.4, 68)  # Villa 4's rooms are the 7.5 m module moved by this much on the sheet


# Overflow (infinity) edge on the ocean side of each pool, from the pool-edge lines of revision 30.11.2026.
OVERFLOW = {
    1: [(115.9, 128.2), (295.9, 128.2), (295.9, 137.2), (115.9, 137.2)],
    2: [(387.2, 135.2), (526.9, 143.4), (526.9, 153.1), (387.2, 144.8)],
    3: [(599.8, 153.7), (740.8, 176.3), (741.6, 186.2), (599.8, 163.5)],
    4: [(812.4, 200.6), (921.7, 248.1), (953.4, 248.1), (953.4, 257.8), (919.7, 257.8), (812.4, 211.1)],   # slant, then east
}


# The architect dimensions the pool zone only beside A1 (3730, boundary wall to the terrace line at
# y 224.5). A2 and A3 get the same span measured on the drawing at each pool's west end.
POOL_ZONE_DIMS = {2: [[(124.52, 224.54)]], 3: [[(142.57, 224.54)]]}


def villa_123(n):
    dx = (n - 2) * MODULE
    gf, gfl = shift(V2_GF_HOUSE, V2_GF_HOUSE_LABELS, dx)
    if n == 1:
        # keep the rug and joinery (first 4), replace the module's shower/terrace (next 3) with A1's own
        gf = [("water", 175, 170)] + gf[:4] + [
            ("terrazzo", 157, 212, 197, 262), ("polished_concrete", 195, 213, 372, 262),
            ("marble", 197, 211.8, 366, 262.8, "paint"),
            ("polished_concrete", 298, 112, 368, 212),          # sunken deck (FFL -0.650) and its steps
            ("polished_concrete", 297, 128, 366, 211.6, "cover"),
        ] + gf[7:]
        gfl = [L("Pool", 175, 168, "15 m²", light=True), L("Sunken", 325, 168),
               L("Shower", 177, 240), L("Terrace", 332, 244)] + gfl[2:]
    elif n == 2:
        gf = [("water", 425, 182), ("polished_concrete", 527, 135, 586, 222),
              ("polished_concrete", 528, 130, 582, 221.5, "cover")] + gf
        gfl = [L("Pool", 425, 182, "11.25 m²", light=True), L("Sunbed", 553, 214)] + gfl
    else:
        gf = [("water", 640, 197), ("polished_concrete", 741, 170, 799, 224),
              ("polished_concrete", 742, 170, 794, 224.3, "cover")] + gf
        gfl = [L("Pool", 640, 197, "7.4 m²", light=True)] + [
            dict(l, at=(740, 245)) if l["name"] == "Terrace" else l for l in gfl]
    gf = [("poly", "overflow", OVERFLOW[n])] + gf
    f2, f2l = shift(V2_2F, V2_2F_LABELS, dx)
    rt, rtl = shift(V2_RT, V2_RT_LABELS, dx)
    strip = shift_decor(STRIP[1:], dx) if n == 3 else []
    decor = [shift_decor(V2_GF_DECOR, dx) + GF_OUTSIDE[n] + strip,
             shift_decor(V2_2F_DECOR, dx), shift_decor(V2_RT_DECOR, dx)]
    return [(gf, gfl, decor[0]), (f2, f2l, decor[1]), (rt, rtl, decor[2])]


def villa_4():
    gf = [
        ("furn:walnut", 797, 435, 820, 503), ("furn:walnut", 845, 478, 870, 503), ("furn:walnut", 905, 478, 930, 503),
        ("water", 838, 248), ("rug", 832, 345),
        ("terrazzo", 800, 296, 830, 333), ("polished_concrete", 830, 292, 1003, 333),
        ("marble", 833, 292.6, 1003, 333, "paint"),
        ("polished_concrete", 918, 240, 1006, 290), ("polished_concrete", 795, 172, 1020, 294),
        ("polished_concrete", 954, 244, 1004, 292.4, "cover"),
        ("planting", 1000, 172, 1068, 568, "edge"),
        ("terrazzo", 800, 502, 868, 532), ("stair", 868, 502, 975, 532),
        ("marble", 797, 333, 1003, 532), ("pavers", 797, 532, 1003, 568, "edge"), ("pavers", 797, 531, 1001, 567, "paint"),
        ("planting", 790, 568, 1068, 595, "edge"),
    ]
    gf = [("poly", "overflow", OVERFLOW[4])] + gf
    gfl = [L("Pool", 838, 248, "7.8 m²", light=True),
           L("Shower", 815, 312), L("Terrace", 972, 316),
           L("Living", 968, 378, "25 m²"), L("Dining + Kitchen", 972, 442, "15 m²"),
           L("Powder", 834, 518, "3 m²")]
    f2 = [("furn", 864, 330), ("furn", 955, 330), ("marble", 864, 365), ("marble", 955, 365),
          ("furn", 824, 392, 852, 412), ("furn", 949, 392, 977, 412),
          ("furn:walnut", 824, 392, 852, 412), ("furn:walnut", 949, 392, 977, 412),
          ("terrazzo", 826, 403, 901, 472, "paint"), ("terrazzo", 902, 403, 977, 472, "paint"),
          ("marble", 797, 292, 1006, 472), ("marble", 797, 472, 1006, 501), ("stair", 797, 501, 1006, 532)]
    f2l = [L("Bedroom", 850, 322, "14 m²"), L("Bedroom", 955, 322, "14 m²"),
           L("Bathroom", 864, 425, "6 m²"), L("Bathroom", 940, 425, "6 m²"), L("Hallway", 900, 487)]
    rt, rtl = shift(V2_RT, V2_RT_LABELS, V4_SHIFT[0])
    rt = [(z[0], z[1], z[2] + V4_SHIFT[1]) if len(z) == 3 else
          (z[0], z[1], z[2] + V4_SHIFT[1], z[3], z[4] + V4_SHIFT[1]) + tuple(z[5:]) for z in rt]
    rtl = [dict(l, at=(l["at"][0], l["at"][1] + V4_SHIFT[1])) for l in rtl]
    rtd = shift_decor(V2_RT_DECOR, *V4_SHIFT)
    decor = [shift_decor(V2_GF_DECOR, *V4_SHIFT) + GF_OUTSIDE[4], shift_decor(V2_2F_DECOR, *V4_SHIFT), rtd]
    return [(gf, gfl, decor[0]), (f2, f2l, decor[1]), (rt, rtl, decor[2])]


def fonts():
    head, body = os.path.join(FONTS, "cinzel-latin.woff2"), os.path.join(FONTS, "jost-latin.woff2")
    return {
        "label": ImageFont.truetype(head, 28), "sub": ImageFont.truetype(body, 24),
        "title": ImageFont.truetype(head, 64), "subtitle": ImageFont.truetype(body, 36),
        "num": ImageFont.truetype(body, 26), "numsmall": ImageFont.truetype(body, 20),
        "legend": ImageFont.truetype(body, 26),
        "dim": ImageFont.truetype(body, 24),
    }


def build(pdf, out, only=None):
    os.makedirs(os.path.join(out, "hires"), exist_ok=True)
    doc = fitz.open(pdf)
    F = fonts()
    for n in (1, 2, 3, 4):
        if only and n not in only:
            continue
        defs = villa_123(n) if n < 4 else villa_4()
        sheets = []
        # the ground floor without labels or dimensions, shown faded under the upper floor and roof
        g = Plan(doc[0], CLIPS[n]); g.site_exclude = SITE_EXCLUDE.get((n, 0), ())
        ground_raw, _ = g.render(defs[0][0], [], F, defs[0][2], raw=True)
        for (slug, fname, page), (zones, labels, decor) in zip(FLOORS, defs):
            plan = Plan(doc[page], CLIPS[n])
            plan.site_exclude = SITE_EXCLUDE.get((n, page), ())
            if n in (2, 3):
                plan.shared_from_y = 224.6   # the house from the terrace line down is the same as A1's
                plan.extra_left = POOL_ZONE_DIMS[n] if page < 2 else ()
                plan.skip_left_inside = True
            img, legend = plan.render(zones, labels, F, decor, underlay=ground_raw if page else None)
            os.makedirs(os.path.join(out, "brochure"), exist_ok=True)
            plan_only = img.copy()  # plan + dimensions + labels, no title block: for the brochure page
            plan_only.save(os.path.join(out, "brochure", f"villa-a{n}-{slug}-zoom.webp"), quality=82, method=6)  # full res, viewer
            plan_only.thumbnail((1800, 1800), Image.LANCZOS)
            plan_only.save(os.path.join(out, "brochure", f"villa-a{n}-{slug}.webp"), quality=88, method=6)
            sheet = frame(img, f"Villa A{n}", fname,
                          "Scale 1:100 at 300 dpi  ·  Indicative, architect's revision 30.11.2026", F, legend)
            sheets.append(sheet)
            base = f"villa-a{n}-{slug}"
            sheet.save(os.path.join(out, "hires", base + ".png"), optimize=True)
            web = sheet.copy()
            web.thumbnail((1400, 1400), Image.LANCZOS)
            web.save(os.path.join(out, base + ".webp"), quality=86, method=6)
            print("wrote", base, sheet.size)
        # one landscape board per villa: three floors side by side
        gap = 40
        bw = sum(s.width for s in sheets) + gap * 2
        bh = max(s.height for s in sheets)
        board = Image.new("RGB", (bw, bh), sheets[0].getpixel((5, 5)))
        x = 0
        for s in sheets:
            board.paste(s, (x, 0))
            x += s.width + gap
        board.save(os.path.join(out, "hires", f"villa-a{n}-all-floors.pdf"), resolution=300)
        board.save(os.path.join(out, "hires", f"villa-a{n}-all-floors.jpg"), quality=92)
        web = board.copy()
        web.thumbnail((2400, 2400), Image.LANCZOS)
        web.save(os.path.join(out, f"villa-a{n}-all-floors.webp"), quality=86, method=6)
        print("wrote board", n, board.size)


if __name__ == "__main__":
    only = {int(a) for a in sys.argv[3:]} or None
    build(sys.argv[1], sys.argv[2], only)
