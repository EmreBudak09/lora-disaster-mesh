"""SQLite tabanlı olay kayıt ve sorgulama deposu."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict, List, Optional

from desktop_app.app.models import TelemetryEvent


class EventRepository:
    """Gelen alarm ve olayları yerel SQLite veritabanında kalıcı olarak saklar."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        if str(db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT NOT NULL,
                    node_id TEXT NOT NULL,
                    building_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    rssi INTEGER,
                    snr REAL,
                    confidence REAL,
                    hop_count INTEGER NOT NULL DEFAULT 0,
                    relayed_by TEXT,
                    source_id TEXT,
                    last_hop TEXT,
                    ttl INTEGER,
                    acc_peak REAL,
                    tilt REAL,
                    snd_peak INTEGER,
                    node_uptime_ms INTEGER,
                    simulated INTEGER NOT NULL DEFAULT 0,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    raw_json TEXT NOT NULL DEFAULT ''
                )
                """
            )
            # Eski veritabanı dosyaları için eksik sütunları güvenle ekle
            existing_cols = {
                str(r["name"])
                for r in self._conn.execute("PRAGMA table_info(events)").fetchall()
            }
            for col_name, col_type in (
                ("source_id", "TEXT"),
                ("last_hop", "TEXT"),
                ("ttl", "INTEGER"),
                ("acc_peak", "REAL"),
                ("tilt", "REAL"),
                ("snd_peak", "INTEGER"),
            ):
                if col_name not in existing_cols:
                    self._conn.execute(
                        f"ALTER TABLE events ADD COLUMN {col_name} {col_type}"
                    )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp DESC)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_building ON events(building_id)"
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS neighborhoods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    province_plate INTEGER NOT NULL,
                    district_name TEXT NOT NULL,
                    name TEXT NOT NULL,
                    sector_code TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(province_plate, district_name, name)
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_nb_district ON neighborhoods(province_plate, district_name)"
            )

    def save_event(self, event: TelemetryEvent) -> int:
        with self._conn:
            cursor = self._conn.execute(
                """
                INSERT INTO events (
                    message_id, node_id, building_id, event_type, severity,
                    timestamp, rssi, snr, confidence, hop_count, relayed_by,
                    source_id, last_hop, ttl, acc_peak, tilt, snd_peak,
                    node_uptime_ms, simulated, acknowledged, raw_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.message_id,
                    event.node_id,
                    event.building_id,
                    event.event_type,
                    event.severity,
                    event.timestamp,
                    event.rssi,
                    event.snr,
                    event.confidence,
                    event.hop_count,
                    event.relayed_by,
                    event.source_id,
                    event.last_hop,
                    event.ttl,
                    event.acc_peak,
                    event.tilt,
                    event.snd_peak,
                    event.node_uptime_ms,
                    1 if event.simulated else 0,
                    1 if event.acknowledged else 0,
                    event.raw_json,
                ),
            )
            event_id = int(cursor.lastrowid)
            event.db_id = event_id
            return event_id

    def list_recent_events(self, limit: int = 200) -> List[TelemetryEvent]:
        rows = self._conn.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._row_to_event(r) for r in rows]

    def acknowledge_event(self, db_id: int) -> None:
        with self._conn:
            self._conn.execute("UPDATE events SET acknowledged = 1 WHERE id = ?", (db_id,))

    def acknowledge_building(self, building_id: str) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE events SET acknowledged = 1 WHERE building_id = ? AND acknowledged = 0",
                (building_id,),
            )

    def acknowledge_all(self) -> None:
        with self._conn:
            self._conn.execute("UPDATE events SET acknowledged = 1 WHERE acknowledged = 0")

    def clear_all_events(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM events")

    def count_events(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS cnt FROM events").fetchone()
        return int(row["cnt"]) if row else 0

    def get_summary_by_building(self) -> Dict[str, int]:
        rows = self._conn.execute(
            "SELECT building_id, COUNT(*) AS cnt FROM events GROUP BY building_id"
        ).fetchall()
        return {str(r["building_id"]): int(r["cnt"]) for r in rows}

    # --- Dinamik Mahalle / Sektör Yönetimi (Seçenek C) ---

    def list_neighborhoods(self, province_plate: int, district_name: str) -> List[Dict[str, str]]:
        rows = self._conn.execute(
            """
            SELECT name, sector_code, created_at
            FROM neighborhoods
            WHERE province_plate = ? AND district_name = ?
            ORDER BY id ASC
            """,
            (province_plate, district_name),
        ).fetchall()
        return [
            {
                "name": str(r["name"]),
                "sector_code": str(r["sector_code"]),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]

    def add_neighborhood(
        self,
        province_plate: int,
        district_name: str,
        name: str,
        sector_code: str,
        created_at: str,
    ) -> bool:
        clean_name = name.strip()
        if not clean_name:
            return False
        try:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO neighborhoods (province_plate, district_name, name, sector_code, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (province_plate, district_name, clean_name, sector_code.strip(), created_at),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def delete_neighborhood(self, province_plate: int, district_name: str, name: str) -> None:
        with self._conn:
            self._conn.execute(
                """
                DELETE FROM neighborhoods
                WHERE province_plate = ? AND district_name = ? AND name = ?
                """,
                (province_plate, district_name, name),
            )

    def close(self) -> None:
        self._conn.close()

    @staticmethod
    def _row_to_event(row: sqlite3.Row) -> TelemetryEvent:
        keys = set(row.keys())
        return TelemetryEvent(
            db_id=int(row["id"]),
            message_id=str(row["message_id"]),
            node_id=str(row["node_id"]),
            building_id=str(row["building_id"]),
            event_type=str(row["event_type"]),
            severity=str(row["severity"]),
            timestamp=str(row["timestamp"]),
            rssi=int(row["rssi"]) if row["rssi"] is not None else None,
            snr=float(row["snr"]) if row["snr"] is not None else None,
            confidence=float(row["confidence"]) if row["confidence"] is not None else None,
            hop_count=int(row["hop_count"]),
            relayed_by=str(row["relayed_by"]) if row["relayed_by"] is not None else None,
            source_id=(
                str(row["source_id"])
                if "source_id" in keys and row["source_id"] is not None
                else None
            ),
            last_hop=(
                str(row["last_hop"])
                if "last_hop" in keys and row["last_hop"] is not None
                else None
            ),
            ttl=(
                int(row["ttl"])
                if "ttl" in keys and row["ttl"] is not None
                else None
            ),
            acc_peak=(
                float(row["acc_peak"])
                if "acc_peak" in keys and row["acc_peak"] is not None
                else None
            ),
            tilt=(
                float(row["tilt"])
                if "tilt" in keys and row["tilt"] is not None
                else None
            ),
            snd_peak=(
                int(row["snd_peak"])
                if "snd_peak" in keys and row["snd_peak"] is not None
                else None
            ),
            node_uptime_ms=(
                int(row["node_uptime_ms"]) if row["node_uptime_ms"] is not None else None
            ),
            simulated=bool(row["simulated"]),
            acknowledged=bool(row["acknowledged"]),
            raw_json=str(row["raw_json"]),
        )
