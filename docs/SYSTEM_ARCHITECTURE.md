# Sistem Mimarisi (SYSTEM_ARCHITECTURE)

## 1. Genel Bakış

Bu sistem, deprem sonrası GSM ve şebeke elektriğinin kesildiği senaryolarda enkaz bölgesindeki mekanik sarsıntı ve akustik belirtileri algılayarak bir izleme bilgisayarına iletmeyi amaçlayan **3 düğümlü, sabit röle destekli LoRa haberleşme prototipidir**.

> **Kapsam Netleştirmesi (Mesh vs. Sabit Röleli Yapı):**
> LoRa tek başına yalnızca fiziksel katman (PHY) kablosuz modülasyon teknolojisidir; kendiliğinden bir "mesh" (örgü) protokolü değildir. Bu prototipte uygulanacak mimari; `message_id`, `hop_count`, `ttl`, yinelenen paket filtresi (deduplication) ve doğrulama (checksum/CRC) içeren **yazılım tabanlı sabit röleli (store-and-forward) yönlendirme** mimarisidir. Dinamik, çok yollu ve kendi kendini onaran (self-healing) geniş ölçekli mesh ağları ile arasındaki fark akademik tezde açıkça belirtilecektir.

---

## 2. Uçtan Uca Veri Akışı

```mermaid
flowchart LR
    subgraph A["A. Enkaz Düğümü (NODE-01)"]
        S1["MPU-6050\n(I2C İvme/Jiroskop)"] --> MCU1["ESP32 #1\nUçta Analiz\n(Sarsıntı + FFT/Goertzel)"]
        S2["MAX4466\n(Analog Mikrofon -> ADC)"] --> MCU1
        MCU1 --> RF1["SX1278 / RA-02 #1\n(SPI, 433 MHz + Anten)"]
    end

    subgraph B["B. LoRa Röle Düğümü (RELAY-01)"]
        RF2["SX1278 / RA-02 #2\n(SPI, 433 MHz + Anten)"] --> MCU2["ESP32 #2\nPaket Doğrulama\nYinelenen Filtre & TTL"]
        MCU2 --> RF2
    end

    subgraph C["C. AFAD Gateway (GW-01)"]
        RF3["SX1278 / RA-02 #3\n(SPI, 433 MHz + Anten)"] --> MCU3["ESP32 #3\nLoRa Alıcı +\nJSON Lines Köprüsü"]
    end

    subgraph D["D. Masaüstü İzleme Yazılımı (Windows PC)"]
        SER["pyserial Okuyucu\n(Arka Plan Thread)"] --> VAL["Paket Doğrulayıcı &\nOlay Servisi"]
        VAL --> DB["SQLite Veritabanı\n(Olay Geçmişi)"]
        VAL --> UI["PySide6 Arayüzü\n(Harita + Alarm Kartları +\nRSSI/SNR + Durum)"]
    end

    RF1 -- "LoRa 433 MHz (Doğrudan veya Zayıf Link)" --> RF2
    RF2 -- "LoRa 433 MHz (Yönlendirilmiş Paket)" --> RF3
    RF1 -. "LoRa 433 MHz (Doğrudan Görüş Varsa)" .-> RF3
    MCU3 -- "USB Type-C (UART 115200 bps, JSON Lines)" --> SER
```

---

## 3. Düğüm Rolleri ve Sorumlulukları

### A. Enkaz Düğümü (`enclosure_node`)
- **Donanım:** ESP32 #1 + RA-02 SX1278 #1 (433 MHz antenli) + MPU-6050 + MAX4466 + bağımsız güç kaynağı.
- **Görevleri:**
  - MPU-6050 üzerinden 3 eksenli ivme/jiroskop verisi okuyarak eşik üstü sarsıntı/titreşim olaylarını algılamak.
  - MAX4466 mikrofon sinyalini ADC ile örnekleyip frekans (Goertzel / FFT) ve zaman örüntüsü analiziyle düdük (dar bantlı yüksek frekanslı ton) ve ritmik vurma (periyodik darbe) belirtilerini ayırt etmek.
  - Tespit edilen olayları standart paket formatında LoRa üzerinden iletmek, ACK (onay) alınmazsa sınırlı sayıda tekrar göndermek.
- **Bilimsel Sınırlar:**
  - MPU-6050 yalnızca mekanik hareket ve titreşim ölçer; doğrudan insan nabzı/nefesi tespit etmez.
  - MAX4466 havadan gelen ses dalgalarını ölçer; enkaz malzemesi altındaki ses zayıflaması ayrıca deneysel olarak test edilecektir.

### B. LoRa Röle Düğümü (`relay_node`)
- **Donanım:** ESP32 #2 + RA-02 SX1278 #2 (433 MHz antenli) + bağımsız güç kaynağı.
- **Görevleri:**
  - Gelen LoRa paketinin bütünlüğünü (CRC/checksum) ve geçerli protokol sürümünü kontrol etmek.
  - Son görülen `message_id` önbelleği (ring buffer) ile aynı paketin sonsuz döngüye girmesini önlemek.
  - `ttl > 0` ise `hop_count` değerini 1 artırıp `ttl` değerini 1 azaltarak kısa rastgele gecikme (collision avoidance) sonrası paketi tekrar yayınlamak.
- **Kritik Ayrım:** Bu kablosuz röle düğümü, 1 kanallı 5V elektrik röle modülü ile **tamamen farklıdır**.

### C. AFAD Gateway (`gateway_node`)
- **Donanım:** ESP32 #3 + RA-02 SX1278 #3 (433 MHz antenli) + USB Type-C veri kablosu.
- **Görevleri:**
  - Doğrudan Enkaz Düğümü'nden veya Röle Düğümü'nden gelen LoRa paketlerini dinlemek.
  - Donanımsal sinyal metriklerini (`RSSI`, `SNR`) ölçmek.
  - Paketi tek satırlık JSON (JSON Lines / NDJSON) formatında USB Seri port üzerinden Windows bilgisayara aktarmak.
  - Periyodik "heartbeat" (yaşam sinyali) mesajı göndererek masaüstü yazılımının bağlantı sağlığını izlemesini sağlamak.

### D. Masaüstü İzleme Yazılımı (`desktop_app`)
- **Teknolojiler:** Python 3.13, PySide6 (Qt6), pyserial, SQLite.
- **Katmanlı Yazılım Mimarisi:**
  - `app/`: Uygulama giriş noktası, ayarlar ve yapılandırma.
  - `communication/`: `QThread` / `QObject` tabanlı bloklamayan (non-blocking) seri port dinleyici, COM port tarayıcı ve JSON Lines ayrıştırıcı.
  - `services/`: Paket doğrulama (şema + yinelenen mesaj kontrolü), alarm yönetim motoru, bina-düğüm eşleştirme ve test/simülasyon alarm üreticisi.
  - `database/`: SQLite tabanlı kalıcı olay geçmişi ve alarm durum deposu.
  - `ui/`: Ana pencere, harita/yerleşim görünümü (başlangıçta örnek koordinatlarla; gerçek GPS/AFAD verisi iddiası olmadan), bina/alarm kartları, aktif alarm listesi, olay geçmişi tablosu, bağlantı/COM kontrol çubuğu ve RSSI/SNR göstergeleri.

---

## 4. ESP32 Yazılım Mimarisi (Firmware)

Her düğüm için Arduino framework (C/C++) üzerinde modüler, bloklamayan (`millis()` tabanlı durum makinesi) yapı kullanılacaktır:

1. **Ortak Protokol Başlığı (Shared Protocol Definitions):** Paket alanları, olay kodları, CRC/checksum ve sabitler tüm düğümlerde tutarlı tutulur.
2. **Donanım Soyutlama Katmanı:** Pin tanımları yalnızca doğrulanmış pinout sonrası ayrı bir `config.h` dosyasında toplanır.
3. **Görev Döngüsü:** `delay()` yerine zamanlayıcı (`millis()`) kullanılarak sensör örnekleme, LoRa dinleme ve yeniden iletim görevleri birbirini kilitlemez.

---

## 5. Temel Elektriksel ve RF Riskler

1. **Antensiz RF Yayını:** SX1278 / RA-02 modülüne anten bağlı değilken gönderim (TX) yapmak RF güç yükselticisini kalıcı olarak yakabilir. **Kural:** Anten takılmadan LoRa modülüne asla güç verilmez.
2. **3.3V Besleme ve Akım Darbesi:** SX1278 yalnızca **3.3V** ile çalışır (5V verilirse bozulur). İletim anında ~100–120 mA anlık akım çekebilir; ESP32 dahili 3.3V regülatöründe gerilim düşümü (brownout) yaşanmaması için RA-02 yakınına 10–100 µF + 100 nF kondansatör eklenmesi veya ayrı 3.3V regülatör değerlendirilmelidir.
3. **Motorun Doğrudan GPIO'ya Bağlanması:** 3V titreşim motoru ESP32 GPIO pininin güvenli akım sınırını (~12–20 mA) aşar ve endüktif ters gerilim (back-EMF) üretir. Mutlaka transistör/MOSFET sürücü + serbest geçiş diyodu (flyback) veya uygun röle yalıtımı ile sürülmelidir.
4. **5V Elektrik Röle Modülü Mantık Uyumsuzluğu:** Birçok 5V röle modülü bobin için 5V besleme ister; kontrol pini (IN) ise ESP32'nin 3.3V çıkışıyla her kartta güvenilir tetiklenmeyebilir. Bağlamadan önce modülün devresi (aktif-düşük/aktif-yüksek, optokuplör) doğrulanacaktır.
5. **RA-02 Pin Aralığı (2.0 mm vs 2.54 mm):** Çıplak RA-02 SMD modülü standart 2.54 mm breadboard'a **oturmaz**. Mutlaka 2.54 mm adaptör kartlı (breakout) sürüm alınmalı veya adaptör PCB'ye lehimlenmelidir.
6. **Ortak Toprak (Common GND):** Ayrı güç kaynağı kullanılan alt devrelerde referans potansiyelinin tutarlı olması için GND hatları ortaklanmalıdır (optokuplörlü izole röle tarafı hariç).
