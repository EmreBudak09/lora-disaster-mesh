"""
4 Kademeli Çevrimdışı Coğrafi Harita Bileşenleri:
  - Seviye 1: TurkeyMapWidget (81 İl GeoJSON)
  - Seviye 2: ProvinceDetailWidget + InteractiveDistrictMapWidget (973 Gerçek İlçe Sınırları!)
  - Seviye 3: DistrictNeighborhoodsWidget (Seçenek C — SQLite Dinamik Mahalleler)
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from desktop_app.app.config import EVENT_TYPE_LABELS, SEVERITY_COLORS
from desktop_app.app.geo_data import (
    TURKEY_LAT_MAX,
    TURKEY_LAT_MIN,
    TURKEY_LON_MAX,
    TURKEY_LON_MIN,
    DistrictGeo,
    ProvinceGeo,
)
from desktop_app.app.models import BuildingState


class TurkeyMapWidget(QWidget):
    """Seviye 1: 81 ili gerçek GeoJSON sınırlarıyla çevrimdışı çizen etkileşimli Türkiye haritası."""

    province_clicked = Signal(int)

    def __init__(
        self,
        provinces: Dict[int, ProvinceGeo],
        pilot_plate: int,
        pilot_district: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._provinces = provinces
        self._pilot_plate = pilot_plate
        self._pilot_district = pilot_district
        self._hovered_plate: Optional[int] = None
        self._active_severity: str = "NORMAL"
        self._active_alarm_count: int = 0
        self._active_summary: str = ""
        self._cached_paths: Dict[int, QPainterPath] = {}
        self._cached_centers: Dict[int, QPointF] = {}
        self._last_size: Tuple[int, int] = (0, 0)
        self._pulse_phase: float = 0.0

        self.setMinimumHeight(340)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._tick_pulse)
        self._pulse_timer.start(80)

    def set_pilot_location(self, plate: int, district: str) -> None:
        self._pilot_plate = plate
        self._pilot_district = district
        self.update()

    def set_pilot_alarm_state(self, active_buildings: List[BuildingState]) -> None:
        self._active_alarm_count = len(active_buildings)
        if active_buildings:
            top = active_buildings[0]
            self._active_severity = top.severity
            ev_tr = (
                EVENT_TYPE_LABELS.get(top.last_event.event_type, top.last_event.event_type)
                if top.last_event
                else "Alarm"
            )
            self._active_summary = f"{top.info.building_id}: {ev_tr}"
        else:
            self._active_severity = "NORMAL"
            self._active_summary = ""
        self.update()

    def _tick_pulse(self) -> None:
        if self._active_alarm_count > 0:
            self._pulse_phase = (self._pulse_phase + 0.14) % (2.0 * math.pi)
            self.update()

    def _get_map_rect(self) -> QRectF:
        w, h = self.width(), self.height()
        margin_x, margin_top, margin_bottom = 22, 42, 36
        avail_w = max(120.0, w - 2.0 * margin_x)
        avail_h = max(120.0, h - margin_top - margin_bottom)

        cos_lat = math.cos(math.radians(39.0))
        geo_w = (TURKEY_LON_MAX - TURKEY_LON_MIN) * cos_lat
        geo_h = TURKEY_LAT_MAX - TURKEY_LAT_MIN
        scale = min(avail_w / geo_w, avail_h / geo_h)

        draw_w = geo_w * scale
        draw_h = geo_h * scale
        left = margin_x + (avail_w - draw_w) / 2.0
        top = margin_top + (avail_h - draw_h) / 2.0
        return QRectF(left, top, draw_w, draw_h)

    def _lonlat_to_point(self, lon: float, lat: float, map_rect: QRectF) -> QPointF:
        nx = (lon - TURKEY_LON_MIN) / (TURKEY_LON_MAX - TURKEY_LON_MIN)
        ny = (TURKEY_LAT_MAX - lat) / (TURKEY_LAT_MAX - TURKEY_LAT_MIN)
        return QPointF(
            map_rect.left() + nx * map_rect.width(),
            map_rect.top() + ny * map_rect.height(),
        )

    def _rebuild_paths_if_needed(self) -> None:
        cur_size = (self.width(), self.height())
        if cur_size == self._last_size and self._cached_paths:
            return
        self._last_size = cur_size
        self._cached_paths.clear()
        self._cached_centers.clear()

        map_rect = self._get_map_rect()
        for plate, prov in self._provinces.items():
            path = QPainterPath()
            for ring in prov.rings:
                if len(ring) < 3:
                    continue
                poly = QPolygonF(
                    [self._lonlat_to_point(lon, lat, map_rect) for lon, lat in ring]
                )
                path.addPolygon(poly)
                path.closeSubpath()
            self._cached_paths[plate] = path
            self._cached_centers[plate] = self._lonlat_to_point(prov.lon, prov.lat, map_rect)

    def _hit_test(self, pos: QPointF) -> Optional[int]:
        self._rebuild_paths_if_needed()
        for plate, path in self._cached_paths.items():
            if path.contains(pos):
                return plate
        best_plate = None
        best_dist = 14.0
        for plate, center in self._cached_centers.items():
            d = math.hypot(pos.x() - center.x(), pos.y() - center.y())
            if d < best_dist:
                best_dist = d
                best_plate = plate
        return best_plate

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        hit = self._hit_test(event.position())
        if hit != self._hovered_plate:
            self._hovered_plate = hit
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hovered_plate is not None:
            self._hovered_plate = None
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_test(event.position())
            if hit is not None:
                self.province_clicked.emit(hit)
                return
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        self._rebuild_paths_if_needed()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        w, h = rect.width(), rect.height()
        painter.fillRect(rect, QColor("#0B1220"))

        painter.setPen(QPen(QColor("#132036"), 1, Qt.PenStyle.DotLine))
        for x in range(40, w, 60):
            painter.drawLine(x, 36, x, h - 30)
        for y in range(40, h - 30, 50):
            painter.drawLine(14, y, w - 14, y)

        pilot_prov = self._provinces.get(self._pilot_plate)
        pilot_label = (
            f"{pilot_prov.name} / {self._pilot_district}"
            if pilot_prov
            else f"Plaka {self._pilot_plate}"
        )
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        painter.setPen(QColor("#94A3B8"))
        painter.drawText(
            QRectF(18, 8, w - 36, 24),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"TÜRKİYE ULUSAL AFAD İZLEME HARİTASI (81 İl · 973 İlçe · Çevrimdışı) — "
            f"Pilot Gateway: {pilot_label} (433 MHz) · İncelemek için ile tıklayın",
        )

        for plate, path in self._cached_paths.items():
            is_pilot = plate == self._pilot_plate
            is_hover = plate == self._hovered_plate

            if is_pilot:
                if self._active_alarm_count > 0:
                    bg_hex, border_hex, _ = SEVERITY_COLORS[self._active_severity]
                    fill, stroke, stroke_w = QColor(bg_hex), QColor(border_hex), 2.2
                else:
                    fill, stroke, stroke_w = QColor("#123832"), QColor("#2DD4BF"), 2.0
            elif is_hover:
                fill, stroke, stroke_w = QColor("#1E3A5F"), QColor("#38BDF8"), 1.6
            else:
                fill, stroke, stroke_w = QColor("#111D33"), QColor("#263A59"), 0.9

            painter.setPen(QPen(stroke, stroke_w))
            painter.setBrush(fill)
            painter.drawPath(path)

        for plate, center in self._cached_centers.items():
            if plate == self._pilot_plate:
                continue
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#3B5278") if plate != self._hovered_plate else QColor("#38BDF8"))
            painter.drawEllipse(center, 2.2, 2.2)

        pilot_center = self._cached_centers.get(self._pilot_plate)
        if pilot_center is not None and pilot_prov is not None:
            if self._active_alarm_count > 0:
                _, border_hex, text_hex = SEVERITY_COLORS[self._active_severity]
                pulse_factor = (math.sin(self._pulse_phase) + 1.0) / 2.0
                for extra in (0.0, 10.0):
                    r = 9.0 + extra + pulse_factor * 14.0
                    c = QColor(border_hex)
                    c.setAlpha(int(180 * (1.0 - pulse_factor * 0.65)))
                    painter.setPen(QPen(c, 2.2))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(pilot_center, r, r)
                dot_color = QColor(border_hex)
                badge_text = f"{pilot_prov.name} ({self._active_alarm_count} ALARM · {self._active_summary})"
                badge_border, badge_fg = QColor(border_hex), QColor(text_hex)
            else:
                dot_color = QColor("#2DD4BF")
                badge_text = f"PİLOT: {pilot_prov.name} / {self._pilot_district} (GW-01 · 433 MHz)"
                badge_border, badge_fg = QColor("#1F8A70"), QColor("#7CE5C5")

            painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
            painter.setBrush(dot_color)
            painter.drawEllipse(pilot_center, 5.0, 5.0)

            badge_font = QFont("Segoe UI", 8, QFont.Weight.Bold)
            painter.setFont(badge_font)
            fm = painter.fontMetrics()
            bw = fm.horizontalAdvance(badge_text) + 18
            bh = 22
            bx = min(max(16.0, pilot_center.x() - bw / 2.0), w - bw - 16.0)
            by = pilot_center.y() - 34.0 if pilot_center.y() > 80 else pilot_center.y() + 16.0
            badge_rect = QRectF(bx, by, bw, bh)
            painter.setPen(QPen(badge_border, 1.3))
            painter.setBrush(QColor(11, 18, 32, 230))
            painter.drawRoundedRect(badge_rect, 6, 6)
            painter.setPen(badge_fg)
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, badge_text)

        if self._hovered_plate is not None and self._hovered_plate in self._provinces:
            hp = self._provinces[self._hovered_plate]
            is_pilot = hp.plate == self._pilot_plate
            gw_txt = (
                f"Aktif Pilot Gateway (GW-01 · {self._pilot_district} · 433 MHz)"
                if is_pilot
                else "Bağlı Fiziksel Gateway Yok (Pasif)"
            )
            hud_rect = QRectF(18, h - 86, 390, 48)
            painter.setPen(QPen(QColor("#38BDF8"), 1.2))
            painter.setBrush(QColor(15, 23, 42, 235))
            painter.drawRoundedRect(hud_rect, 8, 8)

            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            painter.setPen(QColor("#F8FAFC"))
            painter.drawText(
                QRectF(hud_rect.left() + 10, hud_rect.top() + 5, hud_rect.width() - 20, 18),
                f"{hp.plate:02d} — {hp.name} AFAD İl Müdürlüğü ({len(hp.districts)} ilçe)",
            )
            painter.setFont(QFont("Segoe UI", 8))
            painter.setPen(QColor("#7CE5C5") if is_pilot else QColor("#94A3B8"))
            painter.drawText(
                QRectF(hud_rect.left() + 10, hud_rect.top() + 24, hud_rect.width() - 20, 18),
                f"{gw_txt} · İlçe haritasını açmak için tıklayın",
            )

        legend_y = h - 22
        legend_items = [
            ("#2DD4BF", "Pilot İl (GW-01)"),
            ("#EF4444", "Alarm Gelen İl"),
            ("#3B5278", "Pasif İl (Gateway Yok)"),
            ("#38BDF8", "Üzerinde"),
        ]
        painter.setFont(QFont("Segoe UI", 8))
        fm_leg = painter.fontMetrics()
        lx = 18.0
        for color_hex, label in legend_items:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(color_hex))
            painter.drawEllipse(QPointF(lx + 5, legend_y + 5), 4.2, 4.2)
            painter.setPen(QColor("#94A3B8"))
            tw = fm_leg.horizontalAdvance(label) + 12
            painter.drawText(QRectF(lx + 14, legend_y - 3, tw, 16), label)
            lx += tw + 22


class InteractiveDistrictMapWidget(QWidget):
    """
    Seviye 2 Etkileşimli İlçe Sınır Haritası:
    Seçilen ilin içindeki TÜM gerçek ilçe sınırlarını (poligonlarını) çizer;
    fareyle üzerine gelince vurgular ve tıklayınca ilgili ilçeyi açar!
    """

    district_clicked = Signal(str)
    district_hovered = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._province: Optional[ProvinceGeo] = None
        self._pilot_district: Optional[str] = None
        self._active_severity: str = "NORMAL"
        self._active_alarm_count: int = 0
        self._hovered_district: Optional[str] = None
        self._cached_paths: Dict[str, QPainterPath] = {}
        self._cached_centers: Dict[str, QPointF] = {}
        self._cache_key: Tuple[int, int, int] = (-1, 0, 0)
        self._pulse_phase: float = 0.0

        self.setMinimumSize(360, 320)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._tick_pulse)
        self._pulse_timer.start(80)

    def set_data(
        self,
        province: ProvinceGeo,
        pilot_district_if_this_prov: Optional[str],
        active_severity: str,
        active_alarm_count: int,
    ) -> None:
        self._province = province
        self._pilot_district = pilot_district_if_this_prov
        self._active_severity = active_severity
        self._active_alarm_count = active_alarm_count
        self._hovered_district = None
        self._cache_key = (-1, 0, 0)
        self.update()

    def highlight_district(self, district_name: Optional[str]) -> None:
        if district_name != self._hovered_district:
            self._hovered_district = district_name
            self.update()

    def _tick_pulse(self) -> None:
        if self._pilot_district and self._active_alarm_count > 0:
            self._pulse_phase = (self._pulse_phase + 0.14) % (2.0 * math.pi)
            self.update()

    def _rebuild_paths(self) -> None:
        if self._province is None:
            return
        key = (self._province.plate, self.width(), self.height())
        if key == self._cache_key and self._cached_paths:
            return
        self._cache_key = key
        self._cached_paths.clear()
        self._cached_centers.clear()

        dgeos = self._province.district_geos
        if not dgeos:
            return

        # Tüm ilçe poligonlarının ortak bounding box'ı
        min_lon = min(d.bbox[0] for d in dgeos.values())
        min_lat = min(d.bbox[1] for d in dgeos.values())
        max_lon = max(d.bbox[2] for d in dgeos.values())
        max_lat = max(d.bbox[3] for d in dgeos.values())

        pad_x, pad_top, pad_bot = 22.0, 38.0, 44.0
        avail_w = max(80.0, self.width() - 2.0 * pad_x)
        avail_h = max(80.0, self.height() - pad_top - pad_bot)

        cos_lat = math.cos(math.radians((min_lat + max_lat) / 2.0))
        geo_w = max(0.02, (max_lon - min_lon) * cos_lat)
        geo_h = max(0.02, max_lat - min_lat)
        scale = min(avail_w / geo_w, avail_h / geo_h)
        draw_w = geo_w * scale
        draw_h = geo_h * scale
        left = pad_x + (avail_w - draw_w) / 2.0
        top = pad_top + (avail_h - draw_h) / 2.0

        lon_span = max(0.001, max_lon - min_lon)
        lat_span = max(0.001, max_lat - min_lat)

        def to_pt(lon: float, lat: float) -> QPointF:
            nx = (lon - min_lon) / lon_span
            ny = (max_lat - lat) / lat_span
            return QPointF(left + nx * draw_w, top + ny * draw_h)

        for dname, dgeo in dgeos.items():
            path = QPainterPath()
            for ring in dgeo.rings:
                if len(ring) < 3:
                    continue
                path.addPolygon(QPolygonF([to_pt(lon, lat) for lon, lat in ring]))
                path.closeSubpath()
            self._cached_paths[dname] = path
            self._cached_centers[dname] = to_pt(dgeo.lon, dgeo.lat)

    def _hit_test(self, pos: QPointF) -> Optional[str]:
        self._rebuild_paths()
        for dname, path in self._cached_paths.items():
            if path.contains(pos):
                return dname
        best_name = None
        best_dist = 14.0
        for dname, center in self._cached_centers.items():
            d = math.hypot(pos.x() - center.x(), pos.y() - center.y())
            if d < best_dist:
                best_dist = d
                best_name = dname
        return best_name

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        hit = self._hit_test(event.position())
        if hit != self._hovered_district:
            self._hovered_district = hit
            self.district_hovered.emit(hit or "")
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hovered_district is not None:
            self._hovered_district = None
            self.district_hovered.emit("")
            self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_test(event.position())
            if hit is not None:
                self.district_clicked.emit(hit)
                return
        super().mousePressEvent(event)

    def paintEvent(self, _event) -> None:
        self._rebuild_paths()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        w, h = rect.width(), rect.height()
        painter.fillRect(rect, QColor("#0B1220"))

        if self._province is None:
            return

        # Arka plan ızgarası
        painter.setPen(QPen(QColor("#132036"), 1, Qt.PenStyle.DotLine))
        for x in range(30, w, 50):
            painter.drawLine(x, 32, x, h - 32)
        for y in range(36, h - 32, 44):
            painter.drawLine(12, y, w - 12, y)

        # Üst başlık
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        painter.setPen(QColor("#94A3B8"))
        painter.drawText(
            QRectF(14, 8, w - 28, 22),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{self._province.name.upper()} GERÇEK İLÇE SINIR HARİTASI ({len(self._cached_paths)} ilçe) — "
            "Mahalleleri açmak için haritada ilçeye tıklayın",
        )

        # İlçe poligonlarını çiz
        for dname, path in self._cached_paths.items():
            is_pilot = dname == self._pilot_district
            is_hover = dname == self._hovered_district

            if is_pilot:
                if self._active_alarm_count > 0:
                    bg_hex, border_hex, _ = SEVERITY_COLORS[self._active_severity]
                    fill, stroke, sw = QColor(bg_hex), QColor(border_hex), 2.3
                else:
                    fill, stroke, sw = QColor("#123832"), QColor("#2DD4BF"), 2.0
            elif is_hover:
                fill, stroke, sw = QColor("#1E3A5F"), QColor("#38BDF8"), 2.0
            else:
                fill, stroke, sw = QColor("#111D33"), QColor("#2D4669"), 1.1

            painter.setPen(QPen(stroke, sw))
            painter.setBrush(fill)
            painter.drawPath(path)

        # Yeterince büyük ilçelerin adını poligon içine nazikçe yaz
        lbl_font = QFont("Segoe UI", 7.5)
        painter.setFont(lbl_font)
        for dname, path in self._cached_paths.items():
            br = path.boundingRect()
            if br.width() >= 48 and br.height() >= 22:
                center = self._cached_centers[dname]
                is_pilot = dname == self._pilot_district
                is_hover = dname == self._hovered_district
                painter.setPen(
                    QColor("#FFFFFF") if (is_pilot or is_hover) else QColor("#7D97BA")
                )
                painter.drawText(
                    QRectF(center.x() - 48, center.y() - 9, 96, 18),
                    Qt.AlignmentFlag.AlignCenter,
                    dname,
                )

        # Pilot ilçe radar halkası
        if self._pilot_district and self._pilot_district in self._cached_centers:
            pc = self._cached_centers[self._pilot_district]
            if self._active_alarm_count > 0:
                _, border_hex, _ = SEVERITY_COLORS[self._active_severity]
                pf = (math.sin(self._pulse_phase) + 1.0) / 2.0
                r = 8.0 + pf * 16.0
                c = QColor(border_hex)
                c.setAlpha(int(180 * (1.0 - pf * 0.6)))
                painter.setPen(QPen(c, 2.2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(pc, r, r)
                dot_c = QColor(border_hex)
            else:
                dot_c = QColor("#2DD4BF")
            painter.setPen(QPen(QColor("#FFFFFF"), 1.5))
            painter.setBrush(dot_c)
            painter.drawEllipse(pc, 4.5, 4.5)

        # Hover alt bilgi şeridi
        status_rect = QRectF(14, h - 32, w - 28, 24)
        painter.setPen(QPen(QColor("#1E293B"), 1))
        painter.setBrush(QColor("#0F172A"))
        painter.drawRoundedRect(status_rect, 6, 6)
        painter.setFont(QFont("Segoe UI", 8.5, QFont.Weight.DemiBold))
        if self._hovered_district:
            is_p = self._hovered_district == self._pilot_district
            st = (
                f"Seçili İlçe: {self._hovered_district} — AKTİF PİLOT GATEWAY (GW-01 · 433 MHz) · Tıklayınca mahalleler açılır"
                if is_p
                else f"Seçili İlçe: {self._hovered_district} — Pasif (Gateway Yok) · İncelemek veya Pilot yapmak için tıklayın"
            )
            painter.setPen(QColor("#7CE5C5") if is_p else QColor("#38BDF8"))
        else:
            st = f"{self._province.name} ({self._province.plate:02d}) — Fareyi ilçelerin üzerine getirin veya tıklayın"
            painter.setPen(QColor("#94A3B8"))
        painter.drawText(
            QRectF(status_rect.left() + 10, status_rect.top(), status_rect.width() - 20, status_rect.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            st,
        )


class ProvinceDetailWidget(QWidget):
    """Seviye 2: Solda etkileşimli GERÇEK İLÇE SINIR HARİTASI, sağda hızlı ilçe arama listesi."""

    district_opened = Signal(int, str)  # (plate, district_name)
    back_to_turkey_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._province: Optional[ProvinceGeo] = None
        self._pilot_plate: int = 31
        self._pilot_district: str = "Antakya"

        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(8)

        # Üst bilgi şeridi
        top_bar = QHBoxLayout()
        self.btn_back = QPushButton("← Türkiye Haritasına Dön")
        self.btn_back.clicked.connect(self.back_to_turkey_requested)
        self.lbl_title = QLabel("İl Seçilmedi")
        self.lbl_title.setStyleSheet("font-size: 14.5px; font-weight: 700; color: #F8FAFC;")
        self.lbl_gw_badge = QLabel("")
        top_bar.addWidget(self.btn_back)
        top_bar.addSpacing(8)
        top_bar.addWidget(self.lbl_title)
        top_bar.addStretch()
        top_bar.addWidget(self.lbl_gw_badge)
        root.addLayout(top_bar)

        # Ana alan: Sol etkileşimli İlçe Sınır Haritası (%67) | Sağ hızlı ilçe listesi (%33)
        body = QHBoxLayout()
        body.setSpacing(10)

        map_card = QFrame()
        map_card.setObjectName("panelCard")
        map_v = QVBoxLayout(map_card)
        map_v.setContentsMargins(6, 6, 6, 6)
        self.district_map = InteractiveDistrictMapWidget()
        self.district_map.district_clicked.connect(self._on_map_district_clicked)
        map_v.addWidget(self.district_map)
        body.addWidget(map_card, stretch=2)

        list_card = QFrame()
        list_card.setObjectName("panelCard")
        list_card.setFixedWidth(250)
        list_v = QVBoxLayout(list_card)
        list_v.setContentsMargins(10, 8, 10, 10)
        list_v.setSpacing(6)

        self.lbl_list_hdr = QLabel("İlçeler")
        self.lbl_list_hdr.setStyleSheet("font-size: 12.5px; font-weight: 700; color: #E2E8F0;")
        list_v.addWidget(self.lbl_list_hdr)

        self.input_filter = QLineEdit()
        self.input_filter.setPlaceholderText("İlçe ara...")
        self.input_filter.textChanged.connect(self._apply_filter)
        list_v.addWidget(self.input_filter)

        self.list_districts = QListWidget()
        self.list_districts.itemEntered.connect(self._on_list_hovered)
        self.list_districts.itemClicked.connect(self._on_list_clicked)
        self.list_districts.setMouseTracking(True)
        list_v.addWidget(self.list_districts)

        body.addWidget(list_card)
        root.addLayout(body, stretch=1)

    def show_province(
        self,
        province: ProvinceGeo,
        pilot_plate: int,
        pilot_district: str,
        active_buildings: List[BuildingState],
    ) -> None:
        self._province = province
        self._pilot_plate = pilot_plate
        self._pilot_district = pilot_district

        is_pilot_prov = province.plate == pilot_plate
        active_sev = active_buildings[0].severity if active_buildings else "NORMAL"
        active_cnt = len(active_buildings)

        self.lbl_title.setText(f"{province.plate:02d} — {province.name} AFAD İl Müdürlüğü")
        if is_pilot_prov:
            self.lbl_gw_badge.setText(f"PİLOT İL · GW-01 ({pilot_district} · 433 MHz)")
            self.lbl_gw_badge.setStyleSheet(
                "background: #143627; color: #6EE7B7; border: 1px solid #10B981; "
                "border-radius: 10px; padding: 3px 10px; font-weight: 700; font-size: 11px;"
            )
        else:
            self.lbl_gw_badge.setText("Bağlı Gateway Yok (Pasif)")
            self.lbl_gw_badge.setStyleSheet(
                "background: #1E293B; color: #94A3B8; border: 1px solid #334155; "
                "border-radius: 10px; padding: 3px 10px; font-weight: 600; font-size: 11px;"
            )

        self.district_map.set_data(
            province,
            pilot_district if is_pilot_prov else None,
            active_sev,
            active_cnt,
        )

        self.lbl_list_hdr.setText(f"{province.name} İlçeleri ({len(province.districts)})")
        self.input_filter.blockSignals(True)
        self.input_filter.clear()
        self.input_filter.blockSignals(False)
        self._populate_list("")

    def _populate_list(self, query: str) -> None:
        self.list_districts.clear()
        if self._province is None:
            return
        q = query.strip().lower()
        is_pilot_prov = self._province.plate == self._pilot_plate

        for dname in self._province.districts:
            if q and q not in dname.lower():
                continue
            is_p = is_pilot_prov and (dname == self._pilot_district)
            label = f"★ {dname}  [PİLOT GW-01]" if is_p else dname
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, dname)
            if is_p:
                item.setForeground(QColor("#6EE7B7"))
            self.list_districts.addItem(item)

    def _apply_filter(self, text: str) -> None:
        self._populate_list(text)

    def _on_list_hovered(self, item: QListWidgetItem) -> None:
        dname = item.data(Qt.ItemDataRole.UserRole)
        self.district_map.highlight_district(str(dname) if dname else None)

    def _on_list_clicked(self, item: QListWidgetItem) -> None:
        if self._province is None:
            return
        dname = item.data(Qt.ItemDataRole.UserRole)
        if dname:
            self.district_opened.emit(self._province.plate, str(dname))

    def _on_map_district_clicked(self, dname: str) -> None:
        if self._province is not None:
            self.district_opened.emit(self._province.plate, dname)


class DistrictSilhouetteWidget(QWidget):
    """Seçilen tek ilçenin yakınlaştırılmış gerçek sınır poligonunu çizer."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._dgeo: Optional[DistrictGeo] = None
        self._is_pilot: bool = False
        self._severity: str = "NORMAL"
        self.setMinimumSize(210, 185)

    def set_district(self, dgeo: Optional[DistrictGeo], is_pilot: bool, severity: str) -> None:
        self._dgeo = dgeo
        self._is_pilot = is_pilot
        self._severity = severity
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        painter.fillRect(rect, QColor("#0B1220"))

        if self._dgeo is None:
            return

        min_lon, min_lat, max_lon, max_lat = self._dgeo.bbox
        cos_lat = math.cos(math.radians((min_lat + max_lat) / 2.0))
        geo_w = max(0.01, (max_lon - min_lon) * cos_lat)
        geo_h = max(0.01, max_lat - min_lat)

        pad = 22.0
        avail_w = max(40.0, rect.width() - 2 * pad)
        avail_h = max(40.0, rect.height() - 2 * pad - 22)
        scale = min(avail_w / geo_w, avail_h / geo_h)
        draw_w = geo_w * scale
        draw_h = geo_h * scale
        left = pad + (avail_w - draw_w) / 2.0
        top = pad + (avail_h - draw_h) / 2.0

        path = QPainterPath()
        for ring in self._dgeo.rings:
            if len(ring) < 3:
                continue
            pts = [
                QPointF(
                    left + ((lon - min_lon) / max(0.0005, max_lon - min_lon)) * draw_w,
                    top + ((max_lat - lat) / max(0.0005, max_lat - min_lat)) * draw_h,
                )
                for lon, lat in ring
            ]
            path.addPolygon(QPolygonF(pts))
            path.closeSubpath()

        if self._is_pilot and self._severity != "NORMAL":
            bg_hex, border_hex, _ = SEVERITY_COLORS[self._severity]
            fill, stroke = QColor(bg_hex), QColor(border_hex)
        elif self._is_pilot:
            fill, stroke = QColor("#123832"), QColor("#2DD4BF")
        else:
            fill, stroke = QColor("#172845"), QColor("#38BDF8")

        painter.setPen(QPen(stroke, 2.2))
        painter.setBrush(fill)
        painter.drawPath(path)

        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.setPen(QColor("#E2E8F0"))
        painter.drawText(
            QRectF(8, rect.height() - 24, rect.width() - 16, 20),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._dgeo.name} ({self._dgeo.lat:.2f}°K, {self._dgeo.lon:.2f}°D)",
        )


class DistrictNeighborhoodsWidget(QWidget):
    """
    Seviye 3 (Seçenek C): Seçilen ilçenin yakınlaştırılmış poligonu ve
    SQLite'ta saklanan DİNAMİK MAHALLE / SEKTÖR kartları.
    """

    neighborhood_opened = Signal(int, str, str)  # (plate, district, neighborhood)
    add_neighborhood_requested = Signal(int, str, str)
    delete_neighborhood_requested = Signal(int, str, str)
    assign_pilot_requested = Signal(int, str)
    back_to_province_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._plate: int = 31
        self._province_name: str = "Hatay"
        self._district: str = "Antakya"
        self._is_pilot: bool = True

        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(8)

        top_bar = QHBoxLayout()
        self.btn_back = QPushButton("← İlçe Haritasına Dön")
        self.btn_back.clicked.connect(self.back_to_province_requested)
        self.lbl_title = QLabel("")
        self.lbl_title.setStyleSheet("font-size: 14.5px; font-weight: 700; color: #F8FAFC;")
        self.btn_make_pilot = QPushButton("Bu İlçeyi Pilot Gateway Bölgesi Yap")
        self.btn_make_pilot.setObjectName("primaryBtn")
        self.btn_make_pilot.clicked.connect(
            lambda: self.assign_pilot_requested.emit(self._plate, self._district)
        )
        top_bar.addWidget(self.btn_back)
        top_bar.addSpacing(8)
        top_bar.addWidget(self.lbl_title)
        top_bar.addStretch()
        top_bar.addWidget(self.btn_make_pilot)
        root.addLayout(top_bar)

        body = QHBoxLayout()
        body.setSpacing(10)

        # Sol: Yakınlaştırılmış ilçe silueti ve durum
        left_card = QFrame()
        left_card.setObjectName("panelCard")
        left_card.setFixedWidth(250)
        left_v = QVBoxLayout(left_card)
        left_v.setContentsMargins(10, 10, 10, 10)
        self.silhouette = DistrictSilhouetteWidget()
        left_v.addWidget(self.silhouette)
        self.lbl_meta = QLabel("")
        self.lbl_meta.setWordWrap(True)
        self.lbl_meta.setStyleSheet("font-size: 11px; color: #94A3B8;")
        left_v.addWidget(self.lbl_meta)
        left_v.addStretch()
        body.addWidget(left_card)

        # Sağ: Dinamik Mahalleler (SQLite) + Yeni Mahalle Ekleme
        right_card = QFrame()
        right_card.setObjectName("panelCard")
        right_v = QVBoxLayout(right_card)
        right_v.setContentsMargins(10, 8, 10, 10)
        right_v.setSpacing(8)

        hdr = QLabel("Dinamik Mahalle / Enkaz Sektörleri (SQLite — Seçenek C)")
        hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #F8FAFC;")
        right_v.addWidget(hdr)

        add_row = QHBoxLayout()
        self.input_new_nb = QLineEdit()
        self.input_new_nb.setPlaceholderText("Yeni mahalle adı yazın (örn: Atatürk Mahallesi)...")
        self.input_new_nb.returnPressed.connect(self._on_add_clicked)
        self.btn_add_nb = QPushButton("+ Mahalle Ekle")
        self.btn_add_nb.setObjectName("primaryBtn")
        self.btn_add_nb.clicked.connect(self._on_add_clicked)
        add_row.addWidget(self.input_new_nb)
        add_row.addWidget(self.btn_add_nb)
        right_v.addLayout(add_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._grid_container = QWidget()
        self._grid = QGridLayout(self._grid_container)
        self._grid.setContentsMargins(2, 2, 2, 2)
        self._grid.setSpacing(8)
        scroll.setWidget(self._grid_container)
        right_v.addWidget(scroll)

        body.addWidget(right_card, stretch=1)
        root.addLayout(body, stretch=1)

    def _on_add_clicked(self) -> None:
        name = self.input_new_nb.text().strip()
        if not name:
            return
        self.add_neighborhood_requested.emit(self._plate, self._district, name)
        self.input_new_nb.clear()

    def show_district(
        self,
        province: ProvinceGeo,
        district: str,
        is_pilot_district: bool,
        pilot_neighborhood: str,
        neighborhoods: List[Dict[str, str]],
        active_buildings: List[BuildingState],
    ) -> None:
        self._plate = province.plate
        self._province_name = province.name
        self._district = district
        self._is_pilot = is_pilot_district

        active_sev = active_buildings[0].severity if active_buildings else "NORMAL"
        active_cnt = len(active_buildings)

        self.lbl_title.setText(f"{province.name} / {district} — Mahalle ve Sektör Yönetimi")
        self.btn_make_pilot.setVisible(not is_pilot_district)

        dgeo = province.district_geos.get(district)
        self.silhouette.set_district(dgeo, is_pilot_district, active_sev)

        if is_pilot_district:
            self.lbl_meta.setText(
                f"<b>Durum:</b> <span style='color:#6EE7B7'>AKTİF PİLOT İLÇE</span><br>"
                f"<b>Bağlı Gateway:</b> GW-01 (433 MHz SX1278)<br>"
                f"<b>Aktif Mahalle:</b> {pilot_neighborhood}<br>"
                f"<b>Aktif Bina Alarmı:</b> {active_cnt}<br><br>"
                "<i>Bir mahalleye tıklayıp enkaz binalarına (B-01..B-05) inebilirsiniz.</i>"
            )
        else:
            self.lbl_meta.setText(
                "<b>Durum:</b> Pasif (Fiziksel Gateway Bağlı Değil)<br><br>"
                "<i>Bu ilçeye dinamik mahalle ekleyebilir veya yukarıdan "
                "'Bu İlçeyi Pilot Gateway Bölgesi Yap' diyerek bağlı ESP32/LoRa "
                "sisteminizi buraya taşıyabilirsiniz.</i>"
            )

        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cols = 2
        for idx, nb in enumerate(neighborhoods):
            nb_name = nb["name"]
            code = nb["sector_code"]
            is_active_nb = is_pilot_district and (nb_name == pilot_neighborhood)
            card = self._build_nb_card(nb_name, code, is_active_nb, active_sev, active_cnt)
            self._grid.addWidget(card, idx // cols, idx % cols)
        self._grid.setRowStretch((len(neighborhoods) + cols - 1) // cols, 1)

    def _build_nb_card(
        self,
        nb_name: str,
        sector_code: str,
        is_active_nb: bool,
        active_sev: str,
        active_cnt: int,
    ) -> QFrame:
        card = QFrame()
        card.setObjectName("nbCard")
        card.setMaximumHeight(118)
        v = QVBoxLayout(card)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(6)

        if is_active_nb and active_cnt > 0:
            bg_hex, border_hex, text_hex = SEVERITY_COLORS[active_sev]
            st_txt = f"CANLI ENKAZ ALARMI ({active_cnt} bina) · GW-01"
            st_col = text_hex
        elif is_active_nb:
            bg_hex, border_hex = "#123832", "#1F8A70"
            st_txt = "Aktif Pilot Mahalle · GW-01 (433 MHz)"
            st_col = "#7CE5C5"
        else:
            bg_hex, border_hex = "#0F172A", "#263A59"
            st_txt = "Kayıtlı Sektör (Pasif / Seçilebilir)"
            st_col = "#94A3B8"

        card.setStyleSheet(
            f"QFrame#nbCard {{ background-color: {bg_hex}; "
            f"border: {'2px' if is_active_nb else '1px'} solid {border_hex}; border-radius: 8px; }}"
            "QFrame#nbCard QLabel { background: transparent; }"
        )

        top = QHBoxLayout()
        lbl_n = QLabel(nb_name)
        lbl_n.setStyleSheet("font-size: 13px; font-weight: 700; color: #F8FAFC; background: transparent;")
        lbl_c = QLabel(sector_code)
        lbl_c.setStyleSheet("font-size: 10.5px; color: #94A3B8; font-weight: 600; background: transparent;")
        top.addWidget(lbl_n)
        top.addStretch()
        top.addWidget(lbl_c)
        v.addLayout(top)

        lbl_s = QLabel(st_txt)
        lbl_s.setStyleSheet(f"font-size: 11px; color: {st_col}; font-weight: 600; background: transparent;")
        v.addWidget(lbl_s)

        btn_row = QHBoxLayout()
        btn_open = QPushButton("Enkaz Binalarını Aç →")
        btn_open.setObjectName("primaryBtn" if is_active_nb else "")
        btn_open.setFixedHeight(26)
        btn_open.clicked.connect(
            lambda _=False, n=nb_name: self.neighborhood_opened.emit(
                self._plate, self._district, n
            )
        )
        btn_row.addWidget(btn_open)

        if not is_active_nb:
            btn_del = QPushButton("Sil")
            btn_del.setFixedHeight(26)
            btn_del.setFixedWidth(44)
            btn_del.clicked.connect(lambda _=False, n=nb_name: self._confirm_delete(n))
            btn_row.addWidget(btn_del)

        v.addLayout(btn_row)
        return card

    def _confirm_delete(self, nb_name: str) -> None:
        ans = QMessageBox.question(
            self,
            "Mahalleyi Sil",
            f"'{nb_name}' kaydı bu ilçeden silinsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.delete_neighborhood_requested.emit(self._plate, self._district, nb_name)
