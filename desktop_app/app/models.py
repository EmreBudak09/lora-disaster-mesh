"""Uygulama içi veri modelleri."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BuildingInfo:
    building_id: str
    name: str
    sector: str
    node_id: str
    map_x: float
    map_y: float
    sample_lat: float
    sample_lon: float


@dataclass
class TelemetryEvent:
    message_id: str
    node_id: str
    building_id: str
    event_type: str
    severity: str
    timestamp: str
    rssi: Optional[int] = None
    snr: Optional[float] = None
    confidence: Optional[float] = None  # Algoritmik güven skoru [0.0, 1.0] (RF'den ayrı!)
    hop_count: int = 0
    relayed_by: Optional[str] = None
    source_id: Optional[str] = None
    last_hop: Optional[str] = None
    ttl: Optional[int] = None
    acc_peak: Optional[float] = None
    tilt: Optional[float] = None
    snd_peak: Optional[int] = None
    node_uptime_ms: Optional[int] = None
    simulated: bool = False
    acknowledged: bool = False
    raw_json: str = ""
    db_id: Optional[int] = None


@dataclass
class HeartbeatMessage:
    gateway_id: str
    uptime_ms: int
    lora_ok: Optional[bool] = None
    stage: Optional[int] = None
    received_at: str = ""
    raw_json: str = ""


@dataclass
class BuildingState:
    info: BuildingInfo
    severity: str = "NORMAL"
    active_alarm: bool = False
    last_event: Optional[TelemetryEvent] = None
    alarm_count: int = 0


@dataclass
class IngestResult:
    kind: str  # "EVENT" | "HEARTBEAT" | "DUPLICATE" | "IGNORED" | "INVALID"
    event: Optional[TelemetryEvent] = None
    heartbeat: Optional[HeartbeatMessage] = None
    message: str = ""
    raw_line: str = field(default="")
