# CHANGELOG

Tüm önemli proje değişiklikleri bu dosyada tarih ve aşama bazlı olarak kaydedilir.

## [0.4.0] - 2026-12-14 (973 Gerçek İlçe Sınır Haritası & Dinamik Mahalleler — Seçenek C)

### Eklendi
- **Gerçek 973 İlçe Sınır Haritası (Çevrimdışı):** `desktop_app/data/tr_districts.geojson` (~1.58 MB, geoBoundaries TUR ADM2 kaynaklı, 81 ile coğrafi olarak eşlenmiş ve hafifletilmiş). Herhangi bir ile tıklandığında o ilin gerçek ilçe poligonları etkileşimli olarak açılır (`InteractiveDistrictMapWidget`).
- **Dinamik Mahalle / Sektör Katmanı (Seçenek C — SQLite):** `neighborhoods` SQLite tablosu ve `DistrictNeighborhoodsWidget` eklendi; her ilçede kalıcı mahalle ekleme/silme ve mahalleye tıklayarak Enkaz Sektörüne (4. kademe) inme desteği sağlandı.
- Türkçe alfabe sıralaması ve başlangıçta son SQLite olayının otomatik seçilmesi iyileştirildi. `8/8 pytest` geçti.

## [0.3.0] - 2026-12-14 (Türkiye 81 İl Haritası & ESP32 ↔ Ra-02 SPI Donanım Doğrulaması)

### Tamamlandı
- **Masaüstü Uygulaması (v2):** 3 kademeli çevrimdışı Türkiye haritası (`81 İl GeoJSON` → `İl/İlçeler` → `Enkaz Sektörü`) eklendi; `8/8 pytest` testi geçti.
- **Donanım Doğrulama (AFAD Gateway #1):** `ESP32 DevKit v1 (CP2102)` ↔ `Ai-Thinker Ra-02 (SX1278 LoRa 433MHz v4.0)` 8 pin bağlantısı kuruldu ve `stage4_lora_spi_verify.ino` ile `Reg 0x42 = 0x12`, `Reg 0x01 = 0x80`, `"lora_ok": true` olarak doğrulandı.
- Tez için renkli pin bağlantı şeması (`hardware/diagrams/esp32_ra02_pin_baglanti_semasi.png`) eklendi.

## [0.2.0] - 2026-12-14 (Aşama 1 Tamamlandı & Aşama 2 Masaüstü Uygulaması)

### Tamamlandı
- **Aşama 1:** CP2102 `v6.7.6.2130` sürücüsü, Arduino IDE `2.3.11` (`--in-process-gpu --disable-gpu`) ve `COM7` üzerinden `stage1_usb_serial_test.ino` başarıyla doğrulandı.
- **Aşama 2 (`desktop_app/`):**
  - Python `3.13.7` `.venv` ortamı (`PySide6 6.12.1`, `pyserial 3.5`, `pytest 8.4.2`).
  - Çevrimdışı vektör taktik harita (`ui/map_widget.py`), bina/alarm kartları (`ui/building_cards.py`), ana kontrol paneli (`ui/main_window.py`).
  - `QThread` tabanlı bloklamayan COM port yöneticisi (`communication/serial_worker.py`).
  - JSON Lines doğrulama + yinelenen paket engelleme + SQLite olay deposu (`services/`, `database/`).
  - 5/5 otomatik birim testi (`desktop_app/tests/test_backend.py`) ve tek tık başlatıcı (`run_desktop_app.bat`).
- `firmware/stage2_serial_gateway_sim/stage2_serial_gateway_sim.ino`: ESP32 → PC canlı JSON Lines seri test yazılımı.

## [0.1.0] - 2026-12-14 (Aşama 0 & Aşama 1 Başlangıcı)

### Eklendi
- Proje kök klasör yapısı (`docs/`, `hardware/`, `firmware/`, `desktop_app/`, `simulators/`, `scripts/`, `tests/`).
- Aşama 0 mimari, donanım envanteri, malzeme listesi (BOM), haberleşme protokolü taslağı, pin doğrulama şablonu, test planı ve mühendislik karar belgeleri.
- `PROJECT_STATE.md` proje durum takip dosyası.
- `firmware/stage1_usb_serial_test/stage1_usb_serial_test.ino`: Aşama 1 USB seri haberleşme ve dahili LED test yazılımı.
