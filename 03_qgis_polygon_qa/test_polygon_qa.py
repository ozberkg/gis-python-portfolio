# -*- coding: utf-8 -*-
"""Headless test of polygon_qa.py with QGIS's own Python.
Run:  "D:\\QGIS 3.44\\bin\\python-qgis-ltr.bat" test_polygon_qa.py
Fixture (code test only, not analysis): in-memory layer with 1 valid square, 1 exact duplicate,
1 self-intersecting 'bow-tie', 1 thin sliver, 1 tiny polygon; EPSG:5254 (metres), plus a geographic copy."""
import os
import sys

from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsVectorLayer, QgsProcessingContext, \
    QgsProcessingFeedback

app = QgsApplication([], False)
app.initQgis()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polygon_qa import PolygonQA  # noqa: E402

WKT = {
    "square": "POLYGON((420000 4450000, 420100 4450000, 420100 4450100, 420000 4450100, 420000 4450000))",
    "dup": "POLYGON((420000 4450000, 420100 4450000, 420100 4450100, 420000 4450100, 420000 4450000))",
    "bowtie": "POLYGON((420200 4450000, 420300 4450100, 420300 4450000, 420200 4450100, 420200 4450000))",
    "sliver": "POLYGON((420400 4450000, 420600 4450000, 420600 4450001, 420400 4450001, 420400 4450000))",
    "tiny": "POLYGON((420700 4450000, 420700.5 4450000, 420700.5 4450000.5, 420700 4450000.5, 420700 4450000))",
}
EXPECT = {"square": "OK", "dup": "DUPLICATE", "bowtie": "INVALID", "sliver": "SLIVER", "tiny": "SMALL"}


def layer(crs):
    lyr = QgsVectorLayer("Polygon?crs=%s&field=name:string" % crs, "fixture", "memory")
    feats = []
    for n, w in WKT.items():
        f = QgsFeature(lyr.fields()); f.setGeometry(QgsGeometry.fromWkt(w)); f["name"] = n; feats.append(f)
    lyr.dataProvider().addFeatures(feats)
    return lyr


def run(lyr, extra=None):
    alg = PolygonQA(); alg.initAlgorithm()
    ctx, fb = QgsProcessingContext(), QgsProcessingFeedback()
    params = {"INPUT": lyr, "MIN_AREA": 1.0, "MIN_COMPACT": 0.05, "OUTPUT": "memory:"}
    params.update(extra or {})
    res, ok = alg.run(params, ctx, fb)
    assert ok, "algorithm failed"
    out = ctx.takeResultLayer(res["OUTPUT"])
    return {f["name"]: (f["qa_flag"], f["qa_area_m2"]) for f in out.getFeatures()}


got = run(layer("EPSG:5254"))
for n, exp in EXPECT.items():
    print("%-7s expected %-9s got %-9s area_m2=%s" % (n, exp, got[n][0], got[n][1]))
    assert got[n][0] == exp, n
assert abs(got["square"][1] - 10000) < 0.01

# geographic input: must refuse without a projected Area CRS, and work with one
geo = QgsVectorLayer("Polygon?crs=EPSG:4326&field=name:string", "geo", "memory")
f = QgsFeature(geo.fields())
f.setGeometry(QgsGeometry.fromWkt("POLYGON((29.06 40.18, 29.061 40.18, 29.061 40.181, 29.06 40.181, 29.06 40.18))"))
f["name"] = "square"; geo.dataProvider().addFeatures([f])
try:
    run(geo, {"AREA_CRS": "EPSG:4326"})
    raise SystemExit("FAIL: geographic Area CRS accepted")
except Exception as e:
    print("geographic Area CRS refused:", str(e)[:80])
g = run(geo, {"AREA_CRS": "EPSG:5254"})
print("geographic input, area in EPSG:5254: %.1f m2" % g["square"][1])
print("ALL TESTS PASSED")
app.exitQgis()
