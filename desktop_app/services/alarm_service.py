"""Bina durumları, aktif alarmlar, yinelenen paket kontrolü ve test alarmı servisi."""

from __future__ import annotations

import json
import random
import time
from collections import deque
from datetime import datetime
from typing import Deque, Dict, List, Optional, Set

from desktop_app.app.config import (
    DUPLICATE_CACHE_SIZE,
    HEARTBEAT_TIMEOUT_SECONDS,
    SAMPLE_BUILDINGS,
    SEVERITY_RANK,
)
from desktop_app.app.models import (
    BuildingInfo,
    BuildingState,
    HeartbeatMessage,
    IngestResult,
    TelemetryEvent,
)
from desktop_app.database.repository import EventRepository
from desktop_app.services.protocol_validator import (
    ProtocolValidationError,
    parse_json_line,
)


class AlarmService:
    """Gelen olayları işler, binaları günceller, yinelenen mesajları eler ve SQLite'a yazar."""

    def __init__(self, repository: EventRepository) -> None:
        self.repository = repository
        self.buildings: Dict[str, BuildingState] = {}
        self._seen_order: Deque[str] = deque()
        self._seen_ids: Set[str] = set()
        self.last_heartbeat: Optional[HeartbeatMessage] = None
        self.last_heartbeat_monotonic: Optional[float] = None
        self.last_lora_rx_monotonic: Optional[float] = None
        self.last_lora_rssi: Optional[int] = None
        self.last_lora_snr: Optional[float] = None
        self.live_lora_rx_count: int = 0
        self.total_events_received: int = 0
        self.duplicate_count: int = 0
        self.invalid_count: int = 0
        self._sample_seq: int = 0

        for item in SAMPLE_BUILDINGS:
            info = BuildingInfo(
                building_id=str(item["building_id"]),
                name=str(item["name"]),
                sector=str(item["sector"]),
                node_id=str(item["node_id"]),
                map_x=float(item["map_x"]),
                map_y=float(item["map_y"]),
                sample_lat=float(item["sample_lat"]),
                sample_lon=float(item["sample_lon"]),
            )
            self.buildings[info.building_id] = BuildingState(info=info)

        self._hydrate_from_database()

    def _hydrate_from_database(self) -> None:
        """Uygulama yeniden açıldığında veritabanındaki son olayları bina kartlarına yükler."""
        recent = self.repository.list_recent_events(limit=200)
        for ev in reversed(recent):
            self._remember_message_id(ev.message_id)
            state = self._ensure_building(ev.building_id, ev.node_id)
            if ev.event_type != "HEARTBEAT":
                state.alarm_count += 1
                if not ev.acknowledged:
                    state.active_alarm = True
                    if SEVERITY_RANK[ev.severity] >= SEVERITY_RANK[state.severity]:
                        state.severity = ev.severity
            state.last_event = ev
        self.total_events_received = self.repository.count_events()

    def _ensure_building(self, building_id: str, node_id: str) -> BuildingState:
        if building_id not in self.buildings:
            # Tanımsız bir bina kimliği gelirse haritada sağ alt bölgeye dinamik ekle
            idx = len(self.buildings)
            info = BuildingInfo(
                building_id=building_id,
                name=f"Dinamik Bina ({building_id})",
                sector="Tanımsız Sektör",
                node_id=node_id,
                map_x=min(0.85, 0.18 + (idx % 5) * 0.15),
                map_y=0.84,
                sample_lat=39.9180,
                sample_lon=32.8540,
            )
            self.buildings[building_id] = BuildingState(info=info)
        return self.buildings[building_id]

    def _remember_message_id(self, message_id: str) -> None:
        if message_id in self._seen_ids:
            return
        if len(self._seen_order) >= DUPLICATE_CACHE_SIZE:
            oldest = self._seen_order.popleft()
            self._seen_ids.discard(oldest)
        self._seen_order.append(message_id)
        self._seen_ids.add(message_id)

    def _format_gw_meta(self, line: str) -> str:
        """NODE-3'ün GW_META tanılama satırını okunaklı Türkçeye çevirir."""
        parts: Dict[str, str] = {}
        for token in line.split("|")[1:]:
            if ":" in token:
                key, val = token.split(":", 1)
                parts[key.strip().upper()] = val.strip()
        msg_id = parts.get("ID", "—")
        source = parts.get("SOURCE", "—")
        last_hop = parts.get("LAST_HOP", "—")
        hops = parts.get("HOPS", "0")
        rx_count = parts.get("RX_COUNT", "—")
        route = (
            f"Doğrudan ({source} → GW-01)"
            if hops == "0"
            else f"Röleli ({source} → {last_hop} → GW-01, {hops} hop)"
        )
        return f"Gateway yolu [{msg_id}]: {route} | RX #{rx_count}"

    def _format_sys_message(self, line: str) -> str:
        """Gateway'in SYS JSON mesajını okunaklı Türkçeye çevirir."""
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return "Gateway sistem mesajı"
        status = str(data.get("status", "INFO")).upper()
        msg = str(data.get("msg", "")).strip()
        gw_id = str(data.get("gateway_id", "")).strip()
        freq = str(data.get("freq", "")).strip()
        sf = data.get("sf")
        meta = []
        if gw_id:
            meta.append(gw_id)
        if freq:
            meta.append(freq)
        if sf is not None:
            meta.append(f"SF{sf}")
        suffix = f" ({', '.join(meta)})" if meta else ""
        return f"Gateway {status}: {msg or 'durum güncellendi'}{suffix}"

    def ingest_serial_line(self, raw_line: str) -> IngestResult:
        """Seri porttan gelen ham satırı doğrular ve işler."""
        stripped = raw_line.strip()
        if not stripped:
            return IngestResult(kind="IGNORED", message="Boş satır", raw_line=raw_line)

        # NODE-3 (Gateway) tanılama satırlarını okunaklı hale getir
        if stripped.startswith("GW_META|"):
            return IngestResult(
                kind="IGNORED",
                message=self._format_gw_meta(stripped),
                raw_line=stripped,
            )
        if stripped.startswith("RX_DUPLICATE|"):
            dup_id = stripped.split(":", 1)[1].strip() if ":" in stripped else stripped
            return IngestResult(
                kind="IGNORED",
                message=f"Gateway yinelenen paketi eledi: {dup_id}",
                raw_line=stripped,
            )
        if stripped.startswith("RX_DROP|"):
            reason = stripped.split("|", 1)[1].strip() if "|" in stripped else stripped
            return IngestResult(
                kind="IGNORED",
                message=f"Gateway paketi reddetti ({reason})",
                raw_line=stripped,
            )

        is_json_obj = stripped.startswith("{") and stripped.endswith("}")
        is_rx_wrapped = stripped.startswith("RX_JSON|")
        if not (is_json_obj or is_rx_wrapped):
            return IngestResult(
                kind="IGNORED",
                message="JSON olmayan metin/log satırı",
                raw_line=stripped,
            )

        # Gateway SYS durum mesajları ("type":"SYS") hata sayacı artırmadan konsolda gösterilir
        if is_json_obj and '"type":"SYS"' in stripped.replace(" ", ""):
            return IngestResult(
                kind="IGNORED",
                message=self._format_sys_message(stripped),
                raw_line=stripped,
            )

        try:
            kind, parsed = parse_json_line(stripped)
        except ProtocolValidationError as exc:
            self.invalid_count += 1
            return IngestResult(
                kind="INVALID",
                message=str(exc),
                raw_line=stripped,
            )

        if kind == "HEARTBEAT":
            assert isinstance(parsed, HeartbeatMessage)
            self.last_heartbeat = parsed
            self.last_heartbeat_monotonic = time.monotonic()
            return IngestResult(
                kind="HEARTBEAT",
                heartbeat=parsed,
                message=f"Gateway yaşam sinyali ({parsed.gateway_id})",
                raw_line=stripped,
            )

        assert isinstance(parsed, TelemetryEvent)
        if parsed.message_id in self._seen_ids:
            self.duplicate_count += 1
            return IngestResult(
                kind="DUPLICATE",
                event=parsed,
                message=f"Yinelenen paket engellendi: {parsed.message_id}",
                raw_line=stripped,
            )

        self._remember_message_id(parsed.message_id)
        self.repository.save_event(parsed)
        self.total_events_received += 1

        # Gerçek seri/LoRa paket geldiğinde canlı radyo durumunu güncelle
        if not parsed.simulated:
            self.last_lora_rx_monotonic = time.monotonic()
            self.live_lora_rx_count += 1
            if parsed.rssi is not None:
                self.last_lora_rssi = parsed.rssi
            if parsed.snr is not None:
                self.last_lora_snr = parsed.snr

        state = self._ensure_building(parsed.building_id, parsed.node_id)
        if parsed.event_type == "HEARTBEAT":
            # Düğüm yaşam sinyali: aktif alarmı bozmaz, normal binayı kırmızıya çevirmez
            if not state.active_alarm:
                state.last_event = parsed
            return IngestResult(
                kind="EVENT",
                event=parsed,
                message=f"{parsed.building_id} -> Düğüm Yaşam Sinyali (RSSI={parsed.rssi}, SNR={parsed.snr})",
                raw_line=stripped,
            )

        state.active_alarm = True
        state.alarm_count += 1
        state.last_event = parsed
        if SEVERITY_RANK[parsed.severity] >= SEVERITY_RANK[state.severity]:
            state.severity = parsed.severity

        sensor_parts = []
        if parsed.acc_peak is not None:
            sensor_parts.append(f"İvme: {parsed.acc_peak:.2f}g")
        if parsed.tilt is not None:
            sensor_parts.append(f"Eğim: {parsed.tilt:.1f}°")
        if parsed.snd_peak is not None:
            sensor_parts.append(f"Ses: {parsed.snd_peak}")
        sensor_suffix = f" | {' · '.join(sensor_parts)}" if sensor_parts else ""

        return IngestResult(
            kind="EVENT",
            event=parsed,
            message=f"{parsed.building_id} -> {parsed.event_type} ({parsed.severity}){sensor_suffix}",
            raw_line=stripped,
        )

    def create_sample_alarm(
        self,
        building_id: Optional[str] = None,
        event_type: Optional[str] = None,
    ) -> IngestResult:
        """Arayüz testi için açıkça 'simulated: true' işaretli örnek alarm üretir."""
        self._sample_seq += 1
        building_ids = list(self.buildings.keys())
        b_id = building_id if building_id in self.buildings else building_ids[
            (self._sample_seq - 1) % len(building_ids)
        ]
        state = self.buildings[b_id]

        event_choices = [
            ("WHISTLE", "HIGH", 0.89),
            ("RHYTHMIC_KNOCK", "CRITICAL", 0.93),
            ("VIBRATION", "MEDIUM", 0.78),
        ]
        if event_type is not None:
            e_type = event_type
            severity = "HIGH" if e_type != "VIBRATION" else "MEDIUM"
            conf = 0.86
        else:
            e_type, severity, conf = event_choices[
                (self._sample_seq - 1) % len(event_choices)
            ]

        relayed = self._sample_seq % 2 == 0
        payload = {
            "protocol_version": 1,
            "type": "EVENT",
            "message_id": f"SIM-{datetime.now().strftime('%H%M%S')}-{self._sample_seq:03d}",
            "node_id": state.info.node_id,
            "building_id": b_id,
            "event_type": e_type,
            "severity": severity,
            "confidence": round(min(0.99, max(0.55, conf + random.uniform(-0.04, 0.04))), 2),
            "hop_count": 1 if relayed else 0,
            "relayed_by": "RELAY-01" if relayed else None,
            "rssi": random.randint(-102, -72),
            "snr": round(random.uniform(2.5, 11.5), 1),
            "simulated": True,
        }
        return self.ingest_serial_line(json.dumps(payload, ensure_ascii=False))

    def acknowledge_building(self, building_id: str) -> None:
        if building_id not in self.buildings:
            return
        state = self.buildings[building_id]
        state.active_alarm = False
        state.severity = "NORMAL"
        if state.last_event is not None:
            state.last_event.acknowledged = True
        self.repository.acknowledge_building(building_id)

    def reset_all_active_alarms(self) -> None:
        for state in self.buildings.values():
            state.active_alarm = False
            state.severity = "NORMAL"
            if state.last_event is not None:
                state.last_event.acknowledged = True
        self.repository.acknowledge_all()

    def clear_history(self) -> None:
        self.repository.clear_all_events()
        self._seen_order.clear()
        self._seen_ids.clear()
        self.total_events_received = 0
        self.duplicate_count = 0
        self.invalid_count = 0
        for state in self.buildings.values():
            state.active_alarm = False
            state.severity = "NORMAL"
            state.alarm_count = 0
            state.last_event = None

    def get_active_buildings(self) -> List[BuildingState]:
        active = [b for b in self.buildings.values() if b.active_alarm]
        active.sort(
            key=lambda b: (
                SEVERITY_RANK[b.severity],
                b.last_event.timestamp if b.last_event else "",
            ),
            reverse=True,
        )
        return active

    def get_recent_events(self, limit: int = 200) -> List[TelemetryEvent]:
        return self.repository.list_recent_events(limit=limit)

    def is_heartbeat_fresh(self) -> bool:
        now = time.monotonic()
        hb_ok = (
            self.last_heartbeat_monotonic is not None
            and (now - self.last_heartbeat_monotonic) <= HEARTBEAT_TIMEOUT_SECONDS
        )
        rx_ok = (
            self.last_lora_rx_monotonic is not None
            and (now - self.last_lora_rx_monotonic) <= HEARTBEAT_TIMEOUT_SECONDS
        )
        return hb_ok or rx_ok

    # --- Dinamik Mahalle / Sektör Yönetimi (Seçenek C) ---

    def ensure_default_neighborhoods(self, plate: int, district: str) -> List[Dict[str, str]]:
        existing = self.repository.list_neighborhoods(plate, district)
        if existing:
            return existing
        now = datetime.now().isoformat(timespec="seconds")
        if plate == 31 and district == "Antakya":
            defaults = [
                ("Odabaşı Mahallesi", "HAT-ANT-01"),
                ("Kışlasaray Mahallesi", "HAT-ANT-02"),
                ("Cumhuriyet Mahallesi", "HAT-ANT-03"),
                ("Gazi Mahallesi", "HAT-ANT-04"),
            ]
        else:
            defaults = [
                (f"{district} Merkez Mahallesi", f"P{plate:02d}-01"),
                ("Cumhuriyet Mahallesi (Örnek)", f"P{plate:02d}-02"),
            ]
        for nb_name, code in defaults:
            self.repository.add_neighborhood(plate, district, nb_name, code, now)
        return self.repository.list_neighborhoods(plate, district)

    def add_neighborhood(self, plate: int, district: str, name: str) -> bool:
        now = datetime.now().isoformat(timespec="seconds")
        existing = self.repository.list_neighborhoods(plate, district)
        code = f"P{plate:02d}-{len(existing) + 1:02d}"
        return self.repository.add_neighborhood(plate, district, name, code, now)

    def delete_neighborhood(self, plate: int, district: str, name: str) -> None:
        self.repository.delete_neighborhood(plate, district, name)
