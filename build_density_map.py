#!/usr/bin/env python3
"""人口密度 × 19 家職業傷病診治專責醫院 疊圖（全人口／勞動年齡人口 15–64 歲）。

資料：
  - 人口：內政部戶政司 開放資料 ODRP014「村里戶數、單一年齡人口數」，115 年 11 月（data/ris_ODRP014_11511_p*.json）
  - 界線：taiwan-atlas towns-10t.json（內政部國土測繪中心 鄉鎮市區界線，2021 版）
  - 醫院：build_map.py 的 H（勞動部 2026-11-06 名單、行政院公報地址、OSM 座標）
面積以 TWD97/TM2 (EPSG:3826) 投影後計算；距離為鄉鎮市區幾何中心到最近專責醫院的直線距離（非車程）。

執行：bash fetch_data.sh && python build_density_map.py   （需 requirements.txt 的套件）
"""
import csv, glob, json, math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch, Polygon as MPoly
from matplotlib.lines import Line2D
from pyproj import Transformer
from shapely.geometry import Polygon, MultiPolygon, Point, mapping
from shapely.ops import transform, unary_union  # noqa
import warnings; warnings.filterwarnings("ignore", category=DeprecationWarning)

from build_map import H

HERE = Path(__file__).parent
DATA = HERE / "data"
OUT = HERE / "output"
OUT.mkdir(exist_ok=True)
YM = "11511"  # 民國 115 年 11 月

font_manager.fontManager.addfont("/System/Library/Fonts/STHeiti Medium.ttc")
plt.rcParams["font.family"] = "Heiti TC"
plt.rcParams["axes.unicode_minus"] = False

norm_name = lambda s: s.replace("台", "臺")

# ---------- 人口 ----------
pop = {}
for f in sorted(glob.glob(str(DATA / f"ris_ODRP014_{YM}_p*.json"))):
    for r in json.load(open(f, encoding="utf-8"))["responseData"]:
        key = norm_name(r["site_id"])
        d = pop.setdefault(key, {"total": 0, "work": 0})
        d["total"] += int(r["people_total"])
        for a in range(15, 65):
            d["work"] += int(r[f"people_age_{a:03d}_m"]) + int(r[f"people_age_{a:03d}_f"])

# ---------- TopoJSON 解碼 ----------
topo = json.load(open(DATA / "towns-10t.json", encoding="utf-8"))
sc, tr = topo["transform"]["scale"], topo["transform"]["translate"]
arcs = []
for arc in topo["arcs"]:
    x = y = 0; pts = []
    for dx, dy in arc:
        x += dx; y += dy
        pts.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
    arcs.append(pts)

def ring(idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts

def geom(g):
    if g["type"] == "Polygon":
        return Polygon(ring(g["arcs"][0]), [ring(h) for h in g["arcs"][1:]])
    if g["type"] == "MultiPolygon":
        return MultiPolygon([Polygon(ring(p[0]), [ring(h) for h in p[1:]]) for p in g["arcs"]])
    return None

to_tm = Transformer.from_crs(4326, 3826, always_xy=True).transform
to_ll = Transformer.from_crs(3826, 4326, always_xy=True).transform

hosp_tm = [Point(to_tm(lo, la)) for (_, _, _, _, la, lo, _) in H]

# 縣市界：只取兩個不同縣市共用的 arc（內陸界線），海岸線不重複加粗
arc_owner = {}
def _walk(x, cid):
    if isinstance(x, int):
        arc_owner.setdefault(x if x >= 0 else ~x, set()).add(cid)
    else:
        for y in x: _walk(y, cid)
for g in topo["objects"]["counties"]["geometries"]:
    _walk(g["arcs"], g["properties"]["COUNTYCODE"])
county_lines = [arcs[i] for i, o in sorted(arc_owner.items()) if len(o) >= 2]
# 臺灣（含離島）外圍邊界：只屬於一個縣市的 arc 就是海岸線
coast_lines = [arcs[i] for i, o in sorted(arc_owner.items()) if len(o) == 1]
COAST_C, COAST_W = "#14181c", 1.5

towns = []
for g in topo["objects"]["towns"]["geometries"]:
    p = g["properties"]
    shp = geom(g).buffer(0)
    tm = transform(to_tm, shp)
    key = norm_name(p["COUNTYNAME"] + p["TOWNNAME"])
    ppl = pop.get(key)
    if ppl is None:
        raise SystemExit(f"找不到人口資料：{key}")
    area = tm.area / 1e6
    c = tm.representative_point() if not tm.centroid.within(tm) else tm.centroid
    dists = [c.distance(h) / 1000 for h in hosp_tm]
    j = int(np.argmin(dists))
    towns.append(dict(code=p["TOWNCODE"], county=norm_name(p["COUNTYNAME"]), town=p["TOWNNAME"],
                      geom=shp, area=area, total=ppl["total"], work=ppl["work"],
                      d_total=ppl["total"] / area, d_work=ppl["work"] / area,
                      dist=dists[j], nearest=H[j][1]))
assert len(towns) == len(pop) == 368, (len(towns), len(pop))

T = sum(t["total"] for t in towns); W = sum(t["work"] for t in towns)
def share(key, km): return sum(t[key] for t in towns if t["dist"] <= km) / (T if key == "total" else W)
BANDS = [10, 20, 30, 40, 50, 60, 70, 80]
summary = {km: (share("total", km), share("work", km)) for km in BANDS}

# ---------- 輸出鄉鎮表 ----------
with open(OUT / "鄉鎮市區_人口密度與最近專責醫院距離.csv", "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["鄉鎮市區代碼", "縣市", "鄉鎮市區", "面積km2", "總人口", "15-64歲人口", "15-64歲比例",
                "人口密度(人/km2)", "勞動年齡人口密度(人/km2)", "最近專責醫院", "直線距離km"])
    for t in sorted(towns, key=lambda t: -t["dist"]):
        w.writerow([t["code"], t["county"], t["town"], round(t["area"], 2), t["total"], t["work"],
                    round(t["work"] / t["total"], 3), round(t["d_total"], 1), round(t["d_work"], 1),
                    t["nearest"], round(t["dist"], 1)])

# ---------- 互動版用 GeoJSON ----------
feats = []
for t in towns:
    feats.append({"type": "Feature", "geometry": mapping(t["geom"].simplify(0.0008, preserve_topology=True)),
                  "properties": {k: (round(t[k], 3 if k == "dist" else 1) if isinstance(t[k], float) else t[k])
                                 for k in ("code", "county", "town", "area", "total", "work", "d_total", "d_work", "dist", "nearest")}})
gj = json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, separators=(",", ":"))
gj = gj.replace(".0000000", "")
(OUT / "towns_density.geojson").write_text(gj, encoding="utf-8")
# 互動版：各距離圈的聯集外框（避免 19 個圓重疊）
ring_out = {}
for km in (10, 20, 30, 40, 50):
    u = unary_union([transform(to_ll, h.buffer(km * 1000, 64)) for h in hosp_tm]).simplify(0.001)
    ring_out[str(km)] = mapping(u)
mls = lambda lines: {"type": "MultiLineString", "coordinates": [[[round(x, 5), round(y, 5)] for x, y in ln] for ln in lines]}
(OUT / "counties.json").write_text(json.dumps({"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"kind": "county"}, "geometry": mls(county_lines)},
    {"type": "Feature", "properties": {"kind": "coast"}, "geometry": mls(coast_lines)}]},
    separators=(",", ":")), encoding="utf-8")
(OUT / "rings.json").write_text(json.dumps(ring_out, separators=(",", ":")), encoding="utf-8")
(OUT / "summary.json").write_text(json.dumps({
    "ym": YM, "total": T, "work": W,
    "within": {str(k): {"total": round(v[0], 4), "work": round(v[1], 4)} for k, v in summary.items()},
    "hospitals": [dict(region=r, short=s, name=n, addr=a, lat=la, lng=lo) for (r, s, n, a, la, lo, _) in H],
}, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------- 靜態圖 ----------
BREAKS = [0, 100, 300, 1000, 3000, 10000, 20000, 1e9]
LABELS = ["< 100", "100–300", "300–1,000", "1,000–3,000", "3,000–10,000", "10,000–20,000", "≥ 20,000"]
RAMP = ["#f0f6fc", "#9ec6ee", "#4f90dc", "#d0451f", "#a8196a", "#552a9e", "#1f0f45"]  # 多色相 sequential：淺藍→藍→橘紅→洋紅→紫→深靛，亮度單調遞減（已用 dataviz validator 檢查 CVD）
cmap, bnorm = ListedColormap(RAMP), BoundaryNorm(BREAKS, len(RAMP))
HOSP_C, RING_C, INK, MUTED, SEA = "#111418", "#111418", "#1f2328", "#59636e", "#ffffff"
RING_KM = 30

rings_ll = [transform(to_ll, h.buffer(RING_KM * 1000, 64)) for h in hosp_tm]
rings_union = unary_union(rings_ll)

def draw_polys(ax, shp, **kw):
    for p in (shp.geoms if hasattr(shp, "geoms") else [shp]):
        ax.add_patch(MPoly(np.asarray(p.exterior.coords), closed=True, **kw))

def place_labels(items, gap):
    """items: list of [y_target]; 回傳不重疊的 y（由上而下）"""
    ys = [y for y in items]
    order = sorted(range(len(ys)), key=lambda i: -ys[i])
    pos = [ys[i] for i in order]
    for _ in range(200):
        moved = False
        for k in range(1, len(pos)):
            if pos[k - 1] - pos[k] < gap:
                m = (pos[k - 1] - pos[k] - gap) / 2
                pos[k - 1] -= m; pos[k] += m; moved = True
        if not moved: break
    out = [0] * len(ys)
    for k, i in enumerate(order): out[i] = pos[k]
    return out

def render(key, title, subtitle, fname):
    fig = plt.figure(figsize=(10, 12.6), dpi=200)
    fig.patch.set_facecolor("white")
    ax = fig.add_axes([0.02, 0.10, 0.96, 0.80])
    ax.set_xlim(118.75, 122.55); ax.set_ylim(21.85, 25.4)
    ax.set_aspect(1 / math.cos(math.radians(23.7)))
    ax.axis("off")

    def draw_map(a):
        for t in towns:
            col = RAMP[int(np.searchsorted(BREAKS, t[key], side="right") - 1)]
            draw_polys(a, t["geom"], facecolor=col, edgecolor="white", linewidth=0.25, zorder=2)
        for ln in coast_lines:  # 粗體臺灣外圍邊界
            xs, ys = zip(*ln)
            a.plot(xs, ys, color=COAST_C, lw=COAST_W, solid_joinstyle="round", zorder=3.3)
        for ln in county_lines:  # 粗體縣市界：白邊襯底 + 深色線
            xs, ys = zip(*ln)
            a.plot(xs, ys, color="white", lw=2.6, solid_capstyle="round", zorder=3.1)
            a.plot(xs, ys, color="#22272e", lw=1.25, solid_capstyle="round", zorder=3.2)
        draw_polys(a, rings_union, facecolor="none", edgecolor=RING_C, linewidth=1.1, linestyle=(0, (4, 2.5)), zorder=4, alpha=0.85)
        for (_, _, _, _, la, lo, _) in H:
            a.plot(lo, la, marker="o", markersize=7.5, color=HOSP_C, markeredgecolor="white", markeredgewidth=1.6, zorder=6)
    draw_map(ax)

    # 醫院標籤：西側欄 / 東側欄
    east = {"臺北榮總", "臺大醫院", "花蓮慈濟"}
    for side, xcol, ha in (("w", 119.35, "right"), ("e", 122.05, "left")):
        idx = [i for i, h in enumerate(H) if (h[1] in east) == (side == "e")]
        ys = place_labels([H[i][4] for i in idx], 0.085)
        for i, y in zip(idx, ys):
            la, lo = H[i][4], H[i][5]
            ax.plot([lo, xcol + (0.04 if ha == "right" else -0.04), xcol], [la, y, y], color=MUTED, lw=0.45, zorder=1)
            ax.text(xcol + (-0.02 if ha == "right" else 0.02), y, H[i][1], ha=ha, va="center", fontsize=9, color=INK, zorder=7)

    # 外島 inset：金門、連江
    for rect, xl, yl, name in (([0.04, 0.105, 0.17, 0.085], (118.18, 118.50), (24.37, 24.55), "金門縣"),
                               ([0.235, 0.105, 0.17, 0.085], (119.87, 120.12), (25.94, 26.30), "連江縣")):
        ia = fig.add_axes(rect)
        ia.set_xlim(*xl); ia.set_ylim(*yl); ia.set_aspect(1 / math.cos(math.radians(25)))
        ia.set_xticks([]); ia.set_yticks([])
        for s in ia.spines.values(): s.set_edgecolor("#c9d1d9"); s.set_linewidth(0.6)
        for t in towns:
            if t["county"] == name:
                col = RAMP[int(np.searchsorted(BREAKS, t[key], side="right") - 1)]
                draw_polys(ia, t["geom"], facecolor=col, edgecolor="white", linewidth=0.3)
        for ln in coast_lines:
            xs, ys = zip(*ln)
            if xl[0] - 0.1 < min(xs) < xl[1] + 0.1 and yl[0] - 0.1 < min(ys) < yl[1] + 0.1:
                ia.plot(xs, ys, color=COAST_C, lw=1.2, solid_joinstyle="round", zorder=3)
        ct = [t for t in towns if t["county"] == name]
        wd = sum(t["dist"] * t["total"] for t in ct) / sum(t["total"] for t in ct)
        ia.set_title(f"{name}：距最近專責醫院約 {wd:.0f} km", fontsize=8, color=MUTED, pad=3)

    # 標題
    fig.text(0.04, 0.965, title, fontsize=19, color=INK, weight="bold", va="top")
    fig.text(0.04, 0.932, subtitle, fontsize=10.5, color=MUTED, va="top")

    # 圖例
    handles = [Patch(facecolor=c, edgecolor="#8a96a3", linewidth=0.4, label=l) for c, l in zip(RAMP, LABELS)]
    leg = fig.legend(handles=handles, title="人／平方公里", loc="lower left", bbox_to_anchor=(0.745, 0.375),
                     frameon=False, fontsize=9, title_fontsize=9.5, alignment="left", handlelength=1.6, handleheight=1.1)
    leg.get_title().set_color(INK)
    leg2 = fig.legend(handles=[Line2D([], [], marker="o", lw=0, color=HOSP_C, markeredgecolor="white", markersize=8, label="職業傷病診治專責醫院（19 家）"),
                               Line2D([], [], color=COAST_C, lw=COAST_W, label="臺灣邊界（含離島）"),
                               Line2D([], [], color="#22272e", lw=1.25, label="縣市界"),
                               Line2D([], [], color=RING_C, lw=1.1, linestyle=(0, (4, 2.5)), label=f"距專責醫院 {RING_KM} 公里範圍（直線）")],
                      loc="lower left", bbox_to_anchor=(0.735, 0.285), frameon=False, fontsize=9)

    # 可近性摘要
    which = 0 if key == "d_total" else 1
    lines = [f"{'人口' if which == 0 else '15–64 歲人口'}距最近專責醫院（直線）"]
    for km in BANDS:
        lines.append(f"  ≤ {km:>2} km：{summary[km][which] * 100:5.1f}%")
    fig.text(0.75, 0.27, "\n".join(lines), fontsize=9.5, color=INK, va="top", linespacing=1.55, family="Heiti TC")

    fig.text(0.04, 0.035,
             f"資料：內政部戶政司 村里單一年齡人口（民國 115 年 11 月，戶籍人口）；鄉鎮市區界線：內政部國土測繪中心；"
             f"醫院名單：勞動部 2026-11-06。\n面積以 TWD97 投影計算；距離為鄉鎮市區中心點到最近專責醫院的直線距離，非車程。"
             f"{'勞動年齡人口以 15–64 歲戶籍人口代表，非實際就業人口或工作地。' if which else ''}",
             fontsize=7.5, color=MUTED, va="bottom", linespacing=1.5)
    fig.savefig(OUT / fname, dpi=200, facecolor="white")
    plt.close(fig)

render("d_total", "人口密度與職業傷病診治專責醫院分布",
       f"全人口，依鄉鎮市區；總人口 {T:,} 人", "人口密度_專責醫院.png")
render("d_work", "勞動年齡人口密度與職業傷病診治專責醫院分布",
       f"15–64 歲戶籍人口，依鄉鎮市區；共 {W:,} 人（占 {W / T * 100:.1f}%）", "勞動年齡人口密度_專責醫院.png")

# 互動版資料
import shutil
shutil.copy(OUT / "towns_density.geojson", HERE / "interactive" / "towns.json")
shutil.copy(OUT / "rings.json", HERE / "interactive" / "rings.json")
shutil.copy(OUT / "counties.json", HERE / "interactive" / "counties.json")

print("總人口", T, "15-64", W)
for km in BANDS: print(f"≤{km}km  total {summary[km][0]*100:.1f}%  work {summary[km][1]*100:.1f}%")
print("最遠前 12（依 15–64 人口 ≥ 2 萬）:")
for t in sorted([t for t in towns if t["work"] >= 20000], key=lambda t: -t["dist"])[:12]:
    print(f"  {t['county']}{t['town']}  15-64={t['work']:,}  {t['dist']:.0f}km → {t['nearest']}")
