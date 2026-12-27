"""Bina / alarm kartları ızgarası."""

from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from desktop_app.app.config import (
    EVENT_TYPE_LABELS,
    SEVERITY_COLORS,
    SEVERITY_LABELS,
)
from desktop_app.app.models import BuildingState


class BuildingCardWidget(QFrame):
    clicked = Signal(str)
    acknowledge_requested = Signal(str)

    def __init__(self, building_id: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.building_id = building_id
        self._selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("buildingCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        self.lbl_id = QLabel(building_id)
        self.lbl_id.setStyleSheet("font-size: 14px; font-weight: 700; color: #F8FAFC;")
        self.lbl_badge = QLabel("NORMAL")
        self.lbl_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_row.addWidget(self.lbl_id)
        top_row.addStretch()
        top_row.addWidget(self.lbl_badge)
        layout.addLayout(top_row)

        self.lbl_name = QLabel("")
        self.lbl_name.setStyleSheet("font-size: 11px; color: #94A3B8;")
        layout.addWidget(self.lbl_name)

        self.lbl_event = QLabel("Durum: Olay yok")
        self.lbl_event.setStyleSheet("font-size: 12px; font-weight: 600; color: #E2E8F0;")
        layout.addWidget(self.lbl_event)

        self.lbl_metrics = QLabel("Güven: —  |  RF: —")
        self.lbl_metrics.setStyleSheet("font-size: 11px; color: #94A3B8;")
        layout.addWidget(self.lbl_metrics)

        bottom_row = QHBoxLayout()
        self.lbl_count = QLabel("Kayıt: 0")
        self.lbl_count.setStyleSheet("font-size: 11px; color: #64748B;")
        self.btn_ack = QPushButton("Onayla")
        self.btn_ack.setFixedHeight(24)
        self.btn_ack.setStyleSheet(
            "QPushButton { background: #1E293B; color: #E2E8F0; border: 1px solid #334155; "
            "border-radius: 5px; padding: 2px 8px; font-size: 11px; }"
            "QPushButton:hover { background: #334155; }"
        )
        self.btn_ack.clicked.connect(lambda: self.acknowledge_requested.emit(self.building_id))
        bottom_row.addWidget(self.lbl_count)
        bottom_row.addStretch()
        bottom_row.addWidget(self.btn_ack)
        layout.addLayout(bottom_row)

    def mousePressEvent(self, event) -> None:
        self.clicked.emit(self.building_id)
        super().mousePressEvent(event)

    def update_state(self, state: BuildingState, selected: bool) -> None:
        self._selected = selected
        bg_hex, border_hex, text_hex = SEVERITY_COLORS[state.severity]
        sev_tr = SEVERITY_LABELS.get(state.severity, state.severity)

        frame_border = "#F8FAFC" if selected else border_hex
        border_w = 2 if (selected or state.active_alarm) else 1
        card_bg = bg_hex if state.active_alarm else "#111A2E"
        self.setStyleSheet(
            f"QFrame#buildingCard {{ background-color: {card_bg}; "
            f"border: {border_w}px solid {frame_border}; border-radius: 9px; }}"
        )

        self.lbl_badge.setText(sev_tr.upper())
        self.lbl_badge.setStyleSheet(
            f"background-color: {bg_hex}; color: {text_hex}; border: 1px solid {border_hex}; "
            "border-radius: 4px; padding: 2px 7px; font-size: 10px; font-weight: 700;"
        )

        self.lbl_name.setText(f"{state.info.name} · {state.info.node_id}")
        self.lbl_count.setText(f"Toplam olay: {state.alarm_count}")
        self.btn_ack.setVisible(state.active_alarm)

        if state.last_event is not None:
            ev = state.last_event
            ev_tr = EVENT_TYPE_LABELS.get(ev.event_type, ev.event_type)
            sim_tag = " [SİMÜLE]" if ev.simulated else ""
            self.lbl_event.setText(f"{ev_tr}{sim_tag}")

            conf_txt = f"%{int(round(ev.confidence * 100))}" if ev.confidence is not None else "—"
            rssi_txt = f"{ev.rssi} dBm" if ev.rssi is not None else "—"
            snr_txt = f"{ev.snr:.1f} dB" if ev.snr is not None else "—"
            sensor_bits = []
            if ev.acc_peak is not None:
                sensor_bits.append(f"İvme: {ev.acc_peak:.2f}g")
            if ev.tilt is not None:
                sensor_bits.append(f"Eğim: {ev.tilt:.1f}°")
            if ev.snd_peak is not None:
                sensor_bits.append(f"Ses: {ev.snd_peak}")
            if sensor_bits:
                self.lbl_metrics.setText(f"{' · '.join(sensor_bits)}  |  RF: {rssi_txt}")
            else:
                self.lbl_metrics.setText(f"Alg. Güven: {conf_txt}  |  RF: {rssi_txt} / SNR {snr_txt}")
        else:
            self.lbl_event.setText("Durum: Normal (Olay yok)")
            self.lbl_metrics.setText("Alg. Güven: —  |  RF: —")


class BuildingCardsGrid(QWidget):
    building_selected = Signal(str)
    acknowledge_requested = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(10)
        self._cards: Dict[str, BuildingCardWidget] = {}

    def refresh(
        self,
        buildings: Dict[str, BuildingState],
        selected_building_id: Optional[str],
    ) -> None:
        # Eksik kartları oluştur
        for idx, (b_id, state) in enumerate(buildings.items()):
            if b_id not in self._cards:
                card = BuildingCardWidget(b_id, self)
                card.clicked.connect(self.building_selected)
                card.acknowledge_requested.connect(self.acknowledge_requested)
                self._cards[b_id] = card
                row = idx // 3
                col = idx % 3
                self._grid.addWidget(card, row, col)
            self._cards[b_id].update_state(state, selected=(b_id == selected_building_id))
