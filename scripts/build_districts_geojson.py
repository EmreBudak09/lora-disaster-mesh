"""
geoBoundaries TUR ADM2 (973 ilçe) GeoJSON verisini yerel 81 il GeoJSON'u ile
coğrafi olarak eşleştirip hafif, çevrimdışı `desktop_app/data/tr_districts.geojson` üretir.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import List, Tuple

from desktop_app.app.geo_data import load_turkey_geo_data, tr_title

SRC_PATH = Path(os.environ["TEMP"]) / "tur_adm2.geojson"
OUT_PATH = Path("desktop_app/data/tr_districts.geojson")


def point_in_ring(x: float, y: float, ring: List[Tuple[float, float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def ring_area_and_centroid(ring: List[Tuple[float, float]]) -> Tuple[float, float, float]:
    n = len(ring)
    if n < 3:
        return 0.0, 0.0, 0.0
    area2 = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(n - 1):
        x0, y0 = ring[i]
        x1, y1 = ring[i + 1]
        cross = x0 * y1 - x1 * y0
        area2 += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area2) < 1e-12:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        return 0.0, sum(xs) / len(xs), sum(ys) / len(ys)
    return abs(area2) * 0.5, cx / (3.0 * area2), cy / (3.0 * area2)


def _perp_dist(pt: Tuple[float, float], a: Tuple[float, float], b: Tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == 0.0 and dy == 0.0:
        return math.hypot(pt[0] - a[0], pt[1] - a[1])
    t = ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    proj_x, proj_y = a[0] + t * dx, a[1] + t * dy
    return math.hypot(pt[0] - proj_x, pt[1] - proj_y)


def simplify_ring(ring: List[Tuple[float, float]], eps: float = 0.0022) -> List[List[float]]:
    if len(ring) <= 5:
        return [[round(x, 4), round(y, 4)] for x, y in ring]

    # İteratif Douglas-Peucker (özyineleme derinliği olmadan)
    keep = [False] * len(ring)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        s, e = stack.pop()
        max_d = -1.0
        idx = -1
        for i in range(s + 1, e):
            d = _perp_dist(ring[i], ring[s], ring[e])
            if d > max_d:
                max_d = d
                idx = i
        if max_d > eps and idx != -1:
            keep[idx] = True
            stack.append((s, idx))
            stack.append((idx, e))

    out = [[round(ring[i][0], 4), round(ring[i][1], 4)] for i in range(len(ring)) if keep[i]]
    if len(out) < 4:
        out = [[round(x, 4), round(y, 4)] for x, y in ring[:4]]
    if out[0] != out[-1]:
        out.append(out[0])
    return out


def extract_outer_rings(geom: dict) -> List[List[Tuple[float, float]]]:
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    rings = []
    if gtype == "Polygon" and coords:
        rings.append([(float(p[0]), float(p[1])) for p in coords[0]])
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly and poly[0]:
                rings.append([(float(p[0]), float(p[1])) for p in poly[0]])
    return rings


def norm_tr(s: str) -> str:
    return (
        tr_title(s)
        .replace("İ", "I")
        .replace("ı", "i")
        .replace("Ş", "S")
        .replace("ş", "s")
        .replace("Ğ", "G")
        .replace("ğ", "g")
        .replace("Ü", "U")
        .replace("ü", "u")
        .replace("Ö", "O")
        .replace("ö", "o")
        .replace("Ç", "C")
        .replace("ç", "c")
        .lower()
    )


def main() -> None:
    provinces = load_turkey_geo_data()
    with open(SRC_PATH, encoding="utf-8") as f:
        adm2 = json.load(f)

    # Her ilin ilçe isim kümesini hızlı eşleştirme için hazırla
    prov_district_norms = {
        plate: {norm_tr(d) for d in p.districts} for plate, p in provinces.items()
    }

    out_features = []
    counts_by_plate: dict[int, int] = {}

    for feat in adm2["features"]:
        raw_name = str(feat["properties"]["shapeName"]).strip()
        disp_name = tr_title(raw_name)
        n_name = norm_tr(raw_name)

        rings = extract_outer_rings(feat["geometry"])
        if not rings:
            continue

        # En büyük halkanın ağırlık merkezini bul
        largest_ring = max(rings, key=lambda r: ring_area_and_centroid(r)[0])
        _, cx, cy = ring_area_and_centroid(largest_ring)
        # Merkez poligon dışındaysa (hilal şekli), ilk nokta ile merkez ortası veya poligon içi aday kullan
        sample_pts = [(cx, cy)] + largest_ring[:: max(1, len(largest_ring) // 8)]

        matched_plate = None

        # 1) Bbox + Poligon içi + ilçe adı uyumu
        candidates = []
        for plate, prov in provinces.items():
            min_lon, min_lat, max_lon, max_lat = prov.bbox
            if not (min_lon - 0.15 <= cx <= max_lon + 0.15 and min_lat - 0.15 <= cy <= max_lat + 0.15):
                continue
            hits = 0
            for sx, sy in sample_pts:
                if any(point_in_ring(sx, sy, pr) for pr in prov.rings):
                    hits += 1
            name_match = 1 if n_name in prov_district_norms[plate] else 0
            if hits > 0 or name_match:
                dist = math.hypot(cx - prov.lon, cy - prov.lat)
                candidates.append((name_match, hits, -dist, plate))

        if candidates:
            candidates.sort(reverse=True)
            matched_plate = candidates[0][3]
        else:
            # En yakın il merkezine düş (yedek)
            matched_plate = min(
                provinces.keys(),
                key=lambda pl: math.hypot(cx - provinces[pl].lon, cy - provinces[pl].lat),
            )

        # Küçük adacıkları koruyarak basitleştir
        simp_rings = [simplify_ring(r, eps=0.0020) for r in rings]
        geom = (
            {"type": "Polygon", "coordinates": [simp_rings[0]]}
            if len(simp_rings) == 1
            else {"type": "MultiPolygon", "coordinates": [[r] for r in simp_rings]}
        )

        out_features.append(
            {
                "type": "Feature",
                "properties": {
                    "plate": matched_plate,
                    "name": disp_name,
                    "lon": round(cx, 4),
                    "lat": round(cy, 4),
                },
                "geometry": geom,
            }
        )
        counts_by_plate[matched_plate] = counts_by_plate.get(matched_plate, 0) + 1

    out_doc = {"type": "FeatureCollection", "features": out_features}
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out_doc, f, ensure_ascii=False, separators=(",", ":"))

    print(f"SAVED {len(out_features)} districts across {len(counts_by_plate)} provinces -> {OUT_PATH} ({OUT_PATH.stat().st_size:,} bytes)")
    print("IZMIR (35) districts:", counts_by_plate.get(35), "HATAY (31) districts:", counts_by_plate.get(31), "ANKARA (6):", counts_by_plate.get(6))


if __name__ == "__main__":
    main()
