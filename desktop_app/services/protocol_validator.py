"""Gateway -> PC JSON Lines protokol ayrıştırıcı ve doğrulayıcı."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Dict, Optional, Tuple, Union

from desktop_app.app.config import SAMPLE_BUILDINGS, VALID_EVENT_TYPES, VALID_SEVERITIES
from desktop_app.app.models import HeartbeatMessage, TelemetryEvent

_RX_JSON_PATTERN = re.compile(
    r"^RX_JSON\|RSSI:(-?\d+)\|SNR:(-?\d+(?:\.\d+)?)\|DATA:(\{.*\})$"
)


class ProtocolValidationError(ValueError):
    """Gelen seri satırı geçerli protokol şemasına uymadığında fırlatılır."""


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _require_non_empty_str(data: Dict[str, Any], key: str) -> str:
    val = data.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ProtocolValidationError(f"'{key}' alanı boş olmayan metin olmalıdır.")
    return val.strip()


def _parse_optional_int(
    data: Dict[str, Any], key: str, min_val: int, max_val: int
) -> int | None:
    if key not in data or data[key] is None:
        return None
    val = data[key]
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ProtocolValidationError(f"'{key}' sayısal olmalıdır.")
    ival = int(round(val))
    if not (min_val <= ival <= max_val):
        raise ProtocolValidationError(
            f"'{key}' değeri [{min_val}, {max_val}] aralığında olmalıdır (gelen: {ival})."
        )
    return ival


def _parse_optional_float(
    data: Dict[str, Any], key: str, min_val: float, max_val: float
) -> float | None:
    if key not in data or data[key] is None:
        return None
    val = data[key]
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ProtocolValidationError(f"'{key}' ondalıklı sayı olmalıdır.")
    fval = float(val)
    if not (min_val <= fval <= max_val):
        raise ProtocolValidationError(
            f"'{key}' değeri [{min_val}, {max_val}] aralığında olmalıdır (gelen: {fval})."
        )
    return fval


def parse_json_line(
    raw_line: str,
) -> Tuple[str, Union[TelemetryEvent, HeartbeatMessage]]:
    """
    Tek bir seri satırını doğrular ve (kind, nesne) döndürür.

    Desteklenen formatlar:
      1) Saf JSON Lines:
         - "HEARTBEAT": {"type": "HEARTBEAT", "uptime_ms": ...}
         - "EVENT"    : {"type": "EVENT", "message_id": ..., "node_id": ...,
                         "building_id": ..., "event_type": ..., "severity": ...}
      2) Gateway LoRa sarmalı formatı:
         - RX_JSON|RSSI:-85|SNR:8.5|DATA:{"type":"EVENT",...}
           (Gateway'in ölçtüğü gerçek RSSI/SNR değerleri olaya otomatik enjekte edilir.)
    """
    stripped = raw_line.strip()
    if not stripped:
        raise ProtocolValidationError("Boş satır.")

    injected_rssi: Optional[int] = None
    injected_snr: Optional[float] = None
    json_text = stripped

    rx_match = _RX_JSON_PATTERN.match(stripped)
    if rx_match:
        injected_rssi = int(rx_match.group(1))
        injected_snr = float(rx_match.group(2))
        json_text = rx_match.group(3).strip()

    if not (json_text.startswith("{") and json_text.endswith("}")):
        raise ProtocolValidationError("JSON nesnesi değil (metin/boot çıktısı).")

    try:
        payload = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise ProtocolValidationError(f"Geçersiz JSON sözdizimi: {exc.msg}") from exc

    if not isinstance(payload, dict):
        raise ProtocolValidationError("JSON kök elemanı nesne (dict) olmalıdır.")

    if injected_rssi is not None and payload.get("rssi") is None:
        payload["rssi"] = injected_rssi
    if injected_snr is not None and payload.get("snr") is None:
        payload["snr"] = injected_snr

    msg_type = str(payload.get("type", "")).strip().upper()
    # Gerçek LoRa düğümü type ve building_id alanlarını göndermeyebilir.
    # event_type mevcutsa bu paket bir olay paketi kabul edilir.
    if not msg_type and payload.get("event_type"):
        msg_type = "EVENT"

    if msg_type == "HEARTBEAT":
        uptime = _parse_optional_int(payload, "uptime_ms", 0, 2**32 - 1)
        if uptime is None:
            raise ProtocolValidationError("HEARTBEAT için 'uptime_ms' zorunludur.")
        gateway_id = str(payload.get("gateway_id", "GW-01")).strip() or "GW-01"
        lora_ok = payload.get("lora_ok")
        if lora_ok is not None and not isinstance(lora_ok, bool):
            raise ProtocolValidationError("'lora_ok' boolean olmalıdır.")
        stage = _parse_optional_int(payload, "stage", 0, 99)
        hb = HeartbeatMessage(
            gateway_id=gateway_id,
            uptime_ms=uptime,
            lora_ok=lora_ok,
            stage=stage,
            received_at=_now_iso(),
            raw_json=stripped,
        )
        return ("HEARTBEAT", hb)

    if msg_type == "EVENT":
        message_id = _require_non_empty_str(payload, "message_id")
        node_id = _require_non_empty_str(payload, "node_id").upper()

        # NODE01 / NODE-01 gibi yazımları aynı düğüm olarak değerlendir.
        normalize_id = lambda value: re.sub(r"[^A-Z0-9]", "", str(value).upper())
        matched_building = next(
            (item for item in SAMPLE_BUILDINGS
             if normalize_id(item["node_id"]) == normalize_id(node_id)),
            None,
        )
        if matched_building:
            node_id = str(matched_building["node_id"])
        building_raw = payload.get("building_id")
        if isinstance(building_raw, str) and building_raw.strip():
            building_id = building_raw.strip().upper()
        elif matched_building:
            building_id = str(matched_building["building_id"]).upper()
        else:
            raise ProtocolValidationError(
                f"'{node_id}' düğümü için building_id eşlemesi bulunamadı. "
                "desktop_app/app/config.py içindeki SAMPLE_BUILDINGS listesini kontrol edin."
            )

        event_type = _require_non_empty_str(payload, "event_type").upper()
        # Sensör düğümünün deprem/titreşim sınıfını arayüzün desteklediği tipe eşle.
        event_type = {"QUAKE": "VIBRATION", "EARTHQUAKE": "VIBRATION"}.get(
            event_type, event_type
        )
        if event_type not in VALID_EVENT_TYPES:
            raise ProtocolValidationError(
                f"Desteklenmeyen event_type: '{event_type}'. "
                f"Geçerliler: {sorted(VALID_EVENT_TYPES)}"
            )

        severity = _require_non_empty_str(payload, "severity").upper()
        if severity not in VALID_SEVERITIES:
            raise ProtocolValidationError(
                f"Desteklenmeyen severity: '{severity}'. "
                f"Geçerliler: {sorted(VALID_SEVERITIES)}"
            )

        rssi = _parse_optional_int(payload, "rssi", -160, 0)
        snr = _parse_optional_float(payload, "snr", -30.0, 30.0)
        confidence = _parse_optional_float(payload, "confidence", 0.0, 1.0)
        hop_count = _parse_optional_int(payload, "hop_count", 0, 16)
        node_uptime_ms = _parse_optional_int(payload, "node_uptime_ms", 0, 2**32 - 1)

        relayed_by_raw = payload.get("relayed_by")
        relayed_by = (
            str(relayed_by_raw).strip()
            if isinstance(relayed_by_raw, str) and relayed_by_raw.strip()
            else None
        )

        source_id_raw = payload.get("source_id")
        source_id = (
            str(source_id_raw).strip().upper()
            if isinstance(source_id_raw, str) and source_id_raw.strip()
            else None
        )
        last_hop_raw = payload.get("last_hop")
        last_hop = (
            str(last_hop_raw).strip().upper()
            if isinstance(last_hop_raw, str) and last_hop_raw.strip()
            else None
        )
        ttl = _parse_optional_int(payload, "ttl", 0, 32)
        acc_peak = _parse_optional_float(payload, "acc_peak", 0.0, 100.0)
        tilt = _parse_optional_float(payload, "tilt", -360.0, 360.0)
        snd_peak = _parse_optional_int(payload, "snd_peak", 0, 65535)

        effective_hops = hop_count if hop_count is not None else 0
        if relayed_by is None and effective_hops > 0 and last_hop:
            relayed_by = last_hop

        # ADR-004: ESP32'de RTC/GPS yoksa gerçek takvim saatini PC atar;
        # dışarıdan geçerli bir timestamp gelmişse onu korur.
        raw_ts = payload.get("timestamp")
        timestamp = (
            raw_ts.strip()
            if isinstance(raw_ts, str) and raw_ts.strip()
            else _now_iso()
        )

        simulated = bool(payload.get("simulated", False))

        event = TelemetryEvent(
            message_id=message_id,
            node_id=node_id,
            building_id=building_id,
            event_type=event_type,
            severity=severity,
            timestamp=timestamp,
            rssi=rssi,
            snr=snr,
            confidence=confidence,
            hop_count=effective_hops,
            relayed_by=relayed_by,
            source_id=source_id,
            last_hop=last_hop,
            ttl=ttl,
            acc_peak=acc_peak,
            tilt=tilt,
            snd_peak=snd_peak,
            node_uptime_ms=node_uptime_ms,
            simulated=simulated,
            acknowledged=False,
            raw_json=stripped,
        )
        return ("EVENT", event)

    raise ProtocolValidationError(
        f"Bilinmeyen mesaj türü: '{msg_type or '(boş)'}'."
    )
