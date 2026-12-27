"""Çevrimdışı Türkiye 81 il GeoJSON ve ilçe veri yükleyicisi."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

from desktop_app.app.config import DATA_DIR

PROVINCES_GEOJSON_PATH = DATA_DIR / "tr_provinces.geojson"
DISTRICTS_JSON_PATH = DATA_DIR / "tr_provinces_districts.json"
DISTRICTS_GEOJSON_PATH = DATA_DIR / "tr_districts.geojson"

# Varsayılan fiziksel prototip pilot bölgesi (isteğe göre arayüzden değiştirilebilir)
DEFAULT_PILOT_PLATE = 31  # Hatay
DEFAULT_PILOT_DISTRICT = "Antakya"
DEFAULT_PILOT_NEIGHBORHOOD = "Odabaşı Mahallesi"

# Türkiye haritası coğrafi sınırları (boylam, enlem)
TURKEY_LON_MIN, TURKEY_LON_MAX = 25.55, 44.95
TURKEY_LAT_MIN, TURKEY_LAT_MAX = 35.75, 42.20


def tr_title(text: str) -> str:
    """Türkçe büyük/küçük harf kurallarına (i->İ, ı->I) uygun başlık dönüştürücü."""
    if not text:
        return ""
    tr_upper_first = {"i": "İ", "ı": "I", "ğ": "Ğ", "ü": "Ü", "ş": "Ş", "ö": "Ö", "ç": "Ç"}
    tr_lower = {"İ": "i", "I": "ı", "Ğ": "ğ", "Ü": "ü", "Ş": "ş", "Ö": "ö", "Ç": "ç"}

    def lower_tr(s: str) -> str:
        return "".join(tr_lower.get(ch, ch.lower()) for ch in s)

    words = lower_tr(text.strip()).split()
    formatted = []
    for w in words:
        first = tr_upper_first.get(w[0], w[0].upper())
        formatted.append(first + w[1:])
    return " ".join(formatted)


@dataclass
class DistrictGeo:
    plate: int
    name: str
    lat: float
    lon: float
    rings: List[List[Tuple[float, float]]] = field(default_factory=list)
    bbox: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)


@dataclass
class ProvinceGeo:
    plate: int
    name: str
    lat: float
    lon: float
    districts: List[str] = field(default_factory=list)
    district_geos: Dict[str, DistrictGeo] = field(default_factory=dict)
    # Her eleman bir poligonun dış halkasını oluşturan (lon, lat) listesi
    rings: List[List[Tuple[float, float]]] = field(default_factory=list)
    bbox: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)  # min_lon, min_lat, max_lon, max_lat


def _extract_rings(geometry: dict) -> List[List[Tuple[float, float]]]:
    geom_type = geometry.get("type")
    coords = geometry.get("coordinates", [])
    rings: List[List[Tuple[float, float]]] = []

    if geom_type == "Polygon":
        if coords:
            rings.append([(float(pt[0]), float(pt[1])) for pt in coords[0]])
    elif geom_type == "MultiPolygon":
        for poly in coords:
            if poly and poly[0]:
                rings.append([(float(pt[0]), float(pt[1])) for pt in poly[0]])
    return rings


def _compute_bbox(rings: List[List[Tuple[float, float]]]) -> Tuple[float, float, float, float]:
    lons = [pt[0] for ring in rings for pt in ring]
    lats = [pt[1] for ring in rings for pt in ring]
    if not lons:
        return (TURKEY_LON_MIN, TURKEY_LAT_MIN, TURKEY_LON_MAX, TURKEY_LAT_MAX)
    return (min(lons), min(lats), max(lons), max(lats))


def load_turkey_geo_data(
    provinces_path: Path = PROVINCES_GEOJSON_PATH,
    districts_path: Path = DISTRICTS_JSON_PATH,
) -> Dict[int, ProvinceGeo]:
    """Yerel GeoJSON ve ilçe dosyasından 81 ili çevrimdışı olarak yükler."""
    with open(provinces_path, encoding="utf-8") as f:
        geo = json.load(f)

    cities_by_plate: Dict[int, dict] = {}
    if districts_path.exists():
        with open(districts_path, encoding="utf-8") as f:
            cities_list = json.load(f)
        for item in cities_list:
            plate = int(item["plate"])
            cities_by_plate[plate] = item

    provinces: Dict[int, ProvinceGeo] = {}
    for feat in geo.get("features", []):
        props = feat.get("properties", {})
        plate = int(props["number"])
        rings = _extract_rings(feat.get("geometry", {}))
        bbox = _compute_bbox(rings)

        city_meta = cities_by_plate.get(plate)
        if city_meta:
            name = tr_title(str(city_meta["name"]))
            lat = float(city_meta["latitude"])
            lon = float(city_meta["longitude"])
            districts = [tr_title(str(c)) for c in city_meta.get("counties", [])]
        else:
            name = tr_title(str(props.get("name", f"İl {plate}")))
            lon = (bbox[0] + bbox[2]) / 2.0
            lat = (bbox[1] + bbox[3]) / 2.0
            districts = ["Merkez"]

        provinces[plate] = ProvinceGeo(
            plate=plate,
            name=name,
            lat=lat,
            lon=lon,
            districts=districts,
            rings=rings,
            bbox=bbox,
        )

    # 973 gerçek ilçe sınır poligonunu (çevrimdışı tr_districts.geojson) illere bağla
    if DISTRICTS_GEOJSON_PATH.exists():
        with open(DISTRICTS_GEOJSON_PATH, encoding="utf-8") as f:
            dgeo = json.load(f)
        for feat in dgeo.get("features", []):
            props = feat.get("properties", {})
            plate = int(props["plate"])
            if plate not in provinces:
                continue
            dname = tr_title(str(props["name"]))
            drings = _extract_rings(feat.get("geometry", {}))
            if not drings:
                continue
            dbbox = _compute_bbox(drings)
            dlon = float(props.get("lon", (dbbox[0] + dbbox[2]) / 2.0))
            dlat = float(props.get("lat", (dbbox[1] + dbbox[3]) / 2.0))
            provinces[plate].district_geos[dname] = DistrictGeo(
                plate=plate,
                name=dname,
                lat=dlat,
                lon=dlon,
                rings=drings,
                bbox=dbbox,
            )
            if dname not in provinces[plate].districts:
                provinces[plate].districts.append(dname)

        # İlçe listesini Türkçe alfabe sırasına göre sırala
        tr_alphabet = "aâbcçdefgğhıîijklmnoöprsştuûüvyz"
        tr_rank = {ch: idx for idx, ch in enumerate(tr_alphabet)}

        def tr_sort_key(text: str) -> tuple:
            low = text.replace("İ", "i").replace("I", "ı").lower()
            return tuple(tr_rank.get(ch, 100 + ord(ch)) for ch in low)

        for prov in provinces.values():
            if prov.district_geos:
                prov.districts = sorted(prov.district_geos.keys(), key=tr_sort_key)

    return provinces
