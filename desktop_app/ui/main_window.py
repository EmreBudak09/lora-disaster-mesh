"""AFAD LoRa Deneysel İzleme Merkezi — Ana Pencere (4 Kademeli: Türkiye -> İl -> İlçe/Mahalle -> Enkaz)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from desktop_app.app.config import (
    APP_TITLE,
    DEFAULT_BAUD_RATE,
    DISCLAIMER_TEXT,
    EVENT_TYPE_LABELS,
    SEVERITY_COLORS,
    SEVERITY_LABELS,
    SUPPORTED_BAUD_RATES,
)
from desktop_app.app.geo_data import (
    DEFAULT_PILOT_DISTRICT,
    DEFAULT_PILOT_NEIGHBORHOOD,
    DEFAULT_PILOT_PLATE,
    load_turkey_geo_data,
)
from desktop_app.app.models import TelemetryEvent
from desktop_app.communication.serial_worker import SerialManager, scan_serial_ports
from desktop_app.services.alarm_service import AlarmService
from desktop_app.ui.building_cards import BuildingCardsGrid
from desktop_app.ui.map_widget import TacticalMapWidget
from desktop_app.ui.turkey_map_widget import (
    DistrictNeighborhoodsWidget,
    ProvinceDetailWidget,
    TurkeyMapWidget,
)


DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0B1220;
    color: #E2E8F0;
    font-family: "Segoe UI", sans-serif;
    font-size: 12px;
}
QFrame#panelCard {
    background-color: #111A2E;
    border: 1px solid #1E293B;
    border-radius: 10px;
}
QFrame#kpiCard {
    background-color: #111A2E;
    border: 1px solid #1E293B;
    border-radius: 8px;
}
QFrame#breadcrumbBar {
    background-color: #0F172A;
    border: 1px solid #1E293B;
    border-radius: 8px;
}
QComboBox, QLineEdit {
    background-color: #0F172A;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 5px 8px;
    color: #F8FAFC;
}
QComboBox:hover, QLineEdit:focus {
    border-color: #38BDF8;
}
QPushButton {
    background-color: #1E293B;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 5px 11px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #293852;
}
QPushButton#primaryBtn {
    background-color: #0284C7;
    border-color: #38BDF8;
}
QPushButton#primaryBtn:hover {
    background-color: #0369A1;
}
QPushButton#dangerBtn {
    background-color: #991B1B;
    border-color: #EF4444;
}
QPushButton#dangerBtn:hover {
    background-color: #B91C1C;
}
QPushButton#warningBtn {
    background-color: #92400E;
    border-color: #F59E0B;
}
QPushButton#warningBtn:hover {
    background-color: #B45309;
}
QPushButton#crumbBtn {
    background-color: transparent;
    border: none;
    color: #7DD3FC;
    padding: 3px 6px;
    font-weight: 600;
}
QPushButton#crumbBtn:hover {
    color: #FFFFFF;
    background-color: #1E293B;
    border-radius: 4px;
}
QListWidget, QTableWidget, QPlainTextEdit {
    background-color: #0F172A;
    border: 1px solid #1E293B;
    border-radius: 6px;
    color: #E2E8F0;
}
QHeaderView::section {
    background-color: #172338;
    color: #94A3B8;
    border: none;
    border-bottom: 1px solid #334155;
    padding: 5px 6px;
    font-weight: 600;
}
QTabWidget::pane {
    border: 1px solid #1E293B;
    border-radius: 6px;
    background-color: #111A2E;
}
QTabBar::tab {
    background-color: #0F172A;
    color: #94A3B8;
    padding: 6px 14px;
    border: 1px solid #1E293B;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 3px;
}
QTabBar::tab:selected {
    background-color: #172338;
    color: #F8FAFC;
    font-weight: 700;
}
"""


class MainWindow(QMainWindow):
    VIEW_TURKEY = 0
    VIEW_PROVINCE = 1
    VIEW_DISTRICT = 2
    VIEW_SECTOR = 3

    def __init__(self, alarm_service: AlarmService) -> None:
        super().__init__()
        self.alarm_service = alarm_service
        self.serial_manager = SerialManager(self)
        self.provinces = load_turkey_geo_data()

        self._pilot_plate: int = DEFAULT_PILOT_PLATE
        self._pilot_district: str = DEFAULT_PILOT_DISTRICT
        self._pilot_neighborhood: str = DEFAULT_PILOT_NEIGHBORHOOD

        self._viewed_plate: int = DEFAULT_PILOT_PLATE
        self._viewed_district: str = DEFAULT_PILOT_DISTRICT

        # Başlangıçta SQLite'ta kayıtlı son olay varsa ayrıntı panelini otomatik doldur
        recent = self.alarm_service.get_recent_events(limit=1)
        if recent:
            self._selected_event: Optional[TelemetryEvent] = recent[0]
            self._selected_building_id: Optional[str] = recent[0].building_id
        else:
            self._selected_event = None
            self._selected_building_id = "B-01"

        # Varsayılan pilot ilçe mahallelerini SQLite'ta hazırla
        self.alarm_service.ensure_default_neighborhoods(
            self._pilot_plate, self._pilot_district
        )

        self.setWindowTitle(APP_TITLE)
        self.resize(1400, 880)
        self.setStyleSheet(DARK_STYLESHEET)

        self._build_ui()
        self._connect_signals()
        self._refresh_ports()
        self._navigate_to_turkey()
        self._refresh_all_views()

        self._watchdog_timer = QTimer(self)
        self._watchdog_timer.timeout.connect(self._update_heartbeat_badge)
        self._watchdog_timer.start(2000)

    def _build_ui(self) -> None:
        root = QWidget(self)
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(14, 10, 14, 10)
        main_layout.setSpacing(8)

        # 1) Üst Başlık + Seri Bağlantı Barı
        header_card = QFrame()
        header_card.setObjectName("panelCard")
        header_layout = QVBoxLayout(header_card)
        header_layout.setContentsMargins(12, 8, 12, 8)
        header_layout.setSpacing(7)

        title_row = QHBoxLayout()
        title_lbl = QLabel("AFAD LoRa Ulusal İzleme Merkezi (Türkiye → İl → İlçe → Mahalle → Enkaz)")
        title_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #F8FAFC;")
        self.lbl_conn_status = QLabel("BAĞLI DEĞİL")
        self.lbl_conn_status.setStyleSheet(
            "background: #1E293B; color: #94A3B8; border: 1px solid #334155; "
            "border-radius: 11px; padding: 3px 10px; font-weight: 700; font-size: 11px;"
        )
        self.lbl_hb_status = QLabel("Heartbeat: Bekleniyor")
        self.lbl_hb_status.setStyleSheet(
            "background: #1E293B; color: #94A3B8; border: 1px solid #334155; "
            "border-radius: 11px; padding: 3px 10px; font-weight: 600; font-size: 11px;"
        )
        title_row.addWidget(title_lbl)
        title_row.addStretch()
        title_row.addWidget(self.lbl_hb_status)
        title_row.addWidget(self.lbl_conn_status)
        header_layout.addLayout(title_row)

        disclaimer_lbl = QLabel(DISCLAIMER_TEXT)
        disclaimer_lbl.setStyleSheet(
            "background: #2A1F0D; color: #FCD34D; border: 1px solid #78350F; "
            "border-radius: 5px; padding: 3px 8px; font-size: 11px;"
        )
        header_layout.addWidget(disclaimer_lbl)

        controls_row = QHBoxLayout()
        controls_row.setSpacing(8)

        controls_row.addWidget(QLabel("COM Port:"))
        self.combo_ports = QComboBox()
        self.combo_ports.setMinimumWidth(270)
        controls_row.addWidget(self.combo_ports)

        self.btn_refresh_ports = QPushButton("Yenile")
        controls_row.addWidget(self.btn_refresh_ports)

        controls_row.addWidget(QLabel("Baud:"))
        self.combo_baud = QComboBox()
        for b in SUPPORTED_BAUD_RATES:
            self.combo_baud.addItem(str(b), b)
        self.combo_baud.setCurrentText(str(DEFAULT_BAUD_RATE))
        self.combo_baud.setFixedWidth(88)
        controls_row.addWidget(self.combo_baud)

        self.btn_connect = QPushButton("Bağlan")
        self.btn_connect.setObjectName("primaryBtn")
        self.btn_connect.setFixedWidth(96)
        controls_row.addWidget(self.btn_connect)

        controls_row.addStretch()

        self.btn_sample_alarm = QPushButton("+ Örnek Alarm Oluştur")
        self.btn_sample_alarm.setObjectName("warningBtn")
        controls_row.addWidget(self.btn_sample_alarm)

        self.btn_reset_alarms = QPushButton("Aktif Alarmları Sıfırla")
        controls_row.addWidget(self.btn_reset_alarms)

        header_layout.addLayout(controls_row)
        main_layout.addWidget(header_card)

        # 2) KPI Özet Şeridi
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_active = self._make_kpi_card("Aktif Bina Alarmı", "0")
        self.kpi_total = self._make_kpi_card("Toplam Olay (SQLite)", "0")
        self.kpi_dup = self._make_kpi_card("Yinelenen / Hatalı", "0 / 0")
        self.kpi_rf = self._make_kpi_card("Son RF Sinyali (433 MHz RSSI / SNR)", "— / —")
        for card in (self.kpi_active[0], self.kpi_total[0], self.kpi_dup[0], self.kpi_rf[0]):
            kpi_row.addWidget(card)
        main_layout.addLayout(kpi_row)

        # 3) Ana Gövde
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)

        # --- SOL PANEL ---
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        # 4 Kademeli Breadcrumb Gezinme Çubuğu
        crumb_bar = QFrame()
        crumb_bar.setObjectName("breadcrumbBar")
        crumb_layout = QHBoxLayout(crumb_bar)
        crumb_layout.setContentsMargins(10, 5, 10, 5)
        crumb_layout.setSpacing(3)

        self.btn_crumb_turkey = QPushButton("Türkiye (81 İl)")
        self.btn_crumb_turkey.setObjectName("crumbBtn")
        self.lbl_sep1 = QLabel("›")
        self.lbl_sep1.setStyleSheet("color: #64748B;")
        self.btn_crumb_province = QPushButton("")
        self.btn_crumb_province.setObjectName("crumbBtn")
        self.lbl_sep2 = QLabel("›")
        self.lbl_sep2.setStyleSheet("color: #64748B;")
        self.btn_crumb_district = QPushButton("")
        self.btn_crumb_district.setObjectName("crumbBtn")
        self.lbl_sep3 = QLabel("›")
        self.lbl_sep3.setStyleSheet("color: #64748B;")
        self.lbl_crumb_sector = QLabel("")
        self.lbl_crumb_sector.setStyleSheet("color: #F8FAFC; font-weight: 700; padding: 3px 6px;")

        self.btn_jump_pilot = QPushButton("Pilot Enkaz Sektörüne Git →")
        self.btn_jump_pilot.setObjectName("primaryBtn")
        self.btn_jump_pilot.setFixedHeight(26)

        crumb_layout.addWidget(self.btn_crumb_turkey)
        crumb_layout.addWidget(self.lbl_sep1)
        crumb_layout.addWidget(self.btn_crumb_province)
        crumb_layout.addWidget(self.lbl_sep2)
        crumb_layout.addWidget(self.btn_crumb_district)
        crumb_layout.addWidget(self.lbl_sep3)
        crumb_layout.addWidget(self.lbl_crumb_sector)
        crumb_layout.addStretch()
        crumb_layout.addWidget(self.btn_jump_pilot)
        left_layout.addWidget(crumb_bar)

        # 4 Kademeli Görünüm Yığını
        self.view_stack = QStackedWidget()

        # Sayfa 0: Türkiye 81 İl Haritası
        turkey_frame = QFrame()
        turkey_frame.setObjectName("panelCard")
        turkey_v = QVBoxLayout(turkey_frame)
        turkey_v.setContentsMargins(8, 8, 8, 8)
        self.turkey_map = TurkeyMapWidget(
            self.provinces, self._pilot_plate, self._pilot_district
        )
        turkey_v.addWidget(self.turkey_map)
        self.view_stack.addWidget(turkey_frame)

        # Sayfa 1: Seçilen İl & Etkileşimli Gerçek İlçe Sınır Haritası
        self.province_detail = ProvinceDetailWidget()
        self.view_stack.addWidget(self.province_detail)

        # Sayfa 2: Seçilen İlçe & Dinamik Mahalleler (Seçenek C — SQLite)
        self.district_neighborhoods = DistrictNeighborhoodsWidget()
        self.view_stack.addWidget(self.district_neighborhoods)

        # Sayfa 3: Enkaz Sektörü (Maket Haritası + Bina Kartları)
        sector_page = QWidget()
        sector_v = QVBoxLayout(sector_page)
        sector_v.setContentsMargins(0, 0, 0, 0)
        sector_v.setSpacing(8)

        map_frame = QFrame()
        map_frame.setObjectName("panelCard")
        map_layout = QVBoxLayout(map_frame)
        map_layout.setContentsMargins(8, 8, 8, 8)
        self.map_widget = TacticalMapWidget()
        map_layout.addWidget(self.map_widget)
        sector_v.addWidget(map_frame, stretch=5)

        cards_frame = QFrame()
        cards_frame.setObjectName("panelCard")
        cards_vbox = QVBoxLayout(cards_frame)
        cards_vbox.setContentsMargins(10, 8, 10, 10)
        cards_header = QLabel("Enkaz Sektörü Bina / Düğüm Durum Kartları")
        cards_header.setStyleSheet("font-size: 13px; font-weight: 700; color: #F8FAFC;")
        cards_vbox.addWidget(cards_header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.cards_grid = BuildingCardsGrid()
        scroll.setWidget(self.cards_grid)
        cards_vbox.addWidget(scroll)
        sector_v.addWidget(cards_frame, stretch=4)

        self.view_stack.addWidget(sector_page)
        left_layout.addWidget(self.view_stack, stretch=1)

        splitter.addWidget(left_widget)

        # --- SAĞ PANEL ---
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        active_frame = QFrame()
        active_frame.setObjectName("panelCard")
        active_layout = QVBoxLayout(active_frame)
        active_layout.setContentsMargins(10, 8, 10, 10)
        active_top = QHBoxLayout()
        lbl_active = QLabel("Aktif Alarmlar (Tıklayınca Sektöre İner)")
        lbl_active.setStyleSheet("font-size: 12.5px; font-weight: 700; color: #FCA5A5;")
        self.btn_ack_selected = QPushButton("Seçili Binayı Onayla")
        self.btn_ack_selected.setFixedHeight(25)
        active_top.addWidget(lbl_active)
        active_top.addStretch()
        active_top.addWidget(self.btn_ack_selected)
        active_layout.addLayout(active_top)

        self.list_active_alarms = QListWidget()
        self.list_active_alarms.setMaximumHeight(130)
        active_layout.addWidget(self.list_active_alarms)
        right_layout.addWidget(active_frame)

        detail_frame = QFrame()
        detail_frame.setObjectName("panelCard")
        detail_layout = QVBoxLayout(detail_frame)
        detail_layout.setContentsMargins(10, 8, 10, 10)
        lbl_det_title = QLabel(
            "Seçili Olay Ayrıntıları  (Algoritmik Güven ≠ RF Sinyal Kalitesi)"
        )
        lbl_det_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #7DD3FC;")
        detail_layout.addWidget(lbl_det_title)

        self.lbl_detail_summary = QLabel("Bir bina veya olay seçin.")
        self.lbl_detail_summary.setWordWrap(True)
        self.lbl_detail_summary.setStyleSheet(
            "background: #0F172A; border: 1px solid #1E293B; border-radius: 6px; "
            "padding: 8px; color: #E2E8F0; font-size: 11.5px;"
        )
        detail_layout.addWidget(self.lbl_detail_summary)
        right_layout.addWidget(detail_frame)

        self.tabs = QTabWidget()

        history_tab = QWidget()
        history_layout = QVBoxLayout(history_tab)
        history_layout.setContentsMargins(8, 8, 8, 8)
        hist_toolbar = QHBoxLayout()
        hist_toolbar.addWidget(QLabel("SQLite Kalıcı Olay Geçmişi"))
        hist_toolbar.addStretch()
        self.btn_clear_history = QPushButton("Geçmişi Temizle")
        self.btn_clear_history.setObjectName("dangerBtn")
        self.btn_clear_history.setFixedHeight(25)
        hist_toolbar.addWidget(self.btn_clear_history)
        history_layout.addLayout(hist_toolbar)

        self.table_history = QTableWidget(0, 8)
        self.table_history.setHorizontalHeaderLabels(
            ["Zaman", "Bina", "Olay", "Önem", "Güven", "RSSI", "SNR", "Kaynak"]
        )
        self.table_history.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table_history.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table_history.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        history_layout.addWidget(self.table_history)
        self.tabs.addTab(history_tab, "Olay Geçmişi (SQLite)")

        console_tab = QWidget()
        console_layout = QVBoxLayout(console_tab)
        console_layout.setContentsMargins(8, 8, 8, 8)
        self.txt_console = QPlainTextEdit()
        self.txt_console.setReadOnly(True)
        self.txt_console.setMaximumBlockCount(400)
        console_layout.addWidget(self.txt_console)

        cmd_row = QHBoxLayout()
        self.input_serial_cmd = QLineEdit()
        self.input_serial_cmd.setPlaceholderText(
            "ESP32'ye seri komut gönder (örn: PING, STATUS, LED ON, SIM NOW)..."
        )
        self.btn_send_cmd = QPushButton("Gönder")
        cmd_row.addWidget(self.input_serial_cmd)
        cmd_row.addWidget(self.btn_send_cmd)
        console_layout.addLayout(cmd_row)
        self.tabs.addTab(console_tab, "Canlı Seri Konsol")

        right_layout.addWidget(self.tabs, stretch=1)
        splitter.addWidget(right_widget)
        splitter.setSizes([880, 500])

        main_layout.addWidget(splitter, stretch=1)

    @staticmethod
    def _make_kpi_card(title: str, value: str) -> tuple[QFrame, QLabel]:
        frame = QFrame()
        frame.setObjectName("kpiCard")
        v = QVBoxLayout(frame)
        v.setContentsMargins(12, 7, 12, 7)
        v.setSpacing(2)
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 11px; color: #94A3B8;")
        lbl_v = QLabel(value)
        lbl_v.setStyleSheet("font-size: 17px; font-weight: 700; color: #F8FAFC;")
        v.addWidget(lbl_t)
        v.addWidget(lbl_v)
        return frame, lbl_v

    def _connect_signals(self) -> None:
        self.btn_refresh_ports.clicked.connect(self._refresh_ports)
        self.btn_connect.clicked.connect(self._toggle_serial_connection)
        self.btn_sample_alarm.clicked.connect(self._on_create_sample_alarm)
        self.btn_reset_alarms.clicked.connect(self._on_reset_alarms)
        self.btn_ack_selected.clicked.connect(self._on_ack_selected_building)
        self.btn_clear_history.clicked.connect(self._on_clear_history)
        self.btn_send_cmd.clicked.connect(self._on_send_serial_command)
        self.input_serial_cmd.returnPressed.connect(self._on_send_serial_command)

        # 4 kademeli harita gezintisi
        self.btn_crumb_turkey.clicked.connect(self._navigate_to_turkey)
        self.btn_crumb_province.clicked.connect(
            lambda: self._navigate_to_province(self._viewed_plate)
        )
        self.btn_crumb_district.clicked.connect(
            lambda: self._navigate_to_district(self._viewed_plate, self._viewed_district)
        )
        self.btn_jump_pilot.clicked.connect(self._navigate_to_pilot_sector)

        self.turkey_map.province_clicked.connect(self._navigate_to_province)
        self.province_detail.back_to_turkey_requested.connect(self._navigate_to_turkey)
        self.province_detail.district_opened.connect(self._navigate_to_district)

        self.district_neighborhoods.back_to_province_requested.connect(
            lambda: self._navigate_to_province(self._viewed_plate)
        )
        self.district_neighborhoods.neighborhood_opened.connect(self._on_neighborhood_opened)
        self.district_neighborhoods.add_neighborhood_requested.connect(self._on_add_neighborhood)
        self.district_neighborhoods.delete_neighborhood_requested.connect(
            self._on_delete_neighborhood
        )
        self.district_neighborhoods.assign_pilot_requested.connect(self._on_assign_pilot_district)

        # Sektör içi etkileşimler
        self.map_widget.building_selected.connect(self._on_select_building)
        self.cards_grid.building_selected.connect(self._on_select_building)
        self.cards_grid.acknowledge_requested.connect(self._on_ack_building)
        self.list_active_alarms.itemClicked.connect(self._on_active_alarm_clicked)
        self.table_history.cellClicked.connect(self._on_history_row_clicked)

        # Seri haberleşme sinyalleri
        self.serial_manager.line_received.connect(self._on_serial_line)
        self.serial_manager.connected.connect(self._on_serial_connected)
        self.serial_manager.disconnected.connect(self._on_serial_disconnected)
        self.serial_manager.error_occurred.connect(self._on_serial_error)

    # --- 4 KADEMELİ GEZİNTİ (DRILL-DOWN) ---

    def _pilot_province_name(self) -> str:
        prov = self.provinces.get(self._pilot_plate)
        return prov.name if prov else f"İl {self._pilot_plate}"

    def _update_breadcrumbs(self) -> None:
        idx = self.view_stack.currentIndex()
        viewed_prov = self.provinces.get(self._viewed_plate)
        viewed_name = (
            f"{viewed_prov.name} ({viewed_prov.plate:02d})"
            if viewed_prov
            else f"İl {self._viewed_plate}"
        )

        self.lbl_sep1.setVisible(idx >= self.VIEW_PROVINCE)
        self.btn_crumb_province.setVisible(idx >= self.VIEW_PROVINCE)
        self.lbl_sep2.setVisible(idx >= self.VIEW_DISTRICT)
        self.btn_crumb_district.setVisible(idx >= self.VIEW_DISTRICT)
        self.lbl_sep3.setVisible(idx == self.VIEW_SECTOR)
        self.lbl_crumb_sector.setVisible(idx == self.VIEW_SECTOR)
        self.btn_jump_pilot.setVisible(idx != self.VIEW_SECTOR)

        if idx == self.VIEW_PROVINCE:
            self.btn_crumb_province.setText(viewed_name)
        elif idx == self.VIEW_DISTRICT:
            self.btn_crumb_province.setText(viewed_name)
            self.btn_crumb_district.setText(self._viewed_district)
        elif idx == self.VIEW_SECTOR:
            self.btn_crumb_province.setText(
                f"{self._pilot_province_name()} ({self._pilot_plate:02d})"
            )
            self.btn_crumb_district.setText(self._pilot_district)
            self.lbl_crumb_sector.setText(f"{self._pilot_neighborhood} (GW-01)")

    def _navigate_to_turkey(self) -> None:
        self.view_stack.setCurrentIndex(self.VIEW_TURKEY)
        self._update_breadcrumbs()
        self._refresh_geo_views()

    def _navigate_to_province(self, plate: int) -> None:
        if plate not in self.provinces:
            return
        self._viewed_plate = plate
        self.view_stack.setCurrentIndex(self.VIEW_PROVINCE)
        self._update_breadcrumbs()
        self._refresh_geo_views()

    def _navigate_to_district(self, plate: int, district: str) -> None:
        if plate not in self.provinces:
            return
        self._viewed_plate = plate
        self._viewed_district = district
        self.alarm_service.ensure_default_neighborhoods(plate, district)
        self.view_stack.setCurrentIndex(self.VIEW_DISTRICT)
        self._update_breadcrumbs()
        self._refresh_geo_views()

    def _navigate_to_pilot_sector(self) -> None:
        self._viewed_plate = self._pilot_plate
        self._viewed_district = self._pilot_district
        self.map_widget.set_sector_label(
            self._pilot_province_name(), self._pilot_district, self._pilot_neighborhood
        )
        self.view_stack.setCurrentIndex(self.VIEW_SECTOR)
        self._update_breadcrumbs()
        self._refresh_map_and_cards()

    def _on_neighborhood_opened(self, plate: int, district: str, neighborhood: str) -> None:
        # Seçilen mahalleyi aktif pilot mahalle olarak ata (eğer farklı il/ilçedeyse onu da pilot yap)
        self._pilot_plate = plate
        self._pilot_district = district
        self._pilot_neighborhood = neighborhood
        self.turkey_map.set_pilot_location(plate, district)
        self._log_console(
            f"SEKTÖR AÇILDI -> {self._pilot_province_name()} / {district} / {neighborhood} (GW-01)"
        )
        self._navigate_to_pilot_sector()
        self._refresh_all_views()

    def _on_assign_pilot_district(self, plate: int, district: str) -> None:
        nbs = self.alarm_service.ensure_default_neighborhoods(plate, district)
        self._pilot_plate = plate
        self._pilot_district = district
        self._pilot_neighborhood = nbs[0]["name"] if nbs else f"{district} Merkez Mahallesi"
        self.turkey_map.set_pilot_location(plate, district)
        self._log_console(
            f"PİLOT BÖLGE DEĞİŞTİRİLDİ -> {self._pilot_province_name()} / {district} ({self._pilot_neighborhood})"
        )
        self._refresh_all_views()

    def _on_add_neighborhood(self, plate: int, district: str, name: str) -> None:
        added = self.alarm_service.add_neighborhood(plate, district, name)
        if added:
            self._log_console(f"MAHALLE EKLENDİ (SQLite): {district} / {name}")
            self._refresh_geo_views()
        else:
            QMessageBox.information(
                self, "Zaten Kayıtlı", f"'{name}' bu ilçede zaten kayıtlı."
            )

    def _on_delete_neighborhood(self, plate: int, district: str, name: str) -> None:
        self.alarm_service.delete_neighborhood(plate, district, name)
        self._log_console(f"MAHALLE SİLİNDİ (SQLite): {district} / {name}")
        self._refresh_geo_views()

    # --- SERİ PORT VE OLAY İŞLEME ---

    def _log_console(self, text: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        self.txt_console.appendPlainText(f"[{ts}] {text}")

    def _refresh_ports(self) -> None:
        current = self.combo_ports.currentData()
        self.combo_ports.clear()
        ports = scan_serial_ports()
        if not ports:
            self.combo_ports.addItem("COM port bulunamadı", None)
            return
        for desc in ports:
            self.combo_ports.addItem(desc.label(), desc.device)
        if current:
            idx = self.combo_ports.findData(current)
            if idx >= 0:
                self.combo_ports.setCurrentIndex(idx)

    def _toggle_serial_connection(self) -> None:
        if self.serial_manager.is_connected:
            self.serial_manager.disconnect_port()
            self._log_console("Seri bağlantı kullanıcı tarafından kapatıldı.")
            return

        port_name = self.combo_ports.currentData()
        if not port_name:
            QMessageBox.warning(self, "Port Seçilmedi", "Lütfen geçerli bir COM portu seçin.")
            return
        baud = int(self.combo_baud.currentData() or DEFAULT_BAUD_RATE)
        self._log_console(f"{port_name} ({baud} baud) bağlantısı başlatılıyor...")
        self.serial_manager.connect_port(str(port_name), baud)

    def _on_serial_connected(self, port_name: str, baud_rate: int) -> None:
        self.btn_connect.setText("Bağlantıyı Kes")
        self.btn_connect.setObjectName("dangerBtn")
        self.btn_connect.style().unpolish(self.btn_connect)
        self.btn_connect.style().polish(self.btn_connect)
        self.combo_ports.setEnabled(False)
        self.combo_baud.setEnabled(False)

        self.lbl_conn_status.setText(f"BAĞLI: {port_name} ({baud_rate})")
        self.lbl_conn_status.setStyleSheet(
            "background: #143627; color: #6EE7B7; border: 1px solid #10B981; "
            "border-radius: 11px; padding: 3px 10px; font-weight: 700; font-size: 11px;"
        )
        self._log_console(f"BAĞLANDI -> {port_name} @ {baud_rate} baud")

    def _on_serial_disconnected(self) -> None:
        self.btn_connect.setText("Bağlan")
        self.btn_connect.setObjectName("primaryBtn")
        self.btn_connect.style().unpolish(self.btn_connect)
        self.btn_connect.style().polish(self.btn_connect)
        self.combo_ports.setEnabled(True)
        self.combo_baud.setEnabled(True)

        self.lbl_conn_status.setText("BAĞLI DEĞİL")
        self.lbl_conn_status.setStyleSheet(
            "background: #1E293B; color: #94A3B8; border: 1px solid #334155; "
            "border-radius: 11px; padding: 3px 10px; font-weight: 700; font-size: 11px;"
        )
        self._update_heartbeat_badge()

    def _on_serial_error(self, message: str) -> None:
        self._log_console(f"HATA: {message}")
        QMessageBox.warning(self, "Seri Bağlantı Hatası", message)

    def _on_serial_line(self, raw_line: str) -> None:
        result = self.alarm_service.ingest_serial_line(raw_line)
        if result.kind == "EVENT" and result.event is not None:
            self._log_console(f"OLAY ALINDI: {result.message}")
            self._selected_building_id = result.event.building_id
            self._selected_event = result.event
            self._refresh_all_views()
        elif result.kind == "HEARTBEAT":
            self._log_console(f"HEARTBEAT: {raw_line}")
            self._update_heartbeat_badge()
        elif result.kind == "DUPLICATE":
            self._log_console(f"YİNELENEN: {result.message}")
            self._refresh_kpis()
        elif result.kind == "INVALID":
            self._log_console(f"GEÇERSİZ PAKET: {result.message} | Ham: {raw_line}")
            self._refresh_kpis()
        else:
            if result.message and result.message != "JSON olmayan metin/log satırı":
                self._log_console(result.message)
            else:
                self._log_console(f"SERİ: {raw_line}")

    def _on_send_serial_command(self) -> None:
        cmd = self.input_serial_cmd.text().strip()
        if not cmd:
            return
        if not self.serial_manager.is_connected:
            self._log_console("UYARI: Komut göndermek için önce bir COM portuna bağlanın.")
            return
        self.serial_manager.send_command(cmd)
        self._log_console(f"GÖNDERİLDİ -> {cmd}")
        self.input_serial_cmd.clear()

    def _on_create_sample_alarm(self) -> None:
        res = self.alarm_service.create_sample_alarm()
        if res.event is not None:
            self._selected_building_id = res.event.building_id
            self._selected_event = res.event
            self._log_console(f"ÖRNEK ALARM (SİMÜLE): {res.message}")
            self._refresh_all_views()

    def _on_reset_alarms(self) -> None:
        self.alarm_service.reset_all_active_alarms()
        self._log_console("Tüm aktif bina alarmları onaylanıp sıfırlandı.")
        self._refresh_all_views()

    def _on_ack_building(self, building_id: str) -> None:
        self.alarm_service.acknowledge_building(building_id)
        self._log_console(f"{building_id} alarmı onaylandı.")
        self._refresh_all_views()

    def _on_ack_selected_building(self) -> None:
        if self._selected_building_id:
            self._on_ack_building(self._selected_building_id)

    def _on_clear_history(self) -> None:
        reply = QMessageBox.question(
            self,
            "Olay Geçmişini Temizle",
            "SQLite veritabanındaki tüm kayıtlı olaylar silinsin mi?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.alarm_service.clear_history()
            self._selected_event = None
            self._log_console("Olay geçmişi (SQLite) temizlendi.")
            self._refresh_all_views()

    def _on_select_building(self, building_id: str) -> None:
        self._selected_building_id = building_id
        state = self.alarm_service.buildings.get(building_id)
        self._selected_event = state.last_event if state else None
        self._refresh_all_views()

    def _on_active_alarm_clicked(self, item: QListWidgetItem) -> None:
        b_id = item.data(Qt.ItemDataRole.UserRole)
        if b_id:
            self._selected_building_id = str(b_id)
            state = self.alarm_service.buildings.get(self._selected_building_id)
            self._selected_event = state.last_event if state else None
            self._navigate_to_pilot_sector()
            self._refresh_all_views()

    def _on_history_row_clicked(self, row: int, _col: int) -> None:
        events = self.alarm_service.get_recent_events(limit=200)
        if 0 <= row < len(events):
            ev = events[row]
            self._selected_building_id = ev.building_id
            self._selected_event = ev
            self._refresh_map_and_cards()
            self._refresh_detail_panel()

    def _update_heartbeat_badge(self) -> None:
        hb = self.alarm_service.last_heartbeat
        if self.serial_manager.is_connected and self.alarm_service.is_heartbeat_fresh():
            if self.alarm_service.live_lora_rx_count > 0:
                rssi_s = (
                    f"{self.alarm_service.last_lora_rssi} dBm"
                    if self.alarm_service.last_lora_rssi is not None
                    else "—"
                )
                self.lbl_hb_status.setText(
                    f"LoRa CANLI (433.5 MHz · RX: {self.alarm_service.live_lora_rx_count} · {rssi_s})"
                )
            elif hb:
                extra = f"Aşama {hb.stage}" if hb.stage is not None else hb.gateway_id
                self.lbl_hb_status.setText(f"Heartbeat: CANLI ({extra}, {hb.uptime_ms // 1000}s)")
            else:
                self.lbl_hb_status.setText("LoRa CANLI (433.5 MHz)")
            self.lbl_hb_status.setStyleSheet(
                "background: #143627; color: #6EE7B7; border: 1px solid #10B981; "
                "border-radius: 11px; padding: 3px 10px; font-weight: 700; font-size: 11px;"
            )
        elif self.serial_manager.is_connected:
            self.lbl_hb_status.setText("Heartbeat: Bekleniyor / Gecikti")
            self.lbl_hb_status.setStyleSheet(
                "background: #3B2F13; color: #FDE68A; border: 1px solid #F59E0B; "
                "border-radius: 11px; padding: 3px 10px; font-weight: 600; font-size: 11px;"
            )
        else:
            self.lbl_hb_status.setText("Heartbeat: Bağlı Değil")
            self.lbl_hb_status.setStyleSheet(
                "background: #1E293B; color: #94A3B8; border: 1px solid #334155; "
                "border-radius: 11px; padding: 3px 10px; font-weight: 600; font-size: 11px;"
            )

    def _refresh_all_views(self) -> None:
        self._refresh_kpis()
        self._refresh_geo_views()
        self._refresh_map_and_cards()
        self._refresh_active_alarms_list()
        self._refresh_detail_panel()
        self._refresh_history_table()
        self._update_heartbeat_badge()

    def _refresh_geo_views(self) -> None:
        active = self.alarm_service.get_active_buildings()
        self.turkey_map.set_pilot_alarm_state(active)
        idx = self.view_stack.currentIndex()
        prov = self.provinces.get(self._viewed_plate)
        if prov is None:
            return
        if idx == self.VIEW_PROVINCE:
            self.province_detail.show_province(
                prov, self._pilot_plate, self._pilot_district, active
            )
        elif idx == self.VIEW_DISTRICT:
            nbs = self.alarm_service.ensure_default_neighborhoods(
                prov.plate, self._viewed_district
            )
            is_pilot_dist = (
                prov.plate == self._pilot_plate
                and self._viewed_district == self._pilot_district
            )
            self.district_neighborhoods.show_district(
                prov,
                self._viewed_district,
                is_pilot_dist,
                self._pilot_neighborhood,
                nbs,
                active,
            )

    def _refresh_kpis(self) -> None:
        active_cnt = len(self.alarm_service.get_active_buildings())
        self.kpi_active[1].setText(str(active_cnt))
        self.kpi_active[1].setStyleSheet(
            f"font-size: 17px; font-weight: 700; color: {'#F87171' if active_cnt > 0 else '#6EE7B7'};"
        )
        self.kpi_total[1].setText(str(self.alarm_service.total_events_received))
        self.kpi_dup[1].setText(
            f"{self.alarm_service.duplicate_count} / {self.alarm_service.invalid_count}"
        )

        recent = self.alarm_service.get_recent_events(limit=1)
        if recent and (recent[0].rssi is not None or recent[0].snr is not None):
            r_val = recent[0].rssi
            r_txt = f"{r_val} dBm" if r_val is not None else "—"
            s_txt = f"{recent[0].snr:.1f} dB" if recent[0].snr is not None else "—"
            self.kpi_rf[1].setText(f"{r_txt} / {s_txt}")
            if r_val is not None:
                rf_col = "#6EE7B7" if r_val >= -75 else ("#FDE68A" if r_val >= -95 else "#FCA5A5")
                self.kpi_rf[1].setStyleSheet(f"font-size: 17px; font-weight: 700; color: {rf_col};")
        else:
            self.kpi_rf[1].setText("— / —")
            self.kpi_rf[1].setStyleSheet("font-size: 17px; font-weight: 700; color: #F8FAFC;")

    def _refresh_map_and_cards(self) -> None:
        self.map_widget.set_sector_label(
            self._pilot_province_name(), self._pilot_district, self._pilot_neighborhood
        )
        self.map_widget.set_buildings(self.alarm_service.buildings)
        self.map_widget.set_selected_building(self._selected_building_id)
        self.cards_grid.refresh(self.alarm_service.buildings, self._selected_building_id)

    def _refresh_active_alarms_list(self) -> None:
        self.list_active_alarms.clear()
        active_list = self.alarm_service.get_active_buildings()
        if not active_list:
            placeholder = QListWidgetItem(
                f"Aktif alarm yok — {self._pilot_province_name()}/{self._pilot_district} normal."
            )
            placeholder.setForeground(QColor("#64748B"))
            self.list_active_alarms.addItem(placeholder)
            return

        for state in active_list:
            ev = state.last_event
            ev_tr = EVENT_TYPE_LABELS.get(ev.event_type, ev.event_type) if ev else "—"
            sev_tr = SEVERITY_LABELS.get(state.severity, state.severity)
            sim = " [SİMÜLE]" if (ev and ev.simulated) else ""
            time_part = ev.timestamp.split("T")[-1] if ev else ""
            item = QListWidgetItem(
                f"[{sev_tr.upper()}] {self._pilot_province_name()}/{state.info.building_id} "
                f"— {ev_tr}{sim} ({time_part})"
            )
            item.setData(Qt.ItemDataRole.UserRole, state.info.building_id)
            _, _, text_hex = SEVERITY_COLORS[state.severity]
            item.setForeground(QColor(text_hex))
            self.list_active_alarms.addItem(item)

    def _refresh_detail_panel(self) -> None:
        ev = self._selected_event
        b_id = self._selected_building_id
        state = self.alarm_service.buildings.get(b_id) if b_id else None

        if ev is None:
            if state is not None:
                self.lbl_detail_summary.setText(
                    f"<b>{self._pilot_province_name()} / {self._pilot_district} / "
                    f"{self._pilot_neighborhood} — {state.info.building_id}</b><br>"
                    f"Düğüm: <code>{state.info.node_id}</code> | Durum: <b>Normal</b> | "
                    f"Frekans: <b>433 MHz (SX1278)</b><br>"
                    "Henüz bu binadan kayıtlı olay alınmadı."
                )
            else:
                self.lbl_detail_summary.setText("Bir bina veya olay seçin.")
            return

        ev_tr = EVENT_TYPE_LABELS.get(ev.event_type, ev.event_type)
        sev_tr = SEVERITY_LABELS.get(ev.severity, ev.severity)
        conf_txt = f"%{ev.confidence * 100:.1f}" if ev.confidence is not None else "Belirtilmedi"
        rssi_txt = f"{ev.rssi} dBm" if ev.rssi is not None else "—"
        snr_txt = f"{ev.snr:.1f} dB" if ev.snr is not None else "—"
        src_node = ev.source_id or ev.node_id
        relay_node = ev.relayed_by or ev.last_hop or "RELAY"
        route_txt = (
            f"Röle Üzerinden ({src_node} → {relay_node} → GW-01, {ev.hop_count} hop)"
            if ev.hop_count > 0
            else f"Doğrudan ({src_node} → GW-01, 0 hop)"
        )
        sensor_items = []
        if ev.acc_peak is not None:
            sensor_items.append(f"İvme Tepe = <b>{ev.acc_peak:.2f} g</b>")
        if ev.tilt is not None:
            sensor_items.append(f"Eğim = <b>{ev.tilt:.1f}°</b>")
        if ev.snd_peak is not None:
            sensor_items.append(f"Ses Tepe = <b>{ev.snd_peak}</b>")
        if ev.ttl is not None:
            sensor_items.append(f"TTL = {ev.ttl}")
        sensor_line = (
            f"<b>Sensör Verileri:</b> {' | '.join(sensor_items)}<br>"
            if sensor_items
            else ""
        )
        src_txt = (
            "<span style='color:#FBBF24'><b>SİMÜLE TEST VERİSİ</b></span>"
            if ev.simulated
            else "<span style='color:#34D399'><b>GERÇEK LoRa (433.5 MHz)</b></span>"
        )

        self.lbl_detail_summary.setText(
            f"<b>Bölge:</b> {self._pilot_province_name()} / {self._pilot_district} / "
            f"{self._pilot_neighborhood}<br>"
            f"<b>Bina:</b> {ev.building_id} | <b>Düğüm:</b> {ev.node_id} | "
            f"<b>Mesaj ID:</b> <code>{ev.message_id}</code><br>"
            f"<b>Zaman (PC):</b> {ev.timestamp} | <b>Kaynak:</b> {src_txt}<br>"
            f"<b>Algoritmik Tespit:</b> {ev_tr} | <b>Önem:</b> {sev_tr} | "
            f"<b>Algoritmik Güven:</b> {conf_txt}<br>"
            f"{sensor_line}"
            f"<b>RF Sinyal Kalitesi (433 MHz, Ayrı Metrik):</b> RSSI = {rssi_txt}, SNR = {snr_txt} | "
            f"<b>Rota:</b> {route_txt}"
        )

    def _refresh_history_table(self) -> None:
        events = self.alarm_service.get_recent_events(limit=200)
        self.table_history.setRowCount(len(events))
        for row_idx, ev in enumerate(events):
            ev_tr = EVENT_TYPE_LABELS.get(ev.event_type, ev.event_type)
            sev_tr = SEVERITY_LABELS.get(ev.severity, ev.severity)
            conf_txt = f"%{int(round(ev.confidence * 100))}" if ev.confidence is not None else "—"
            rssi_txt = f"{ev.rssi}" if ev.rssi is not None else "—"
            snr_txt = f"{ev.snr:.1f}" if ev.snr is not None else "—"
            src_txt = "SİMÜLE" if ev.simulated else "LoRa"
            ts_short = ev.timestamp.replace("T", " ")

            values = [
                ts_short,
                ev.building_id,
                ev_tr,
                sev_tr,
                conf_txt,
                rssi_txt,
                snr_txt,
                src_txt,
            ]
            for col_idx, val in enumerate(values):
                item = QTableWidgetItem(val)
                if col_idx == 3:
                    _, _, text_hex = SEVERITY_COLORS.get(ev.severity, ("", "", "#E2E8F0"))
                    item.setForeground(QColor(text_hex))
                self.table_history.setItem(row_idx, col_idx, item)

    def closeEvent(self, event) -> None:
        self.serial_manager.disconnect_port()
        self.alarm_service.repository.close()
        super().closeEvent(event)
