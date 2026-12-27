"""Çevrimdışı (Offline-First) vektör taktik sektör haritası bileşeni."""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget

from desktop_app.app.config import (
    EVENT_TYPE_LABELS,
    SAMPLE_INFRA_NODES,
    SEVERITY_COLORS,
)
from desktop_app.app.models import BuildingState


class TacticalMapWidget(QWidget):
    """
    İnternet gerektirmeyen vektör maket haritası.
    Binaların konumu örnek maket koordinatlarıdır (gerçek GPS/AFAD verisi değildir).
    """

    building_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._buildings: Dict[str, BuildingState] = {}
        self._selected_building_id: Optional[str] = None
        self._sector_label: str = "HATAY / ANTAKYA — ENKAZ SEKTÖRÜ (433 MHz)"
        self._hit_targets: Dict[str, Tuple[float, float, float]] = {}
        self._pulse_phase: float = 0.0

        self.setMinimumHeight(290)
        self.setMouseTracking(True)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._advance_pulse)
        self._pulse_timer.start(80)

    def set_sector_label(
        self, province_name: str, district_name: str, neighborhood_name: str = ""
    ) -> None:
        nb_part = f" / {neighborhood_name.upper()}" if neighborhood_name else ""
        self._sector_label = (
            f"{province_name.upper()} / {district_name.upper()}{nb_part} — ENKAZ SEKTÖRÜ (433 MHz)"
        )
        self.update()

    def set_buildings(self, buildings: Dict[str, BuildingState]) -> None:
        self._buildings = buildings
        self.update()

    def set_selected_building(self, building_id: Optional[str]) -> None:
        self._selected_building_id = building_id
        self.update()

    def _advance_pulse(self) -> None:
        has_active = any(b.active_alarm for b in self._buildings.values())
        if has_active:
            self._pulse_phase = (self._pulse_phase + 0.14) % (2.0 * math.pi)
            self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        for b_id, (cx, cy, radius) in self._hit_targets.items():
            if math.hypot(pos.x() - cx, pos.y() - cy) <= radius + 8:
                self._selected_building_id = b_id
                self.building_selected.emit(b_id)
                self.update()
                return
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        w, h = rect.width(), rect.height()

        # Arka plan
        painter.fillRect(rect, QColor("#0B1220"))

        # İç harita çerçevesi
        margin_x, margin_top, margin_bottom = 24, 42, 34
        map_rect = QRectF(
            margin_x,
            margin_top,
            max(100, w - 2 * margin_x),
            max(100, h - margin_top - margin_bottom),
        )
        painter.setPen(QPen(QColor("#1E293B"), 1.2))
        painter.setBrush(QColor("#0F172A"))
        painter.drawRoundedRect(map_rect, 10, 10)

        # Taktik koordinat ızgarası
        grid_pen = QPen(QColor("#172338"), 1, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        cols, rows = 8, 5
        for i in range(1, cols):
            x = map_rect.left() + (map_rect.width() * i / cols)
            painter.drawLine(QPointF(x, map_rect.top()), QPointF(x, map_rect.bottom()))
        for j in range(1, rows):
            y = map_rect.top() + (map_rect.height() * j / rows)
            painter.drawLine(QPointF(map_rect.left(), y), QPointF(map_rect.right(), y))

        # Örnek maket yolları (görsel yönlendirme için)
        road_pen = QPen(QColor("#1E3A5F"), 2.0, Qt.PenStyle.SolidLine)
        painter.setPen(road_pen)
        y_mid = map_rect.top() + map_rect.height() * 0.50
        x_mid = map_rect.left() + map_rect.width() * 0.50
        painter.drawLine(QPointF(map_rect.left() + 8, y_mid), QPointF(map_rect.right() - 8, y_mid))
        painter.drawLine(QPointF(x_mid, map_rect.top() + 8), QPointF(x_mid, map_rect.bottom() - 8))

        # Üst uyarı şeridi (örnek koordinat uyarısı)
        painter.setPen(QColor("#94A3B8"))
        title_font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.drawText(
            QRectF(margin_x, 10, w - 2 * margin_x, 24),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{self._sector_label} — Örnek Maket Koordinatları (Gerçek GPS/AFAD Verisi Değildir)",
        )

        def to_canvas(nx: float, ny: float) -> QPointF:
            return QPointF(
                map_rect.left() + map_rect.width() * nx,
                map_rect.top() + map_rect.height() * ny,
            )

        # Altyapı düğümlerinin konumları (Röle ve Gateway)
        infra_points: Dict[str, QPointF] = {}
        for infra in SAMPLE_INFRA_NODES:
            infra_points[str(infra["id"])] = to_canvas(
                float(infra["map_x"]), float(infra["map_y"])
            )

        relay_pt = infra_points.get("RELAY-01")
        gw_pt = infra_points.get("GW-01")

        # Röle -> Gateway temel kablosuz link çizgisi
        if relay_pt and gw_pt:
            painter.setPen(QPen(QColor("#334155"), 1.5, Qt.PenStyle.DashLine))
            painter.drawLine(relay_pt, gw_pt)

        # Aktif alarmlar için kablosuz rota çizgisi
        for b_state in self._buildings.values():
            if not b_state.active_alarm or not b_state.last_event:
                continue
            b_pt = to_canvas(b_state.info.map_x, b_state.info.map_y)
            ev = b_state.last_event
            _, border_hex, _ = SEVERITY_COLORS[b_state.severity]
            link_pen = QPen(QColor(border_hex), 2.0, Qt.PenStyle.DashLine)
            painter.setPen(link_pen)
            if ev.hop_count > 0 and relay_pt and gw_pt:
                painter.drawLine(b_pt, relay_pt)
                painter.drawLine(relay_pt, gw_pt)
            elif gw_pt:
                painter.drawLine(b_pt, gw_pt)

        # Altyapı düğümlerini çiz (Röle ve Gateway)
        small_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold)
        for infra in SAMPLE_INFRA_NODES:
            pt = infra_points[str(infra["id"])]
            role = str(infra["role"])
            color = QColor("#38BDF8") if role == "RELAY" else QColor("#A855F7")
            painter.setPen(QPen(color, 2.0))
            painter.setBrush(QColor("#111C33"))
            size = 12
            if role == "RELAY":
                # Baklava / kare düğüm
                painter.drawRect(QRectF(pt.x() - size, pt.y() - size, size * 2, size * 2))
            else:
                painter.drawRoundedRect(
                    QRectF(pt.x() - size - 2, pt.y() - size, (size + 2) * 2, size * 2),
                    5,
                    5,
                )
            painter.setFont(small_font)
            painter.setPen(QColor("#E2E8F0"))
            painter.drawText(
                QRectF(pt.x() - 55, pt.y() + 14, 110, 18),
                Qt.AlignmentFlag.AlignCenter,
                f"{infra['id']} ({infra['label']})",
            )

        # Bina işaretçilerini çiz
        self._hit_targets.clear()
        id_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        sub_font = QFont("Segoe UI", 8)

        for b_id, state in self._buildings.items():
            pt = to_canvas(state.info.map_x, state.info.map_y)
            bg_hex, border_hex, text_hex = SEVERITY_COLORS[state.severity]
            radius = 20.0
            self._hit_targets[b_id] = (pt.x(), pt.y(), radius)

            # Aktif alarmda radar halkası animasyonu
            if state.active_alarm:
                pulse_factor = (math.sin(self._pulse_phase) + 1.0) / 2.0
                pulse_r = radius + 6.0 + pulse_factor * 14.0
                pulse_color = QColor(border_hex)
                pulse_color.setAlpha(int(165 * (1.0 - pulse_factor * 0.7)))
                painter.setPen(QPen(pulse_color, 2.4))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(pt, pulse_r, pulse_r)

            # Seçili bina vurgusu
            if b_id == self._selected_building_id:
                painter.setPen(QPen(QColor("#F8FAFC"), 2.4))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(pt, radius + 5.0, radius + 5.0)

            # Ana bina dairesi
            painter.setPen(QPen(QColor(border_hex), 2.5))
            painter.setBrush(QColor(bg_hex))
            painter.drawEllipse(pt, radius, radius)

            # Bina kodu (B-01 vb.)
            painter.setFont(id_font)
            painter.setPen(QColor(text_hex))
            painter.drawText(
                QRectF(pt.x() - radius, pt.y() - radius, radius * 2, radius * 2),
                Qt.AlignmentFlag.AlignCenter,
                b_id,
            )

            # Alt etiket (olay veya normal)
            label = state.info.name.replace(" (Örnek Maket)", "")
            if state.active_alarm and state.last_event:
                ev_tr = EVENT_TYPE_LABELS.get(
                    state.last_event.event_type, state.last_event.event_type
                )
                label = f"{ev_tr}"
            painter.setFont(sub_font)
            painter.setPen(QColor("#CBD5E1") if not state.active_alarm else QColor(text_hex))
            painter.drawText(
                QRectF(pt.x() - 68, pt.y() + radius + 3, 136, 18),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )

        # Alt gösterge (Lejant)
        legend_y = h - 22
        legend_items = [
            ("#1F8A70", "Normal"),
            ("#F59E0B", "Orta"),
            ("#EF4444", "Yüksek"),
            ("#FF2E54", "Kritik"),
            ("#38BDF8", "Röle"),
            ("#A855F7", "Gateway"),
        ]
        painter.setFont(sub_font)
        lx = margin_x
        for color_hex, label in legend_items:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color_hex))
            painter.drawEllipse(QPointF(lx + 5, legend_y + 5), 4.5, 4.5)
            painter.setPen(QColor("#94A3B8"))
            painter.drawText(QRectF(lx + 14, legend_y - 3, 66, 16), label)
            lx += 78
