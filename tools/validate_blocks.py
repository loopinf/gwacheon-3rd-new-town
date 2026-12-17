"""블록 GeoJSON 자동 검증: 숫자 불변식, 면적 비교, 도로·하천 관통, 랜드마크 겹침.

사용:
  python3 tools/validate_blocks.py data/geo/blocks.geojson --basemap data/geo/basemap-osm.geojson \
      --origin 37.445,127.010 --expect-total 10204 --expect-public 3425 [--extra-households 380] [--json out.json]

blocks 속성: block, type, households, plan_area_m2 (있으면 면적 비교)
basemap: LineString 속성 kind(trunk/primary/tertiary/river/rail/track…), name. Polygon = 랜드마크(겹치면 안 되는 시설)
종료 코드: 숫자 불변식이 깨지면 2 (이 경우 결과물을 내지 말 것)
"""
import json, math, sys, argparse, warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
from shapely.geometry import shape
from shapely.ops import transform

ap = argparse.ArgumentParser()
ap.add_argument("blocks"); ap.add_argument("--basemap"); ap.add_argument("--origin", required=True)
ap.add_argument("--expect-total", type=int); ap.add_argument("--expect-public", type=int)
ap.add_argument("--public-type", default="공공분양"); ap.add_argument("--extra-households", type=int, default=0,
    help="GeoJSON에 폴리곤이 없는 세대(예: 단독주택 R1~R10 380)")
ap.add_argument("--skip-kinds", default="track"); ap.add_argument("--min-depth", type=float, default=15,
    help="이 깊이(m) 넘게 블록 안쪽으로 들어온 선만 '관통'으로 보고")
ap.add_argument("--json")
a = ap.parse_args()
lat0, lon0 = (float(s) for s in a.origin.split(","))
KX = math.cos(math.radians(lat0)) * 111320; KY = 110574
P = lambda g: transform(lambda x, y, z=None: ((x - lon0) * KX, (y - lat0) * KY), g)

B = json.load(open(a.blocks, encoding="utf-8"))["features"]
fail = False
tot = sum(f["properties"]["households"] for f in B) + a.extra_households
pub = sum(f["properties"]["households"] for f in B if f["properties"].get("type") == a.public_type)
print(f"세대 합계 {tot:,} (기대 {a.expect_total})  {a.public_type} {pub:,} (기대 {a.expect_public})")
if a.expect_total is not None and tot != a.expect_total: print("  ✗ 합계 불일치"); fail = True
if a.expect_public is not None and pub != a.expect_public: print("  ✗ 공공분양 불일치"); fail = True

lines, lms = [], []
if a.basemap:
    for f in json.load(open(a.basemap, encoding="utf-8"))["features"]:
        g = P(shape(f["geometry"])); pr = f["properties"]
        if g.geom_type in ("LineString", "MultiLineString"):
            if pr.get("kind") not in a.skip_kinds.split(","): lines.append((pr, g))
        elif g.geom_type in ("Polygon", "MultiPolygon"): lms.append((pr, g))

out = []
print("\n블록   면적차   관통(종류 이름 길이m 깊이m)                     랜드마크 겹침")
for f in B:
    pr = f["properties"]; pg = P(shape(f["geometry"])); row = {"block": pr["block"], "area_m2": round(pg.area)}
    if pr.get("plan_area_m2"): row["area_diff_pct"] = round((pg.area / pr["plan_area_m2"] - 1) * 100, 1)
    hits = []
    for lp, ln in lines:
        i = pg.intersection(ln)
        if i.length < 5: continue
        d = 0
        for g in getattr(i, "geoms", [i]):
            L = g.length; k = max(2, int(L / 2))
            for j in range(k + 1): d = max(d, g.interpolate(L * j / k).distance(pg.exterior))
        if d >= a.min_depth: hits.append((lp.get("kind"), lp.get("name") or "-", round(i.length), round(d)))
    row["crossings"] = hits
    row["landmarks"] = [(lp.get("name"), round(pg.intersection(lg).area)) for lp, lg in lms if pg.intersection(lg).area > 1]
    out.append(row)
    ad = row.get("area_diff_pct"); flag = "!" if (ad is not None and abs(ad) > 5) or hits or row["landmarks"] else " "
    print(f"{flag}{pr['block']:<6}{'' if ad is None else f'{ad:+.1f}%':>7}   {str(hits)[:48]:<48} {row['landmarks']}")
print("\n'!' 블록은 보고서에 목록으로 남길 것. 임의로 옮기지 말고 원도면과 대조해 원인을 적을 것.")
if a.json: json.dump(out, open(a.json, "w"), ensure_ascii=False, indent=1)
sys.exit(2 if fail else 0)
