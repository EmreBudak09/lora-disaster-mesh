# lora-disaster-mesh
Afet Sonrası Altyapısız Arama-Kurtarma İçin Çok Sekmeli (Multi-Hop) LoRa Mesh ve Uçta Akustik Tespit Sistemi

## Proje Klasör Yapısı (Project Structure)

```text
lora-disaster-mesh/
├── arayuz/                        # Masaüstü izleme istasyonu (Python / PyQt5)
│   ├── assets/                    # Arayüz görselleri ve logolar
│   │   ├── maku_logo.jpeg
│   │   └── maku_logo_circle.png
│   ├── core/                      # Alıcı iş parçacığı ve telemetri protokolü
│   │   ├── __init__.py
│   │   ├── receiver.py
│   │   └── telemetry_protocol.py
│   ├── models/                    # Düğüm durumu yönetimi
│   │   ├── __init__.py
│   │   └── node_manager.py
│   ├── ui/                        # Pencere, tema ve özel bileşenler
│   │   ├── widgets/
│   │   │   ├── __init__.py
│   │   │   ├── alarm_panel.py
│   │   │   ├── seismic_gauge.py
│   │   │   ├── telemetry_table.py
│   │   │   └── topology_widget.py
│   │   ├── main_window.py
│   │   └── styles.py
│   ├── main.py                    # Uygulama başlatıcı
│   ├── mock_telemetry.py          # Test amaçlı sahte telemetri üretici
│   ├── requirements.txt           # Python bağımlılıkları
│   └── telemetry_protocol.py      # Geriye dönük uyumluluk modülü
├── nodes/                         # Arduino IDE uyumlu düğüm (ESP32 / LoRa) klasörleri
│   ├── Node1_Sensor/
│   │   └── Node1_Sensor.ino       # (Eklenecek) Enkaz altı sensör düğümü
│   ├── Node2_Relay/
│   │   └── Node2_Relay.ino        # (Eklenecek) Röle / aktarıcı düğümü
│   └── Node3_Gateway/
│       └── Node3_Gateway.ino      # (Eklenecek) AFAD Gateway düğümü
├── telemetry_packet.h             # Ortak 11-baytlık ikili telemetri başlık dosyası
├── PROJE_SENKRON_YOL_HARITASI.md
├── TEZ_BASLANGIC_VE_GOREV_RAPORU.md
├── LICENSE
└── README.md
```

## Arayüzü Çalıştırma

```bash
cd arayuz
pip install -r requirements.txt
python main.py
```
