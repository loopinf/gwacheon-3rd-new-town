"""지오레퍼런싱 공용 함수와 CLI: GCP로 변환식 맞추기, 잔차·교차검증, 픽셀→위경도.

사용:
  python3 tools/georef.py fit data/geo/gcps.csv --origin 37.445,127.010 [--model affine|similarity] [--out transform.json]
  python3 tools/georef.py apply transform.json 470.1 490.1

gcps.csv 필수 열: id, name, lat, lon, plan_u_px, plan_v_px  (선택: used_for_fit=yes/no)
좌표계: 원점(lat0, lon0) 기준 지역 평면 m (x 동쪽, y 북쪽). 도면 픽셀 v는 아래로 증가.
"""
import csv, json, math, sys, argparse
import numpy as np

KY = 110574.0
def kx(lat0): return math.cos(math.radians(lat0)) * 111320.0

def ll_to_xy(lat, lon, lat0, lon0): return ((lon - lon0) * kx(lat0), (lat - lat0) * KY)
def xy_to_ll(x, y, lat0, lon0): return (lat0 + y / KY, lon0 + x / kx(lat0))

def fit(uv, xy, model="affine"):
    """uv, xy: (n,2). 반환 계수 [a0,a1,a2,b0,b1,b2]: x=a0+a1u+a2v, y=b0+b1u+b2v"""
    uv = np.asarray(uv, float); xy = np.asarray(xy, float); n = len(uv)
    if model == "affine":
        if n < 3: raise SystemExit("아핀은 기준점 3개 이상 필요(권장 6개 이상)")
        A = np.c_[np.ones(n), uv]
        a = np.linalg.lstsq(A, xy[:, 0], rcond=None)[0]; b = np.linalg.lstsq(A, xy[:, 1], rcond=None)[0]
        return [*a, *b]
    # 닮음(반사 포함, 도면 v가 아래로 증가): x = tx + p·u + q·v,  y = ty + q·u - p·v
    A = np.zeros((2 * n, 4)); r = np.zeros(2 * n)
    for i, (u, v) in enumerate(uv):
        A[2 * i] = [1, 0, u, v]; r[2 * i] = xy[i, 0]
        A[2 * i + 1] = [0, 1, -v, u]; r[2 * i + 1] = xy[i, 1]
    tx, ty, p, q = np.linalg.lstsq(A, r, rcond=None)[0]
    return [tx, p, q, ty, q, -p]

def apply(c, u, v): return (c[0] + c[1] * u + c[2] * v, c[3] + c[4] * u + c[5] * v)

def describe(c):
    sx = math.hypot(c[1], c[4]); sy = math.hypot(c[2], c[5])
    rot = math.degrees(math.atan2(-c[4], c[1]))
    return {"scale_m_per_px_u": round(sx, 4), "scale_m_per_px_v": round(sy, 4), "rotation_deg": round(rot, 3),
            "aspect": round(sx / sy, 4)}

def residuals(c, uv, xy):
    out = []
    for (u, v), (x, y) in zip(uv, xy):
        px, py = apply(c, u, v); out.append((px - x, py - y, math.hypot(px - x, py - y)))
    return out

def read_gcps(path, origin):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    use = [r for r in rows if r.get("used_for_fit", "yes").strip().lower() != "no"]
    uv = [(float(r["plan_u_px"]), float(r["plan_v_px"])) for r in use]
    xy = [ll_to_xy(float(r["lat"]), float(r["lon"]), *origin) for r in use]
    return use, uv, xy

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("fit"); f.add_argument("csv"); f.add_argument("--origin", required=True)
    f.add_argument("--model", default="affine", choices=["affine", "similarity"]); f.add_argument("--out")
    a = sp.add_parser("apply"); a.add_argument("transform"); a.add_argument("u", type=float); a.add_argument("v", type=float)
    ns = ap.parse_args()
    if ns.cmd == "apply":
        t = json.load(open(ns.transform)); x, y = apply(t["coef"], ns.u, ns.v)
        lat, lon = xy_to_ll(x, y, *t["origin"]); print(f"{lat:.6f},{lon:.6f}  (x={x:.1f} m, y={y:.1f} m)"); return
    origin = tuple(float(s) for s in ns.origin.split(","))
    rows, uv, xy = read_gcps(ns.csv, origin)
    c = fit(uv, xy, ns.model); res = residuals(c, uv, xy)
    rms = math.sqrt(sum(r[2] ** 2 for r in res) / len(res))
    print(f"모델 {ns.model}, 기준점 {len(rows)}개, RMS {rms:.1f} m"); print(json.dumps(describe(c), ensure_ascii=False))
    print("x = %.3f %+.6f·u %+.6f·v\ny = %.3f %+.6f·u %+.6f·v" % tuple(c))
    print("\nID  잔차dx  dy  |r|   빼고맞춘(LOO) 오차   지점")
    for i, (r, row) in enumerate(zip(res, rows)):
        loo = ""
        if len(rows) > (4 if ns.model == "affine" else 3):
            k = [j for j in range(len(rows)) if j != i]; ci = fit([uv[j] for j in k], [xy[j] for j in k], ns.model)
            px, py = apply(ci, *uv[i]); loo = f"{math.hypot(px - xy[i][0], py - xy[i][1]):6.1f}"
        print(f"{row['id']:<4}{r[0]:6.1f}{r[1]:6.1f}{r[2]:6.1f}   {loo:>8}   {row['name']}")
    if ns.out:
        json.dump({"model": ns.model, "origin": list(origin), "coef": [round(v, 6) for v in c], "rms_m": round(rms, 2),
                   "n_gcp": len(rows), **describe(c)}, open(ns.out, "w"), ensure_ascii=False, indent=1)
        print("저장:", ns.out)

if __name__ == "__main__": main()
