# Pin Bağlantı Referansı (PIN_CONNECTIONS)

**Durum:** Aşama 1 Öncesi Taslak — **Henüz Doğrulanmamıştır!**

> **Kural:** Kartın gerçek pin etiketleri ve sürümü kullanıcı tarafından doğrulanmadan kesin donanım bağlantısı yapılmayacaktır. Her bileşenin bağlantısı ilgili aşamada (Aşama 3, 4 ve 5) tek tek doğrulanarak bu tabloya "DOĞRULANDI" etiketiyle işlenecektir.

---

## 1. Mevcut ESP32 Kartı Bilgisi (Aşama 1'de Doldurulacak)

| Özellik | Değer | Durum |
|---|---|---|
| Kart Tipi | 30 Pinli ESP32 DevKit Geliştirme Kartı (Micro-USB) | Doğrulandı |
| USB-Seri Çipi | `Silicon Labs CP2102` (`USB\VID_10C4&PID_EA60`) | **DOĞRULANDI** |
| Windows COM Portu | **`COM7`** (`Silicon Labs CP210x USB to UART Bridge`) | **DOĞRULANDI** |
| Dahili LED Pini | *Genellikle GPIO 2 — test edilecek* | Doğrulanacak |

---

## 2. Planlanan Arayüz Ayrımı (Ön Mimari Rezervasyonu — Kesin Değil)

ESP32'de bazı pinler özel kısıtlara sahiptir (ör. GPIO 6–11 dahili Flash'a bağlıdır ve **asla kullanılmaz**; GPIO 34–39 yalnızca giriştir (input-only) ve ADC1 kanalı olarak mikrofon için idealdir; ADC2 kanalları Wi-Fi/bazı durumlarla çakışabildiği için analog sensörlerde **ADC1** tercih edilir).

| Alt Sistem | Arayüz | Doğrulanmış ESP32 Pinleri (30-pin DevKit v1 CP2102) | Durum |
|---|---|---|---|
| **RA-02 SX1278 v4.0 (LoRa 433 MHz)** | **VSPI** | `3V3 → 3V3` (Sol 1), `GND → GND` (Sol 2), `NSS → D5` (Sol 8), `SCK → D18` (Sol 9), `MISO → D19` (Sol 10), `MOSI → D23` (Sol 15), `RST → D14` (Sağ 5), `DIO0 → D26` (Sağ 7) | **DOĞRULANDI (Reg 0x42 = 0x12, Reg 0x01 = 0x80 — GEÇTİ!)** |
| **Harici Kırmızı Durum LED'i** | **Dijital Çıkış** | `D27 → 330 Ω direnç → LED Uzun Bacak (+)` \| `LED Kısa Bacak (-) → Mavi (-) Ray → ESP32 GND` | Test Aşamasında |
| MPU-6050 (IMU) | I2C | `SDA = D21`, `SCL = D22`, `VCC = 3V3`, `GND = GND` | Rezerve (Aşama 3) |
| MAX4466 (Mikrofon) | Analog (ADC1) | `OUT = D34` (veya `D35`), `VCC = 3V3`, `GND = GND` | Rezerve (Aşama 3) |
| Titreşim Motoru Sürücüsü | Dijital Çıkış (Transistör/MOSFET üzerinden) | `CTRL = D25` veya `D27` (doğrudan motor değil!) | Rezerve (Aşama 4) |

### Fotoğrafla Doğrulanmış `SX1278 LoRa 433MHz v4.0` (2×4 Pin) Yerleşimi
*(Mavi kartın arkasına bakarken, 8 iğne ÜSTTE, `SX1278 LoRa 433MHz v4.0` yazısı SAĞDA iken):*
- **Üst Sıra (dış kenara yakın 4 iğne, soldan sağa):** `GND` | `RST` | `SCK` | `MISO`
- **Alt Sıra (yazı kutucuklarına yakın 4 iğne, soldan sağa):** `3V3` | `NSS` | `MOSI` | `DIO0`
