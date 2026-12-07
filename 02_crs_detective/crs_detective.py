# -*- coding: utf-8 -*-
"""CRS detective: rank candidate coordinate reference systems for data that lost its .prj.

Given projected coordinates with no CRS (a CSV with x/y columns, or a vector file without CRS) and the
region where the data is known to be, it reprojects the data's centre with every candidate EPSG code and
ranks candidates by (1) whether the result falls inside the candidate's official area of use, and
(2) distance from the expected location. It never assigns a CRS for you: it shows evidence, you decide.

Usage:
    python crs_detective.py data.csv --x X --y Y --near 40.19,29.06
    python crs_detective.py parcels.shp --near 40.19,29.06 --top 8
    python crs_detective.py data.gpkg --near 40.19,29.06 --candidates 5253 5254 5255 2320 32635

Default candidates cover common Türkiye systems (TUREF TM27/30/33/36, ED50 3-degree TM and UTM,
WGS84 UTM 35-37N) plus Web Mercator. Add your own with --candidates.
"""
from __future__ import annotations

import argparse
import math
import pathlib

import pandas as pd
from pyproj import CRS, Transformer

DEFAULT = [5253, 5254, 5255, 5256,            # TUREF / TM27, TM30, TM33, TM36
           2319, 2320, 2321, 2322,            # ED50 / TM27, TM30, TM33, TM36
           23035, 23036, 23037,               # ED50 / UTM 35N-37N
           32635, 32636, 32637,               # WGS 84 / UTM 35N-37N
           3857]                              # Web Mercator


def load_xy(path, xcol, ycol):
    p = pathlib.Path(path)
    if p.suffix.lower() in (".csv", ".txt"):
        df = pd.read_csv(p)
        return df[xcol].astype(float).median(), df[ycol].astype(float).median(), len(df)
    import geopandas as gpd
    g = gpd.read_file(p)
    if g.crs is not None:
        print(f"[!] File already declares a CRS: {g.crs.to_string()} - checking anyway.")
    c = g.geometry.representative_point()
    return c.x.median(), c.y.median(), len(g)


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def rank(x, y, near, codes):
    rows = []
    for code in codes:
        try:
            crs = CRS.from_epsg(code)
        except Exception:
            continue
        t = Transformer.from_crs(crs, 4326, always_xy=True)
        lon, lat = t.transform(x, y)
        if not (math.isfinite(lon) and math.isfinite(lat)) or abs(lat) > 90:
            continue
        aou = crs.area_of_use
        inside = bool(aou and aou.west <= lon <= aou.east and aou.south <= lat <= aou.north)
        rows.append({"epsg": code, "name": crs.name, "lat": round(lat, 6), "lon": round(lon, 6),
                     "inside_area_of_use": inside,
                     "km_from_expected": round(haversine_km(lat, lon, *near), 2) if near else None})
    df = pd.DataFrame(rows)
    keys = ["inside_area_of_use"] + (["km_from_expected"] if near else [])
    return df.sort_values(keys, ascending=[False] + ([True] if near else [])).reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path")
    ap.add_argument("--x", default="x"); ap.add_argument("--y", default="y")
    ap.add_argument("--near", help="expected location as lat,lon (e.g. city centre)")
    ap.add_argument("--candidates", nargs="*", type=int)
    ap.add_argument("--top", type=int, default=6)
    ap.add_argument("--control", help="known point as X,Y,lat,lon (file coordinates + true WGS84 position); "
                                      "ranks candidates by error in metres at that point")
    a = ap.parse_args()
    if a.control:
        X, Y, la, lo = (float(v) for v in a.control.split(","))
        df = rank(X, Y, (la, lo), a.candidates or DEFAULT)
        df["control_error_m"] = (df.km_from_expected * 1000).round(1)
        df = df.sort_values("control_error_m").drop(columns="km_from_expected")
        print(f"Control point check: file ({X:.2f}, {Y:.2f}) should be at lat {la}, lon {lo}")
        print(df.head(a.top).to_string(index=False))
        print("\nCompare the best two errors, not absolute values: a large building's point and its centroid can "
              "differ by tens of metres. A gap of ~100 m or more between candidates usually means a datum mismatch.")
        return
    near = tuple(float(v) for v in a.near.split(",")) if a.near else None
    x, y, n = load_xy(a.path, a.x, a.y)
    print(f"{n} features, median coordinate x={x:.2f} y={y:.2f}")
    if abs(x) <= 180 and abs(y) <= 90:
        print("[!] Values look like longitude/latitude degrees (EPSG:4326?), not projected metres.")
    df = rank(x, y, near, a.candidates or DEFAULT)
    with pd.option_context("display.width", 160, "display.max_colwidth", 40):
        print(df.head(a.top).to_string(index=False))
    if near and len(df):
        best = df.iloc[0]
        close = df[(df.km_from_expected - best.km_from_expected).abs() < 0.5]
        if len(close) > 1:
            spread = max(haversine_km(r1.lat, r1.lon, r2.lat, r2.lon)
                         for r1 in close.itertuples() for r2 in close.itertuples()) * 1000
            print(f"\n[i] {len(close)} candidates land within 0.5 km of each other "
                  f"({', '.join(map(str, close.epsg))}; spread {spread:.0f} m). Usually the same projection on "
                  "different datums (e.g. ED50 vs TUREF): only a known control point can tell them apart.")
        print("\nEvidence only. Confirm with the data source before assigning a CRS.")


if __name__ == "__main__":
    main()
