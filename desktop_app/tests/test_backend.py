"""Masaüstü uygulaması backend birim testleri (protokol doğrulama, SQLite, alarm servisi)."""

from __future__ import annotations

import json
import pytest

from desktop_app.database.repository import EventRepository
from desktop_app.services.alarm_service import AlarmService
from desktop_app.services.protocol_validator import (
    ProtocolValidationError,
    parse_json_line,
)


def test_parse_valid_event_without_explicit_type():
    raw = json.dumps(
        {
            "message_id": "MSG-0001",
            "node_id": "NODE-01",
            "building_id": "B-01",
            "event_type": "WHISTLE",
            "severity": "HIGH",
            "confidence": 0.88,
            "rssi": -85,
            "snr": 8.5,
        }
    )
    kind, ev = parse_json_line(raw)
    assert kind == "EVENT"
    assert ev.building_id == "B-01"
    assert ev.event_type == "WHISTLE"
    assert ev.confidence == 0.88
    assert ev.rssi == -85
    assert ev.snr == 8.5
    assert ev.timestamp  # PC tarafından otomatik ISO-8601 atanmış olmalı


def test_parse_stage1_heartbeat():
    raw = '{"type":"HEARTBEAT","stage":1,"uptime_ms":15000,"led_on":true}'
    kind, hb = parse_json_line(raw)
    assert kind == "HEARTBEAT"
    assert hb.uptime_ms == 15000
    assert hb.stage == 1


def test_reject_invalid_rssi_and_confidence():
    bad_rssi = json.dumps(
        {
            "type": "EVENT",
            "message_id": "MSG-1",
            "node_id": "NODE-01",
            "building_id": "B-01",
            "event_type": "WHISTLE",
            "severity": "HIGH",
            "rssi": 42,  # RSSI pozitif olamaz
        }
    )
    with pytest.raises(ProtocolValidationError):
        parse_json_line(bad_rssi)

    bad_conf = json.dumps(
        {
            "type": "EVENT",
            "message_id": "MSG-2",
            "node_id": "NODE-01",
            "building_id": "B-01",
            "event_type": "WHISTLE",
            "severity": "HIGH",
            "confidence": 1.5,  # [0, 1] dışında
        }
    )
    with pytest.raises(ProtocolValidationError):
        parse_json_line(bad_conf)


def test_alarm_service_deduplication_and_sqlite_persistence():
    repo = EventRepository(":memory:")
    service = AlarmService(repo)

    raw = json.dumps(
        {
            "type": "EVENT",
            "message_id": "NODE01-0042",
            "node_id": "NODE-01",
            "building_id": "B-01",
            "event_type": "RHYTHMIC_KNOCK",
            "severity": "CRITICAL",
            "confidence": 0.91,
            "hop_count": 1,
            "relayed_by": "RELAY-01",
            "rssi": -92,
            "snr": 6.2,
        }
    )

    first = service.ingest_serial_line(raw)
    second = service.ingest_serial_line(raw)

    assert first.kind == "EVENT"
    assert second.kind == "DUPLICATE"
    assert service.duplicate_count == 1
    assert repo.count_events() == 1
    assert service.buildings["B-01"].active_alarm is True
    assert service.buildings["B-01"].severity == "CRITICAL"

    # Bilgisayardan gelen rastgele ESP32 boot metni uygulamayı çökertmemeli
    boot_msg = service.ingest_serial_line("ets Jul 29 2019 12:21:46")
    assert boot_msg.kind == "IGNORED"

    # Bozuk JSON yakalanmalı
    broken = service.ingest_serial_line('{"type":"EVENT", broken}')
    assert broken.kind == "INVALID"
    assert service.invalid_count == 1

    # Onaylama (acknowledge) bina alarmını normale döndürmeli
    service.acknowledge_building("B-01")
    assert service.buildings["B-01"].active_alarm is False
    assert service.buildings["B-01"].severity == "NORMAL"
    repo.close()


def test_sample_alarm_marks_simulated_flag():
    repo = EventRepository(":memory:")
    service = AlarmService(repo)
    res = service.create_sample_alarm(building_id="B-01", event_type="WHISTLE")
    assert res.kind == "EVENT"
    assert res.event is not None
    assert res.event.simulated is True
    assert service.buildings["B-01"].active_alarm is True
    repo.close()


def test_parse_gateway_rx_json_wrapped_lora_packet():
    repo = EventRepository(":memory:")
    service = AlarmService(repo)

    # 1) Düğüm yaşam sinyali (HEARTBEAT): linki canlı yapar ama yanlış alarm yakmaz
    hb_line = (
        'RX_JSON|RSSI:-45|SNR:9.8|DATA:'
        '{"type":"EVENT","message_id":"NODE01-0090","node_id":"NODE-01",'
        '"building_id":"B-01","event_type":"HEARTBEAT","severity":"LOW","confidence":0.99}'
    )
    res_hb = service.ingest_serial_line(hb_line)
    assert res_hb.kind == "EVENT"
    assert service.is_heartbeat_fresh() is True
    assert service.live_lora_rx_count == 1
    assert service.last_lora_rssi == -45
    assert service.buildings["B-01"].active_alarm is False

    # 2) Gerçek WHISTLE LoRa olayı: binayı alarma geçirir ve gerçek RSSI/SNR yazar
    whistle_line = (
        'RX_JSON|RSSI:-42|SNR:10.8|DATA:'
        '{"type":"EVENT","message_id":"NODE01-0087","node_id":"NODE-01",'
        '"building_id":"B-01","event_type":"WHISTLE","severity":"HIGH","confidence":0.90}'
    )
    res = service.ingest_serial_line(whistle_line)
    assert res.kind == "EVENT"
    assert res.event is not None
    assert res.event.rssi == -42
    assert res.event.snr == 10.8
    assert res.event.simulated is False
    assert service.live_lora_rx_count == 2
    assert service.buildings["B-01"].active_alarm is True
    assert service.buildings["B-01"].severity == "HIGH"
    repo.close()


def test_parse_node3_gateway_and_node1_sensor_fields():
    repo = EventRepository(":memory:")
    service = AlarmService(repo)

    # NODE-3 SYS READY mesajı
    sys_line = (
        '{"type":"SYS","status":"READY","gateway_id":"GW-01",'
        '"freq":"433.5MHz","sf":7,"msg":"AFAD Gateway dinlemede"}'
    )
    res_sys = service.ingest_serial_line(sys_line)
    assert res_sys.kind == "IGNORED"
    assert "Gateway READY" in res_sys.message
    assert "GW-01" in res_sys.message
    assert service.invalid_count == 0

    # NODE-1 QUAKE paketi (NODE-3 tarafından RX_JSON ile sarmalanmış)
    rx_line = (
        'RX_JSON|RSSI:-51|SNR:9.5|DATA:'
        '{"protocol_version":1,"message_id":"NODE01-0065","node_id":"NODE01",'
        '"source_id":"NODE01","last_hop":"NODE02","destination":"GATEWAY",'
        '"event_type":"QUAKE","severity":"HIGH","ttl":5,"hop_count":1,'
        '"acc_peak":2.80,"tilt":94.3,"snd_peak":1405}'
    )
    res_ev = service.ingest_serial_line(rx_line)
    assert res_ev.kind == "EVENT"
    assert res_ev.event is not None
    ev = res_ev.event
    assert ev.node_id == "NODE-01"
    assert ev.building_id == "B-01"
    assert ev.event_type == "VIBRATION"
    assert ev.source_id == "NODE01"
    assert ev.last_hop == "NODE02"
    assert ev.relayed_by == "NODE02"
    assert ev.hop_count == 1
    assert ev.ttl == 5
    assert ev.acc_peak == 2.80
    assert ev.tilt == 94.3
    assert ev.snd_peak == 1405
    assert "İvme: 2.80g" in res_ev.message
    assert "Eğim: 94.3°" in res_ev.message
    assert "Ses: 1405" in res_ev.message

    # SQLite'a kaydolup geri okunduğunu doğrula
    saved = repo.list_recent_events(limit=1)[0]
    assert saved.acc_peak == 2.80
    assert saved.tilt == 94.3
    assert saved.snd_peak == 1405
    assert saved.source_id == "NODE01"
    assert saved.last_hop == "NODE02"
    assert saved.ttl == 5

    # NODE-3 GW_META, RX_DUPLICATE ve RX_DROP satırları
    res_meta = service.ingest_serial_line(
        "GW_META|ID:NODE01-0065|SOURCE:NODE01|LAST_HOP:NODE02|HOPS:1|RX_COUNT:1"
    )
    assert res_meta.kind == "IGNORED"
    assert "NODE01 → NODE02 → GW-01" in res_meta.message

    res_dup = service.ingest_serial_line("RX_DUPLICATE|ID:NODE01-0065")
    assert res_dup.kind == "IGNORED"
    assert "yinelenen" in res_dup.message.lower()

    res_drop = service.ingest_serial_line("RX_DROP|INVALID_OR_UNSUPPORTED_PACKET")
    assert res_drop.kind == "IGNORED"
    assert "reddetti" in res_drop.message.lower()

    assert service.invalid_count == 0
    assert service.duplicate_count == 0
    repo.close()


def test_parse_all_node1_event_types_including_collapse():
    repo = EventRepository(":memory:")
    service = AlarmService(repo)

    for idx, (evt_in, evt_expected, sev) in enumerate(
        [
            ("COLLAPSE", "COLLAPSE", "HIGH"),
            ("QUAKE", "VIBRATION", "HIGH"),
            ("WHISTLE", "WHISTLE", "HIGH"),
            ("HEARTBEAT", "HEARTBEAT", "LOW"),
        ],
        start=1,
    ):
        line = (
            f'RX_JSON|RSSI:-60|SNR:8.2|DATA:'
            f'{{"protocol_version":1,"message_id":"NODE01-{idx:04d}","node_id":"NODE01",'
            f'"source_id":"NODE01","last_hop":"NODE02","destination":"GATEWAY",'
            f'"event_type":"{evt_in}","severity":"{sev}","ttl":4,"hop_count":1,'
            f'"acc_peak":1.75,"tilt":48.5,"snd_peak":1200}}'
        )
        res = service.ingest_serial_line(line)
        assert res.kind == "EVENT", f"{evt_in} reddedildi: {res.message}"
        assert res.event is not None
        assert res.event.event_type == evt_expected
        assert res.event.severity == sev

    assert service.invalid_count == 0
    assert service.buildings["B-01"].active_alarm is True
    repo.close()
