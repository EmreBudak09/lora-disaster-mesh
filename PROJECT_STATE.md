# PROJECT_STATE — Proje Durum Takibi

**Son Güncelleme:** 2026-12-14  
**Aktif Aşama:** Aşama 1 & Aşama 2 & **İlk Gateway Donanım (ESP32 ↔ Ra-02 SX1278 SPI) Doğrulaması TAMAMLANDI** → Sıradaki: Masaüstü canlı `lora_ok:true` bağlantısı & Eksik Donanım Temini (Aşama 3 & Aşama 5)

---

## 1. Çalışma Ortamı (Doğrulanan)

| Bileşen | Durum | Not |
|---|---|---|
| İşletim Sistemi | Windows | PowerShell ortamı |
| Arduino IDE | Kurulu (`2.3.11` — güncellendi) | ESP32 kart paketi (`%LOCALAPPDATA%\Arduino15\packages\esp32`) kurulu |
| Python | Kurulu (`3.13.7`, `3.14.5`, Anaconda `3.13.9`) | Aşama 2'de `Python 3.13.7` ile izole `.venv` oluşturulacak |
| Git | Kurulu (`2.55.0.3`) | Sürüm takibi için hazır |
| Aktif ESP32 COM Portu | **Henüz tespit edilmedi** | Şu an yalnızca Bluetooth seri portları (COM3–COM6) görünüyor |
| Önceki Proje Dosyaları | Yok | `afad_izleme.py`, `esp32_seri_test.ino`, `README_TR.txt`, `requirements.txt` çalışma alanında bulunmadı; temiz mimariyle sıfırdan başlatıldı |

---

## 2. Tamamlanan İşler

- [x] Çalışma alanı ve Windows geliştirme ortamı envanteri çıkarıldı.
- [x] Modüler proje klasör yapısı ve Aşama 0 belgeleri oluşturuldu.
- [x] **Aşama 1 TAMAMLANDI:** CP2102 (`v6.7.6.2130`) sürücüsü doğrulandı, Arduino IDE `2.3.11` GPU hatası çözüldü, `stage1_usb_serial_test.ino` `COM7`'ye yüklendi ve Seri Monitörde `4 MB Flash / 336 KB Heap / BLINK` doğrulandı.
- [x] **Aşama 2 Yazılımı Hazırlandı ve Birim Testlerinden Geçti:**
  - Python `3.13.7` `.venv` ortamı (`PySide6 6.12.1`, `pyserial 3.5`, `pytest 8.4.2`).
  - Modüler `desktop_app/` (**4 kademeli çevrimdışı harita:** 81 İl Türkiye GeoJSON → **973 Gerçek İlçe Sınır Haritası (`tr_districts.geojson`, ~1.58 MB)** → **SQLite Dinamik Mahalleler (Seçenek C)** → Enkaz Sektörü, bina/alarm kartları, aktif alarmlar, ayrıntı paneli, SQLite olay geçmişi, Canlı Seri Konsol, `QThread` seri port okuyucu).
  - 8/8 `pytest` birim testi + PySide6 görsel doğrulama geçti (`COM7 [USB]` otomatik algılandı).
- [x] **İlk Gateway Donanımı (ESP32 ↔ Ra-02 SX1278 433MHz v4.0) DOĞRULANDI:**
  - 8 kablo bağlantısı (`3V3`, `GND`, `D5/NSS`, `D18/SCK`, `D19/MISO`, `D23/MOSI`, `D14/RST`, `D26/DIO0`) fotoğrafla ve canlı testle onaylandı.
  - `stage4_lora_spi_verify.ino` çıktısı: `Reg 0x42 = 0x12`, `Reg 0x01 = 0x80` (LoRa Sleep), `HEARTBEAT` içinde `"lora_ok":true` doğrulandı.
- [x] **Aşama 5–6 Gateway Alıcı Hazırlandı (`firmware/gateway_node/gateway_node.ino`):**
  - `LoRa@0.8.0` (Sandeep Mistry) kütüphanesi kuruldu.
  - BTK 433.05–434.79 MHz SRD uyumlu `433.5 MHz / SF7 / BW125k / CR4/5 / SyncWord 0x12 / CRC ON` alıcı yazılımı hazırlandı.
  - Masaüstü uygulaması (`protocol_validator.py`) hem saf JSON Lines hem `RX_JSON|RSSI:...|SNR:...|DATA:{...}` formatını otomatik ayrıştıracak şekilde güncellendi (`9/9 pytest` geçti).

---

## 3. Doğrulanmayı Bekleyen Bilgiler (Tahmin Edilmeyecek)

1. ~~Mevcut 30 pinli ESP32 kartının üzerindeki USB-Seri dönüştürücü entegresi~~ → **DOĞRULANDI:** `Silicon Labs CP2102` (`USB\VID_10C4&PID_EA60`, veri kablosu sağlam!).
2. ~~Kart USB ile bağlandığında Windows Aygıt Yöneticisi'nde açılan COM port numarası~~ → **DOĞRULANDI:** `Silicon Labs CP210x USB to UART Bridge (COM7)` — `v6.7.6.2130` (`Status: OK`, `OPEN_OK`).
3. ~~ESP32 ve Ra-02 (`SX1278 LoRa 433MHz v4.0`) pin etiketleri~~ → **DOĞRULANDI (Fotoğrafla):** Tüm 30 ESP32 pini ve 8 Ra-02 pini `docs/PIN_CONNECTIONS.md` dosyasına işlendi.
4. **Sıradaki donanım testi:** ESP32 ↔ Ra-02 SPI çip kimliği (`0x12`) doğrulaması (`firmware/stage4_lora_spi_verify/stage4_lora_spi_verify.ino`).

---

## 4. Sıradaki Adım (Aşama 2 Canlı Doğrulama)

1. Kullanıcının `run_desktop_app.bat` (veya `.venv\Scripts\python.exe -m desktop_app.main`) ile PySide6 AFAD İzleme Uygulamasını açıp **"+ Örnek Alarm Oluştur"** butonuyla harita, bina kartları ve SQLite geçmişini test etmesi.
2. Arduino IDE'de **Seri Monitörü kapatıp**, `firmware/stage2_serial_gateway_sim/stage2_serial_gateway_sim.ino` kodunu `COM7`'ye yüklemesi.
3. Masaüstü uygulamasında **`COM7 [USB]` → `115200` → Bağlan** tıklayıp ESP32'den her 5 saniyede bir gelen canlı JSON Lines olaylarının arayüzde işlenmesini doğrulaması.
4. Aşama 2 doğrulandıktan sonra **Aşama 3 (Sensörler: MPU-6050 & MAX4466)** aşamasına geçilecek.

---

## 5. Karşılaşılan Hatalar ve Çözümler

1. **CP2102 COM Port Görünmemesi ve `Error 31` / `Var olmayan bir aygıt belirtildi` Hatası (`VID_10C4&PID_EA60`):**
   - *Neden:* Silicon Labs `CP210x Universal Windows Driver v11.6.0.420` bu ESP32'deki CP2102 çipinde port açılırken `Error 31` / `Error 55` veriyordu.
   - *Çözüm:* `v11.6.0.420` kaldırılıp resmî `CP210x Windows Drivers v6.7.6.2130` (`slabvcp.inf`, `CP210xVCPInstaller_x64.exe`) kuruldu. `COM7` `OPEN_OK! IsOpen=True` olarak doğrulandı.
2. **Arduino IDE 2.3.10 / 2.3.11 Açılıp Hemen Kapanması (`GPU process exited unexpectedly: exit_code=-1073741515`):**
   - *Neden:* Electron GPU alt süreci bu Windows/ekran kartı sürücüsü ortamında `0xC0000135` hatasıyla çöküyordu.
   - *Çözüm:* `--in-process-gpu --disable-gpu` parametreleriyle başlatıldığında sorunsuz açıldı (`scripts/open_arduino_ide.bat` eklendi).
