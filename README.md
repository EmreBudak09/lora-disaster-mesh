# lora-disaster-mesh

Afet Sonrası Altyapısız Arama-Kurtarma İçin Çok Sekmeli (Multi-Hop) LoRa Mesh ve Uçta Akustik Tespit Sistemi

> **Akademik ve Deneysel Prototip Uyarısı:** Bu proje bir lisans tezi kapsamında geliştirilen deneysel bir prototiptir. Gerçek AFAD altyapısına bağlı değildir ve sertifikalı bir arama-kurtarma cihazı değildir. Haritadaki bina/enkaz konumları örnek maket koordinatlarıdır.

## Sistem Mimarisi

```text
[NODE-01: Enkaz Düğümü]  --(LoRa 433.5 MHz)-->  [NODE-02: Röle Düğümü]
         |                                                |
         +-----------------(Doğrudan veya Röleli)---------+
                                  |
                                  v
                     [NODE-03 / GW-01: Gateway]
                                  |
                        USB Seri (115200 baud)
                                  v
                 [Masaüstü İzleme Uygulaması (PySide6)]
```

1. **Enkaz Düğümü (`nodes/Node1_Sensor`):** ESP32 + SX1278 (Ra-02) + MPU-6050 + MAX4466. Titreşim, eğim ve ses analizi yapar; `QUAKE`, `WHISTLE`, `RHYTHMIC_KNOCK` vb. JSON olay paketleri üretir.
2. **Röle Düğümü (`nodes/Node2_Relay`):** ESP32 + SX1278 (Ra-02). Kapsama dışındaki veya zayıf sinyalli paketleri `ttl` ve yineleme kontrolüyle Gateway'e aktarır (`hop_count`, `last_hop`).
3. **AFAD Gateway (`firmware/gateway_node` / `nodes/Node3_Gateway`):** ESP32 + SX1278 (Ra-02). Kablosuz paketleri alır, yinelenen/geçersiz paketleri ayıklar ve USB Seri üzerinden bilgisayara aktarır.
4. **Masaüstü İzleme Arayüzü (`desktop_app/`):** Python + PySide6 + pyserial + SQLite tabanlı çevrimdışı izleme merkezi *(eski `arayuz/` klasörünün yerini almıştır)*.

## Masaüstü Arayüzü Özellikleri (`desktop_app/`)

- **4 Kademeli Çevrimdışı Harita:** 81 İl Türkiye GeoJSON → 973 İlçe Sınır Haritası (`tr_districts.geojson`) → SQLite Dinamik Mahalleler → Enkaz Sektörü maket görünümü.
- **Canlı Seri Haberleşme (`QThread`):** COM port otomatik algılama, `115200` baud canlı veri okuma ve komut gönderme.
- **NODE-1 / NODE-3 Protokol Desteği:**
  - `RX_JSON|RSSI:...|SNR:...|DATA:{...}` sarmalı ve saf JSON Lines mesajlarını ayrıştırma.
  - `SYS`, `GW_META`, `RX_DUPLICATE`, `RX_DROP` tanılama satırlarını okunaklı Türkçeye çevirme.
  - `acc_peak` (ivme tepe, g), `tilt` (eğim, °), `snd_peak` (ses tepe), `source_id`, `last_hop`, `ttl`, `hop_count` alanlarını ayrıştırma ve saklama.
  - **Algoritmik güven** ile **RF sinyal kalitesini** (`RSSI` / `SNR`) ayrı metrikler olarak gösterme.
- **Kalıcı Kayıt & Simülasyon:** SQLite olay geçmişi (`afad_events.db`, depoya dahil edilmez) ve arayüzden tek tıkla **"+ Örnek Alarm Oluştur"** test modu (`simulated: true`).

## Kurulum ve Çalıştırma

### Gereksinimler
- Python `3.11+` (önerilen: `3.12` veya `3.13`)
- Windows / Linux / macOS

### 1. Sanal ortam oluşturma ve bağımlılıkları kurma

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Masaüstü uygulamasını başlatma

```powershell
python -m desktop_app.main
```
veya Windows'ta doğrudan:
```powershell
desktop_app\run_desktop_app.bat
```

### 3. Birim testlerini çalıştırma

```powershell
pytest desktop_app/tests -v
```

## Haberleşme Protokolü Özeti

### Gateway → PC Seri Çıktısı (`NODE-03`)
```text
RX_JSON|RSSI:-51|SNR:9.5|DATA:{"protocol_version":1,"message_id":"NODE01-0065","node_id":"NODE01","source_id":"NODE01","last_hop":"NODE02","destination":"GATEWAY","event_type":"QUAKE","severity":"HIGH","ttl":5,"hop_count":1,"acc_peak":2.80,"tilt":94.3,"snd_peak":1405}
```

Gateway ayrıca tanılama satırları üretebilir:
- `GW_META|ID:...|SOURCE:...|LAST_HOP:...|HOPS:...|RX_COUNT:...`
- `RX_DUPLICATE|ID:...`
- `RX_DROP|INVALID_OR_UNSUPPORTED_PACKET`

Detaylar için [docs/COMMUNICATION_PROTOCOL.md](docs/COMMUNICATION_PROTOCOL.md) dosyasına bakın.

## Proje Klasör Yapısı

```text
lora-disaster-mesh/
├── .gitignore
├── LICENSE
├── README.md
├── requirements.txt
├── desktop_app/                    # Güncel masaüstü izleme arayüzü (Python / PySide6)
│   ├── run_desktop_app.bat         # Windows tek tık başlatıcı
│   ├── app/                        # Sabitler, veri modelleri ve coğrafi veri yükleyici
│   ├── communication/              # Seri port (QThread) işçisi
│   ├── data/                       # Çevrimdışı GeoJSON/JSON harita verileri (*.db yoksayılır)
│   ├── database/                   # SQLite kayıt deposu
│   ├── services/                   # Protokol doğrulayıcı ve alarm servisi
│   ├── tests/                      # Birim testleri (pytest)
│   └── ui/                         # PySide6 arayüz bileşenleri ve haritalar
├── nodes/                          # Arduino IDE uyumlu düğüm klasörleri (ESP32 / LoRa)
│   ├── Node1_Sensor/               # Enkaz altı sensör düğümü
│   ├── Node2_Relay/                # Röle / aktarıcı düğümü
│   └── Node3_Gateway/              # AFAD Gateway düğümü
├── firmware/                       # Doğrulama ve aşama bazlı ESP32 / SX1278 yazılımları
├── telemetry_packet.h              # Ortak ikili telemetri başlık dosyası
├── hardware/                       # Bağlantı ve breadboard şemaları
├── docs/                           # Mimari, protokol, pinout ve test belgeleri
├── scripts/                        # Yardımcı betikler
├── PROJECT_STATE.md                # Güncel ilerleme durumu
├── CHANGELOG.md                    # Değişiklik günlüğü
├── PROJE_SENKRON_YOL_HARITASI.md
└── TEZ_BASLANGIC_VE_GOREV_RAPORU.md
```

## Güncel Durum

Detaylı ilerleme, donanım doğrulamaları ve sonraki adımlar için [PROJECT_STATE.md](PROJECT_STATE.md) dosyasına bakın.
