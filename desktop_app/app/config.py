"""Uygulama sabitleri, örnek maket bina koordinatları ve tema renkleri."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

APP_TITLE = "AFAD LoRa Enkaz İzleme Merkezi (Deneysel Prototip)"
DISCLAIMER_TEXT = (
    "DENEYSEL AKADEMİK PROTOTİP — Gerçek AFAD altyapısına bağlı değildir; "
    "haritadaki konumlar örnek maket koordinatlarıdır."
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "desktop_app" / "data"
DEFAULT_DB_PATH = DATA_DIR / "afad_events.db"

DEFAULT_BAUD_RATE = 115200
SUPPORTED_BAUD_RATES = [9600, 57600, 115200, 230400]
HEARTBEAT_TIMEOUT_SECONDS = 15.0
DUPLICATE_CACHE_SIZE = 256

# Örnek maket sektör binaları — GERÇEK GPS/AFAD KONUMU DEĞİLDİR!
# map_x ve map_y değerleri [0.0, 1.0] aralığında maket haritası konumu içindir.
SAMPLE_BUILDINGS: List[Dict[str, object]] = [
    {
        "building_id": "B-01",
        "name": "Blok A (Örnek Maket)",
        "sector": "Sektör 1 - Kuzey",
        "node_id": "NODE-01",
        "map_x": 0.22,
        "map_y": 0.30,
        "sample_lat": 39.9208,
        "sample_lon": 32.8541,
    },
    {
        "building_id": "B-02",
        "name": "Blok B (Örnek Maket)",
        "sector": "Sektör 1 - Merkez",
        "node_id": "NODE-02",
        "map_x": 0.48,
        "map_y": 0.25,
        "sample_lat": 39.9214,
        "sample_lon": 32.8558,
    },
    {
        "building_id": "B-03",
        "name": "Blok C (Örnek Maket)",
        "sector": "Sektör 2 - Doğu",
        "node_id": "NODE-03",
        "map_x": 0.76,
        "map_y": 0.36,
        "sample_lat": 39.9202,
        "sample_lon": 32.8576,
    },
    {
        "building_id": "B-04",
        "name": "Blok D (Örnek Maket)",
        "sector": "Sektör 2 - Güney",
        "node_id": "NODE-04",
        "map_x": 0.34,
        "map_y": 0.68,
        "sample_lat": 39.9189,
        "sample_lon": 32.8549,
    },
    {
        "building_id": "B-05",
        "name": "Blok E (Örnek Maket)",
        "sector": "Sektör 3 - Batı",
        "node_id": "NODE-05",
        "map_x": 0.68,
        "map_y": 0.72,
        "sample_lat": 39.9185,
        "sample_lon": 32.8570,
    },
]

# Sabit röle ve gateway konumları (örnek maket yerleşimi)
SAMPLE_INFRA_NODES: List[Dict[str, object]] = [
    {
        "id": "RELAY-01",
        "label": "Röle Düğümü",
        "role": "RELAY",
        "map_x": 0.50,
        "map_y": 0.50,
    },
    {
        "id": "GW-01",
        "label": "AFAD Gateway",
        "role": "GATEWAY",
        "map_x": 0.88,
        "map_y": 0.84,
    },
]

EVENT_TYPE_LABELS: Dict[str, str] = {
    "WHISTLE": "Düdük Sesi",
    "RHYTHMIC_KNOCK": "Ritmik Vurma",
    "VIBRATION": "Sarsıntı / Titreşim",
    "COLLAPSE": "Göçük / Devrilme",
    "COMBINED": "Çoklu Belirti",
    "HEARTBEAT": "Düğüm Yaşam Sinyali",
    "TEST": "Test Alarmı",
}

VALID_EVENT_TYPES = set(EVENT_TYPE_LABELS.keys())

SEVERITY_LABELS: Dict[str, str] = {
    "NORMAL": "Normal",
    "LOW": "Düşük",
    "MEDIUM": "Orta",
    "HIGH": "Yüksek",
    "CRITICAL": "Kritik",
}

VALID_SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}

SEVERITY_RANK: Dict[str, int] = {
    "NORMAL": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}

# (Arka plan / vurgu, kenarlık, metin)
SEVERITY_COLORS: Dict[str, Tuple[str, str, str]] = {
    "NORMAL": ("#16302B", "#1F8A70", "#7CE5C5"),
    "LOW": ("#1D2D44", "#3B82F6", "#93C5FD"),
    "MEDIUM": ("#3B2F13", "#F59E0B", "#FDE68A"),
    "HIGH": ("#451A1A", "#EF4444", "#FCA5A5"),
    "CRITICAL": ("#5A101E", "#FF2E54", "#FFD1DC"),
}
