# -*- coding: utf-8 -*-
"""Walking accessibility around a point, from OpenStreetMap.

For a coordinate, builds the OSM pedestrian network, computes 5/10/15-minute walking catchments
(network distance, 80 m/min = 4.8 km/h), finds everyday amenities and their network walking time,
and writes a map (PNG), catchments (GeoJSON) and an amenity table (CSV).

Usage:
    python walk_access.py --lat 40.1834 --lon 29.0610 --name "Heykel, Bursa" --out out/heykel

Data: (c) OpenStreetMap contributors, ODbL. OSM completeness varies by city; check results on the ground.
"""
from __future__ import annotations

import argparse
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import geopandas as gpd  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import osmnx as ox  # noqa: E402
import pandas as pd  # noqa: E402
from shapely.geometry import Point  # noqa: E402

SPEED = 80.0              # metres per minute
BANDS = (5, 10, 15)       # minutes
COLORS = {5: "#1b9e77", 10: "#7fc97f", 15: "#d9f0d3"}
CATEGORIES = {            # label: OSM tags
    "School": {"amenity": ["school", "kindergarten"]},
    "Pharmacy": {"amenity": "pharmacy"},
    "Health": {"amenity": ["hospital", "clinic", "doctors"]},
    "Grocery": {"shop": ["supermarket", "convenience", "greengrocer"]},
    "Public transport": {"highway": "bus_stop", "railway": ["station", "tram_stop", "subway_entrance"]},
    "Park": {"leisure": ["park", "playground"]},
}
MARKERS = {"School": "#e07a1f", "Pharmacy": "#8e44ad", "Health": "#c0392b", "Grocery": "#c99a06",
           "Public transport": "#2471a3", "Park": "#239b56"}

ox.settings.use_cache = True
ox.settings.log_console = False
ox.settings.http_user_agent = "walk-access-demo/1.0 (osmnx)"
ox.settings.requests_timeout = 90
ox.settings.overpass_rate_limit = False   # mirrors may not expose /status

MIRRORS = ["https://maps.mail.ru/osm/tools/overpass/api", "https://overpass-api.de/api",
           "https://overpass.kumi.systems/api", "https://overpass.private.coffee/api"]


def with_mirrors(fn, *args, **kw):
    """Run an osmnx download, falling back through Overpass mirrors (the main server is often overloaded,
    and a mirror can answer a ping yet fail real queries)."""
    last = None
    for url in MIRRORS:
        ox.settings.overpass_url = url
        try:
            return fn(*args, **kw)
        except Exception as e:  # osmnx raises InsufficientResponseError / HTTP errors
            if "No matching features" in str(e) or "EmptyOverpassResponse" in type(e).__name__:
                raise
            print(f"[i] {url} failed ({type(e).__name__}); trying next mirror")
            last = e
    raise SystemExit(f"No Overpass mirror could serve the request: {last}")


def _fill_holes(geom, max_hole_m2=20000):
    """Fill interior gaps smaller than max_hole_m2 (street blocks enclosed by reachable streets)."""
    from shapely.geometry import MultiPolygon, Polygon
    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    out = []
    for p in polys:
        keep = [r for r in p.interiors if Polygon(r).area > max_hole_m2]
        out.append(Polygon(p.exterior, keep))
    return MultiPolygon(out) if len(out) > 1 else out[0]


def catchments(G, origin, crs):
    """Walking catchments: street segments reachable within each band, buffered 50 m and dissolved.
    Blocks fully enclosed by reachable streets (< 2 ha) are filled. Projected CRS, metres."""
    dist = nx.single_source_dijkstra_path_length(G, origin, cutoff=max(BANDS) * SPEED, weight="length")
    edges = ox.graph_to_gdfs(G, nodes=False).reset_index()
    du = edges["u"].map(dist); dv = edges["v"].map(dist)
    rows = []
    for b in BANDS:
        lim = b * SPEED
        reach = edges[(du <= lim) & (dv <= lim)]
        poly = _fill_holes(reach.buffer(50).union_all())
        rows.append({"minutes": b, "geometry": poly})
    return gpd.GeoDataFrame(rows, crs=crs), dist


def _match(row, tags):
    for k, v in tags.items():
        val = row.get(k)
        if isinstance(val, str) and (val == v if isinstance(v, str) else val in v):
            return True
    return False


def amenities(lat, lon, radius, G, dist, crs):
    """One Overpass request for all categories, then classify locally."""
    merged = {}
    for tags in CATEGORIES.values():
        for k, v in tags.items():
            merged.setdefault(k, set()).update([v] if isinstance(v, str) else v)
    f = with_mirrors(ox.features_from_point, (lat, lon), tags={k: sorted(v) for k, v in merged.items()},
                     dist=radius)
    out = []
    if f.empty:
        return gpd.GeoDataFrame(out, geometry=[], crs=crs)
    f = f.to_crs(crs)
    f["geometry"] = f.geometry.representative_point()
    for _, r in f.iterrows():
        label = next((lab for lab, tags in CATEGORIES.items() if _match(r, tags)), None)
        if label is None:
            continue
        node = ox.distance.nearest_nodes(G, r.geometry.x, r.geometry.y)
        m = dist.get(node)
        if m is None:
            continue
        name = r.get("name", "")
        out.append({"category": label, "name": name if isinstance(name, str) else "",
                    "walk_min": round(m / SPEED, 1), "network_m": round(m), "geometry": r.geometry})
    g = gpd.GeoDataFrame(out, geometry="geometry", crs=crs)
    return g.sort_values(["category", "walk_min"]) if not g.empty else g


def draw(G, cat, am, origin_pt, name, png):
    edges = ox.graph_to_gdfs(G, nodes=False)
    fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
    for b in reversed(BANDS):
        cat[cat.minutes == b].plot(ax=ax, color=COLORS[b], alpha=0.85, zorder=1)
    edges.plot(ax=ax, color="#6b6b6b", linewidth=0.4, zorder=2)
    for label, color in MARKERS.items():
        sub = am[am.category == label] if not am.empty else am
        if len(sub):
            sub.plot(ax=ax, color=color, markersize=18, zorder=4, label=f"{label} ({len(sub)})")
    gpd.GeoSeries([origin_pt], crs=cat.crs).plot(ax=ax, color="black", marker="*", markersize=220, zorder=5)
    xmin, ymin, xmax, ymax = cat.total_bounds
    pad = 150
    ax.set_xlim(xmin - pad, xmax + pad); ax.set_ylim(ymin - pad, ymax + pad)
    ax.set_axis_off()
    handles, labels = ax.get_legend_handles_labels()
    for b in BANDS:
        handles.append(plt.Rectangle((0, 0), 1, 1, color=COLORS[b])); labels.append(f"{b}-min walk")
    ax.legend(handles, labels, loc="lower left", fontsize=8, frameon=True)
    ax.set_title(f"Walking access: {name}", fontsize=13, loc="left")
    ax.annotate("Network distance on OSM footpaths, 4.8 km/h; catchment = reachable streets + 50 m.  "
                "Data (c) OpenStreetMap contributors, ODbL", xy=(0, -0.02), xycoords="axes fraction",
                fontsize=7, color="#555", va="top")
    fig.savefig(png, bbox_inches="tight"); plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--name", default="Selected point")
    ap.add_argument("--out", default="out/result")
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)

    radius = int(max(BANDS) * SPEED * 1.15)
    G = with_mirrors(ox.graph_from_point, (a.lat, a.lon), dist=radius, network_type="walk", simplify=True)
    G = ox.project_graph(G)                       # local UTM: metres, never degrees
    crs = G.graph["crs"]
    origin_pt = gpd.GeoSeries([Point(a.lon, a.lat)], crs=4326).to_crs(crs).iloc[0]
    origin = ox.distance.nearest_nodes(G, origin_pt.x, origin_pt.y)

    cat, dist = catchments(G, origin, crs)
    am = amenities(a.lat, a.lon, radius, G, dist, crs)
    draw(G, cat, am, origin_pt, a.name, f"{out}_map.png")

    cat.assign(area_ha=(cat.area / 1e4).round(1)).to_crs(4326).to_file(f"{out}_catchments.geojson", driver="GeoJSON")
    if not am.empty:
        am.drop(columns="geometry").to_csv(f"{out}_amenities.csv", index=False, encoding="utf-8")
    summary = {
        "name": a.name, "lat": a.lat, "lon": a.lon, "crs_used": str(crs),
        "catchment_ha": {int(r.minutes): round(r.geometry.area / 1e4, 1) for r in cat.itertuples()},
        "nearest_min": (am.groupby("category")["walk_min"].min().to_dict() if not am.empty else {}),
        "within_10_min": (am[am.walk_min <= 10].groupby("category").size().to_dict() if not am.empty else {}),
    }
    pathlib.Path(f"{out}_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
