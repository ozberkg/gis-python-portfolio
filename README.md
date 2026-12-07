# GIS & Python portfolio: Özberk Güneri

Urban planner (B.Sc. City and Regional Planning) building Python and QGIS tools for spatial data work.
Each folder is a small, runnable project with its own README, built on open data.

| Project | What it shows | Stack |
|---|---|---|
| [01_walk_access](01_walk_access/) | 5/10/15-minute walking catchments on the real street network and walking times to everyday amenities, for any coordinate | Python, OSMnx, NetworkX, GeoPandas, Matplotlib |
| [02_crs_detective](02_crs_detective/) | Finding the right coordinate system for data that lost its `.prj`, with evidence; a real municipal dataset where two datums sit 189 m apart | Python, pyproj |
| [03_qgis_polygon_qa](03_qgis_polygon_qa/) | A QGIS Processing tool that flags invalid, duplicate, sliver and tiny polygons and computes areas only in projected CRSs; headless tests | PyQGIS, QGIS 3.44 |

Principles in every project: the coordinate system is explicit, distances and areas are never computed in degrees, data sources and licences are cited, and missing data is reported rather than filled in.

Data: © OpenStreetMap contributors (ODbL) unless stated otherwise.
