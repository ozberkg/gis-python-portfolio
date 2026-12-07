# Polygon QA report (QGIS Processing script)

**Problem:** parcel, zoning or land-use layers arrive with invalid geometries, exact duplicates, thin slivers left over from digitising, and areas computed in degrees. These break overlays and give wrong area tables.

**What it does:** one Processing tool that copies the layer and adds QA fields:

| Field | Meaning |
|---|---|
| `qa_area_m2` | Area in m², always in a projected CRS. A geographic layer is reprojected to the "Area CRS" you choose; a geographic Area CRS is refused. |
| `qa_valid`, `qa_reason` | GEOS validity and the error text (e.g. self-intersection) |
| `qa_dup` | Feature id of an earlier, identical geometry |
| `qa_sliver` | Compactness (4πA/P²) below threshold: thin strips |
| `qa_flag` | OK / INVALID / DUPLICATE / SLIVER / SMALL / EMPTY |

Style the output by `qa_flag` and the problems are visible at a glance; the log prints a summary count.

## Install
Processing Toolbox → Scripts → *Add Script to Toolbox…* → `polygon_qa.py`. The tool appears under **Scripts → Data quality → Polygon QA report**. Works in batch mode and in the Graphical Modeler.

## Tested
`test_polygon_qa.py` runs headless with QGIS's Python (QGIS 3.44):

```
square  expected OK        got OK        area_m2=10000.0
dup     expected DUPLICATE got DUPLICATE area_m2=10000.0
bowtie  expected INVALID   got INVALID   area_m2=0.0
sliver  expected SLIVER    got SLIVER    area_m2=200.0
tiny    expected SMALL     got SMALL     area_m2=0.25
geographic Area CRS refused
geographic input, area in EPSG:5254: 9458.5 m2
ALL TESTS PASSED
```

The test fixture is a small in-memory layer built for code testing only.
