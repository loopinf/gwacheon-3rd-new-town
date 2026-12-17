"""원도면 위에 현재 지도(OSM 선)와 디지타이즈 블록을 겹쳐 그린 대조 이미지를 만든다.

'블록이 도로 위에 있다' 같은 의심은 반드시 이 이미지로 원도면과 직접 대조해 판단한다.
현재 도로가 원도면에 없으면 = 계획상 이설·지하화·폐도 후보(근거 문서를 찾아 확인). 원도면에도 도로가 있으면 = 디지타이즈/변환 오류.

사용:
  python3 tools/overlay_check.py data/geo/transform.json --basemap data/geo/basemap-osm.geojson \
      --blocks data/geo/blocks.geojson --out docs/check-overlay.png [--focus M-3] [--kinds trunk,primary,river]
"""
import json, math, argparse
import numpy as np
from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("transform"); ap.add_argument("--image"); ap.add_argument("--basemap"); ap.add_argument("--blocks")
ap.add_argument("--out", required=True); ap.add_argument("--focus"); ap.add_argument("--kinds", default="trunk,primary,tertiary,river,rail")
ap.add_argument("--scale", type=float, default=2.0); ap.add_argument("--pad", type=int, default=60)
a = ap.parse_args()
t = json.load(open(a.transform, encoding="utf-8")); c = t["coef"]; lat0, lon0 = t["origin"]
KX = math.cos(math.radians(lat0)) * 111320; KY = 110574
M = np.array([[c[1], c[2]], [c[4], c[5]]]); Mi = np.linalg.inv(M)
def ll2uv(lon, lat):
    x, y = (lon - lon0) * KX - c[0], (lat - lat0) * KY - c[3]; u, v = Mi @ [x, y]; return u * a.scale, v * a.scale
im = Image.open(a.image or t["image"]).convert("RGBA")
bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
im = bg.resize((int(im.width * a.scale), int(im.height * a.scale)), Image.LANCZOS)
d = ImageDraw.Draw(im, "RGBA")
COL = {"trunk": (220, 0, 0, 230), "primary": (230, 90, 0, 220), "tertiary": (200, 120, 0, 180), "river": (0, 90, 255, 220), "rail": (60, 60, 60, 220)}
kinds = a.kinds.split(",")
def lines_of(g):
    if g["type"] == "LineString": return [g["coordinates"]]
    if g["type"] == "MultiLineString": return g["coordinates"]
    if g["type"] == "Polygon": return [g["coordinates"][0]]
    if g["type"] == "MultiPolygon": return [p[0] for p in g["coordinates"]]
    return []
if a.basemap:
    for f in json.load(open(a.basemap, encoding="utf-8"))["features"]:
        k = f["properties"].get("kind")
        if k in kinds:
            for ln in lines_of(f["geometry"]): d.line([ll2uv(*p[:2]) for p in ln], fill=COL.get(k, (0, 0, 0, 200)), width=int(3 * a.scale / 2) + 1)
focus_box = None
if a.blocks:
    for f in json.load(open(a.blocks, encoding="utf-8"))["features"]:
        n = f["properties"].get("block"); hit = n == a.focus
        for ln in lines_of(f["geometry"]):
            pts = [ll2uv(*p[:2]) for p in ln]
            d.line(pts + [pts[0]], fill=(0, 0, 0, 255) if hit else (0, 0, 0, 140), width=4 if hit else 2)
            if hit:
                xs, ys = zip(*pts); focus_box = (min(xs), min(ys), max(xs), max(ys))
if focus_box:
    p = a.pad * a.scale; x0, y0, x1, y1 = focus_box; w = max(x1 - x0, y1 - y0) + 2 * p
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    im = im.crop((int(cx - w / 2), int(cy - w / 2), int(cx + w / 2), int(cy + w / 2)))
im.convert("RGB").save(a.out)
print("저장:", a.out, im.size, "| 빨강=현재 간선도로, 파랑=현재 하천, 검정=디지타이즈 블록")
