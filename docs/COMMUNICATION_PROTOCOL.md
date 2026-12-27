# Haberleşme Protokolü Taslağı (COMMUNICATION_PROTOCOL)

**Durum:** Taslak v0.1 (Aşama 5 ve Aşama 6'da donanım testleriyle kesinleştirilecektir.)

---

## 1. İki Katmanlı Protokol Yaklaşımı

Sistemde iki farklı haberleşme hattı vardır:
1. **Kablosuz LoRa Hattı (Enkaz → Röle → Gateway):** Düşük bant genişliğine uygun, kısa ve CRC/checksum korumalı paket yapısı.
2. **USB Seri Hattı (Gateway → Windows Masaüstü Uygulaması):** İnsan tarafından okunabilir, satır sonu (`\n`) ile ayrılmış **JSON Lines (NDJSON)** protokolü (`115200 baud, 8N1`).

---

## 2. Gateway → PC JSON Lines Mesaj Formatı (Taslak)

### A. Olay / Alarm Mesajı (`type: "EVENT"`)
```json
{
  "protocol_version": 1,
  "type": "EVENT",
  "message_id": "NODE01-0001",
  "node_id": "NODE-01",
  "building_id": "B-01",
  "event_type": "WHISTLE",
  "severity": "HIGH",
  "confidence": 0.87,
  "hop_count": 1,
  "relayed_by": "RELAY-01",
  "rssi": -85,
  "snr": 8.5,
  "node_uptime_ms": 145230,
  "gateway_rx_ms": 145310
}
```

### Alanların Gerçek Kaynakları ve Geçerlilik Kuralları
- **`message_id`**: Enkaz düğümü tarafından artan sayaçla üretilir (örn. `NODE01-0001`). Yinelenen paket (duplicate) tespiti için zorunludur.
- **`node_id`**: Enkaz düğümünün sabit yazılım kimliği.
- **`building_id`**: Düğümün yerleştirildiği maket/senaryo bina kodu (gerçek GPS değildir; yapılandırma tablosundan eşlenir).
- **`event_type`**: `VIBRATION`, `WHISTLE`, `RHYTHMIC_KNOCK`, `COMBINED`, `TEST`.
- **`severity`**: Olay türü ve algoritmik skora göre `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
- **`confidence`** *(Algoritmik Güven Skoru, 0.0–1.0)*: Enkaz düğümündeki sinyal işleme algoritmasının (FFT/Goertzel + vuruş örüntüsü) ürettiği tespit güveni. **RF sinyal kalitesi (`rssi`/`snr`) ile karıştırılmaz!**
- **`rssi` (dBm) & `snr` (dB)**: Gateway'deki SX1278 çipinin donanımsal olarak okuduğu son hop radyo sinyal metrikleridir. Sadece haberleşme kalitesini gösterir, canlılık tespiti doğruluğunu göstermez.
- **`timestamp` (Zaman Damgası):** ESP32 kartında pil destekli gerçek zaman saati (RTC) veya GPS yoksa gerçek takvim saatini bilemez. Bu nedenle Enkaz/Gateway görece çalışma süresini (`uptime_ms`) gönderir; **gerçek ISO-8601 takvim zaman damgası (`timestamp`) Windows bilgisayarda masaüstü yazılımı tarafından mesaj alındığı anda atanır.**

### B. Gateway Yaşam Sinyali (`type: "HEARTBEAT"`)
```json
{
  "protocol_version": 1,
  "type": "HEARTBEAT",
  "gateway_id": "GW-01",
  "uptime_ms": 60000,
  "lora_ok": true
}
```
Masaüstü uygulaması belirli süre (örn. 15 sn) heartbeat almazsa bağlantı uyarısı üretir.

---

## 3. LoRa Röle Yönlendirme Kuralları (Aşama 5 Tasarımı)

- Her paket benzersiz `(node_id, seq_no)` çifti taşır.
- Paket bütünlüğü `CRC16` (veya donanımsal LoRa CRC + uygulama katmanı CRC) ile doğrulanır.
- Röle düğümü son `N` (örn. 32) paket kimliğini dairesel tamponda (ring buffer) saklar; daha önce gördüğü paketi tekrar yayınlamaz.
- `ttl` (Time-To-Live, başlangıç değeri örn. `2`) her aktarımda 1 azaltılır; `ttl == 0` olan paketler yönlendirilmez.
- Çarpışmayı azaltmak için röle iletiminden önce rastgele kısa bekleme (random backoff, örn. 50–150 ms) uygulanır.
