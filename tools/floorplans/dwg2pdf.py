"""Convert the architect's DWG (exported to DXF with LibreDWG's dwg2dxf) into a layered PDF that
render.py reads like the original drawing PDF.

    dwg2dxf -y -o drawing.dxf drawing.dwg
    python3 tools/floorplans/dwg2pdf.py drawing.dxf drawing.pdf

Each sheet (ground, second floor, rooftop) becomes one A3 page in the same coordinate frame as the
first drawing PDF (2026_0109), so the crops, zones and furniture positions in plans.py still apply.
The architect's many CAD layers are mapped onto the layer names render.py understands:

  ACUT  wall outlines          AWAL  wall poche (filled hatch)     AGRN  planting (GRASS hatch)
  AELE  doors, windows, pools, steps, fixtures                      AFUR  furniture
  ABOV  overhead / hidden lines                                     ADIM  dimension chains
Dimension chains are rebuilt from each DIMENSION's measured points, with 45-degree ticks, so the
values render.py reads are the drawing's own.
"""
import math
import sys
import pymupdf as fitz
from ezdxf import recover
from ezdxf.path import from_hatch, make_path

K = 72 / 25.4 / 100                 # drawing mm -> PDF pt at 1:100
PAGE = (1191, 842)                  # A3 landscape
# sheet frame origin (lower-left, drawing mm) and the offset that puts it on the first PDF's frame
SHEETS = {0: ((134752170, -606625), (-30.75, 23.25)),
          1: ((134794170, -606625), (-40.25, 23.25)),
          2: ((134836170, -606625), (-22.0, 25.25))}
SW, SH = 42000, 29700

LAYER_MAP = {
    "DINDING DL": "ACUT", "DINDING LR": "ACUT", "DINDING": "ACUT", "Dinding luar": "ACUT",
    "AFUR": "AFUR", "ABOV": "ABOV", "B-ABOV-1": "ABOV", "Garis  Putus": "ABOV", "PLAFOND": "ABOV",
}
SKIP = {"ATEX", "TEKS", "KOP", "KOP line", "DEFPOINTS", "DIMENSI", "F-BRDR-8", "center", "ADIM",
        "A-REFS-2", "0-DIM", "DIM"}
WIDTH = {"ACUT": .57, "AELE": .24, "AFUR": .09, "ABOV": .09, "ADIM": .12}


def canon(layer):
    base = layer.split("$")[-1]
    if base in SKIP or layer in SKIP:
        return None
    if "AFUR" in base:
        return "AFUR"
    return LAYER_MAP.get(layer, LAYER_MAP.get(base, "AELE"))


def main(dxf, out):
    doc, _ = recover.readfile(dxf)
    msp = doc.modelspace()
    prims = []          # (layer, kind, data)

    layer_lt = {l.dxf.name: (l.dxf.linetype or "").upper() for l in doc.layers}

    def hidden(e, lay, parent_lt):
        """Hidden and dashed lines are things below the floor drawn (pump room, tanks) or construction
        lines; only the overhead layers (ABOV) keep them, drawn faint."""
        lt = (e.dxf.get("linetype", "BYLAYER") or "BYLAYER").upper()
        if lt == "BYLAYER":
            lt = layer_lt.get(lay, "")
        elif lt == "BYBLOCK":
            lt = parent_lt
        return lt, ("HIDDEN" in lt or "DASH" in lt) and lay.split("$")[-1] not in ("ABOV", "B-ABOV-1")

    def walk(entities, parent=None, depth=0, parent_lt=""):
        for e in entities:
            t = e.dxftype()
            lay = e.dxf.layer if e.dxf.layer != "0" or not parent else parent
            try:
                lt, skip = hidden(e, lay, parent_lt)
                if t == "INSERT" and depth < 8:
                    walk(e.virtual_entities(), lay if lay != "0" else parent, depth + 1, lt)
                    continue
                if skip and t != "DIMENSION" and t != "HATCH":
                    continue
                elif t == "DIMENSION":
                    a = e.dxf.get("angle", 0) or 0
                    p1, p2, dp = e.dxf.defpoint2, e.dxf.defpoint3, e.dxf.defpoint
                    prims.append(("ADIM", "dim", (round(a) % 180, (p1.x, p1.y), (p2.x, p2.y), (dp.x, dp.y))))
                elif t == "HATCH":
                    pat = (e.dxf.pattern_name or "").upper()
                    base = lay.split("$")[-1]
                    kind = ("AWAL" if base in ("Hatch dinding", "Arsir Beton") else
                            "AGRN" if pat == "GRASS" else None)
                    if kind:
                        for p in from_hatch(e):
                            pts = [(v.x, v.y) for v in p.flattening(20)]
                            if len(pts) > 2:
                                prims.append((kind, "fill", pts))
                else:
                    c = canon(lay)
                    if not c:
                        continue
                    if t == "LINE":
                        if (lay.split("$")[-1] == "Garis  Putus" and
                                math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)) > 6000):
                            continue                        # construction grid line
                        prims.append((c, "line", [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]))
                    elif t in ("LWPOLYLINE", "POLYLINE"):
                        if t == "LWPOLYLINE":
                            pv = list(e.get_points("xyb"))
                            if len(pv) > 16 and sum(1 for p in pv if abs(p[2]) > .3) > len(pv) * .6:
                                continue                    # revision cloud, not part of the design
                        pts = [(v.x, v.y) for v in make_path(e).flattening(10)]
                        if len(pts) > 1:
                            prims.append((c, "line", pts))
                    elif t in ("ARC", "CIRCLE", "ELLIPSE", "SPLINE"):
                        pts = [(p.x, p.y) for p in e.flattening(10)]
                        if len(pts) > 1:
                            prims.append((c, "line", pts))
            except Exception:
                pass

    walk(msp)
    pdf = fitz.open()
    ocg = {}
    for sheet, ((x0, y0), (ox, oy)) in SHEETS.items():
        page = pdf.new_page(width=PAGE[0], height=PAGE[1])
        for name in ("AWAL", "AGRN", "ACUT", "AELE", "AFUR", "ABOV", "ADIM"):
            if name not in ocg:
                ocg[name] = pdf.add_ocg(name)

        def P(x, y):
            return fitz.Point((x - x0) * K + ox, (y0 + SH - y) * K + oy)

        def on(pts):
            return any(x0 <= x <= x0 + SW and y0 <= y <= y0 + SH for x, y in pts[:2])

        shapes = {}                                 # one shape per (layer, kind): far fewer PDF objects

        def shape(layer, kind):
            if (layer, kind) not in shapes:
                shapes[(layer, kind)] = page.new_shape()
            return shapes[(layer, kind)]

        for layer, kind, d in prims:
            if kind == "dim":
                ang, p1, p2, dp = d
                if not on([p1, p2]):
                    continue
                if ang in (0, 180):
                    a, b = P(p1[0], dp[1]), P(p2[0], dp[1])
                elif ang == 90:
                    a, b = P(dp[0], p1[1]), P(dp[0], p2[1])
                else:
                    continue
                sh = shape("ADIM", "line")
                sh.draw_line(a, b)
                for q in (a, b):                                    # 45-degree ticks, 8 pt long
                    sh.draw_line(fitz.Point(q.x - 2.83, q.y + 2.83), fitz.Point(q.x + 2.83, q.y - 2.83))
                continue
            if not on(d):
                continue
            pts = [P(x, y) for x, y in d]
            if kind == "fill":                       # one shape each: render.py reads them as polygons
                sh = page.new_shape()
                sh.draw_polyline(pts + [pts[0]])
                sh.finish(color=None, fill=(0, 0, 0), width=0, oc=ocg[layer], closePath=True)
                sh.commit()
            else:
                shape(layer, "line").draw_polyline(pts)
        for (layer, kind), sh in shapes.items():
            if kind == "fill":
                sh.finish(color=None, fill=(0, 0, 0), width=0, oc=ocg[layer], closePath=True, even_odd=False)
            else:
                sh.finish(color=(0, 0, 0), width=WIDTH.get(layer, .24), oc=ocg[layer], closePath=False)
            sh.commit()
    pdf.save(out, garbage=3, deflate=True)
    print("wrote", out, len(prims), "primitives")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
