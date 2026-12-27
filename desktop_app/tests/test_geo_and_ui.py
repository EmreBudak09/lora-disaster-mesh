"""81 il / 973 ilçe sınır poligonu, dinamik mahalle (Seçenek C) ve 4 kademeli arayüz testleri."""

from __future__ import annotations

import os
from desktop_app.app.geo_data import load_turkey_geo_data, tr_title


def test_tr_title_turkish_casing():
    assert tr_title("istanbul") == "İstanbul"
    assert tr_title("izmir") == "İzmir"
    assert tr_title("ısparta") == "Isparta"
    assert tr_title("ığdır") == "Iğdır"
    assert tr_title("kahramanmaraş") == "Kahramanmaraş"
    assert tr_title("şanlıurfa") == "Şanlıurfa"


def test_load_81_provinces_and_973_district_polygons_offline():
    provinces = load_turkey_geo_data()
    assert len(provinces) == 81

    total_district_polys = sum(len(p.district_geos) for p in provinces.values())
    assert total_district_polys == 973

    assert provinces[35].name == "İzmir"
    assert len(provinces[35].district_geos) == 30
    assert "Bornova" in provinces[35].district_geos
    assert "Çeşme" in provinces[35].district_geos

    assert provinces[31].name == "Hatay"
    assert len(provinces[31].district_geos) == 15
    assert "Antakya" in provinces[31].district_geos

    assert provinces[6].name == "Ankara"
    assert len(provinces[6].district_geos) == 25
    assert "Çankaya" in provinces[6].district_geos


def test_four_level_drilldown_and_dynamic_neighborhoods_offscreen():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    from desktop_app.database.repository import EventRepository
    from desktop_app.services.alarm_service import AlarmService
    from desktop_app.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    repo = EventRepository(":memory:")
    svc = AlarmService(repo)
    win = MainWindow(svc)

    # Seviye 0: Türkiye 81 İl
    assert win.view_stack.currentIndex() == MainWindow.VIEW_TURKEY

    # Seviye 1: İzmir (35) — Gerçek 30 İlçe Sınır Haritası
    win._navigate_to_province(35)
    assert win.view_stack.currentIndex() == MainWindow.VIEW_PROVINCE
    assert "İzmir" in win.btn_crumb_province.text()
    assert win.province_detail.list_districts.count() == 30

    # Seviye 2: İzmir / Bornova — Dinamik Mahalleler (Seçenek C)
    win._navigate_to_district(35, "Bornova")
    assert win.view_stack.currentIndex() == MainWindow.VIEW_DISTRICT
    assert win.btn_crumb_district.text() == "Bornova"

    # Yeni mahalle ekleme (SQLite)
    win._on_add_neighborhood(35, "Bornova", "Erzene Mahallesi")
    nbs = [n["name"] for n in repo.list_neighborhoods(35, "Bornova")]
    assert "Erzene Mahallesi" in nbs

    # Mahalleye tıklayıp Seviye 3 (Enkaz Sektörü) açma
    win._on_neighborhood_opened(35, "Bornova", "Erzene Mahallesi")
    assert win.view_stack.currentIndex() == MainWindow.VIEW_SECTOR
    assert win._pilot_plate == 35
    assert win._pilot_district == "Bornova"
    assert win._pilot_neighborhood == "Erzene Mahallesi"
    assert "Erzene Mahallesi" in win.lbl_crumb_sector.text()

    # Örnek alarm ve silme testi
    win._on_create_sample_alarm()
    assert len(svc.get_active_buildings()) == 1

    win._on_delete_neighborhood(35, "Bornova", "Cumhuriyet Mahallesi (Örnek)")
    nbs_after = [n["name"] for n in repo.list_neighborhoods(35, "Bornova")]
    assert "Cumhuriyet Mahallesi (Örnek)" not in nbs_after

    win.close()
