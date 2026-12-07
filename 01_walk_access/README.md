# Walking access around a point

**Question it answers:** "What can I reach on foot from here in 5, 10 and 15 minutes?", the kind of evidence used in real-estate listings, site selection, and 15-minute-city studies.

**How:** downloads the OpenStreetMap pedestrian network around the point, computes shortest walking paths (4.8 km/h), builds catchments from the streets reachable within each time band (+50 m), and measures walking time to schools, pharmacies, health facilities, groceries, public transport stops and parks.

![Heykel, Bursa](example/heykel_map.png)

## Example: Heykel, Bursa (Türkiye)

```
python walk_access.py --lat 40.1829728 --lon 29.0660047 --name "Heykel, Bursa (Türkiye)" --out example/heykel
```

| Output | Content |
|---|---|
| `heykel_map.png` | map above |
| `heykel_catchments.geojson` | 5/10/15-minute polygons with area (ha) |
| `heykel_amenities.csv` | every amenity with category, name, walking minutes and network metres |
| `heykel_summary.json` | catchment areas, nearest amenity per category, counts within 10 minutes |

Result (OSM data of 7 Dec 2026): catchments of 20.8 / 108.8 / 261.7 ha. The 15-minute catchment is 58% of the 1.2 km straight-line circle (452 ha), a typical effect of street-network detours. Nearest grocery 1.2 min, pharmacy 1.8 min, transit stop at the point; 27 pharmacies and 30 transit stops within 10 minutes.

**Read the gaps, not only the numbers:** only 4 schools and no health facilities are mapped in OSM within the whole search area, in a dense city centre. That is a data gap, not a finding. In client work I flag such categories and fill them from official sources (municipal open data, ministry lists) before any conclusion.

## Method notes
- Distances are computed in a local UTM projection chosen from the data (here EPSG:32635), never in degrees.
- Catchment = street segments whose both ends are reachable within the band, buffered 50 m; enclosed blocks under 2 ha are filled.
- Amenities are snapped to the nearest network node; walking time is to that node.
- One Overpass request for all amenity types; downloads fall back through public Overpass mirrors when one fails.

Requirements: Python 3.10+, `osmnx` 2.x, `geopandas`, `networkx`, `matplotlib`.
Data: © OpenStreetMap contributors, ODbL.
