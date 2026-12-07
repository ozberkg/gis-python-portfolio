# CRS detective

**Problem:** a client sends a Shapefile without its `.prj`, or a CSV of projected X/Y values. GIS software either refuses it or silently puts it in the wrong place. Guessing the CRS by trial and error wastes hours, and a wrong datum shifts everything by hundreds of metres.

**What this does:** reprojects the data with every candidate EPSG code, checks each result against the CRS's official area of use and the region where the data is known to be, and ranks the candidates. With a single known control point it measures the error in metres for each candidate. It never assigns a CRS: it shows evidence.

## Example: municipal open data with bare coordinates (Bursa, Türkiye)

A municipal open-data layer of 1,801 places of worship came as WKT points with no CRS. Step 1, rank by region:

```
python crs_detective.py points.csv --near 40.1885,29.0610
 epsg          name       lat       lon  inside_area_of_use  km_from_expected
 2320   ED50 / TM30 40.188878 29.070710                True              0.83
 5254  TUREF / TM30 40.190555 29.071094                True              0.89
 5253  TUREF / TM27 40.190555 26.071094                True            253.96
 ...
[i] 2 candidates land within 0.5 km of each other (2320, 5254; spread 189 m).
```

The zone is clear (TM30), but the datum is not: ED50 and TUREF are 189 m apart here. Step 2, one control point (a landmark whose true position is known):

```
python crs_detective.py points.csv --control 420132.84,4450588.30,40.1838059,29.0618995
 epsg          name  control_error_m
 2320   ED50 / TM30             40.0
 5254  TUREF / TM30            230.0
```

ED50 / TM30 (EPSG:2320) wins by a wide margin. The remaining 40 m is the difference between the dataset's point and the centroid of a large building, not a CRS error.

## Usage

```
python crs_detective.py data.csv --x X --y Y --near LAT,LON
python crs_detective.py parcels.shp --near LAT,LON --top 8
python crs_detective.py data.gpkg --control X,Y,LAT,LON
python crs_detective.py data.csv --near LAT,LON --candidates 5253 5254 2320 32635
```

Default candidates: Türkiye TUREF TM27–TM36, ED50 TM27–TM36, ED50 and WGS 84 UTM 35N–37N, Web Mercator. Any EPSG code can be added.

Requirements: Python 3.10+, `pandas`, `pyproj` (and `geopandas` for vector files).
The example data is not included in this repository (municipal open-data terms apply).
