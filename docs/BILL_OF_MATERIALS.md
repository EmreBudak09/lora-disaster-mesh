# Malzeme Listesi ve Eksik Donanım Analizi (BILL_OF_MATERIALS)

**Son Güncelleme:** 2026-12-14

> **Kritik Mühendislik Kontrolü:** 3 ayrı kablosuz düğüm (Enkaz Düğümü + LoRa Röle Düğümü + AFAD Gateway) kurabilmek için **her düğümün kendi ESP32 mikrodenetleyicisine ve kendi LoRa SX1278 (RA-02) + 433 MHz antenine** sahip olması zorunludur. 1× ESP32 ve 1× RA-02 ile 3 düğümlü (hatta 2 düğümlü) kablosuz sistem kurulamaz.
>
> **Kritik Kavram Ayrımı:** Kablosuz paket aktaran **LoRa Röle Düğümü** (ESP32 #2 + RA-02 #2) ile elektrik yükünü açıp kapatan **1 Kanal 5V Elektrik Röle Modülü** tamamen farklı bileşenlerdir.

---

## 1. Ana Düğüm ve Sensör Bileşenleri (3 Düğümlü Sistem)

| # | Bileşen | 3 Düğüm İçin Gerekli | Elde Mevcut | Eksik (Alınacak) | Kullanım Yeri / Kritik Notlar |
|---|---|---:|---:|---:|---|
| 1 | **ESP32 30-pin Geliştirme Kartı** | 3 | 1 | **2** | Enkaz (#1), LoRa Röle (#2), Gateway (#3). Mevcut kartla aynı 30-pin form faktörü önerilir. |
| 2 | **SX1278 433 MHz LoRa Modülü (2.54 mm v4.0 breakout) + 433 MHz Anten** | 3 | 1 | **2** | **Güncellendi (Fotoğraf):** Elinizde zaten 1 adet 2.54 mm pinli `SX1278 LoRa 433MHz v4.0` + anten mevcut! 3 düğüm için aynı tipten **2 adet daha** gereklidir. |
| 3 | **MB-102 Breadboard (830 pin)** | 3 | 2 | **1** | Elinizde 2 adet mevcut; 3 düğümü aynı anda masada çalıştırmak için 1 adet daha yeterlidir. |
| 4 | **USB Veri (Data) Kablosu** | 2–3 | 1 | **1–2** | En az 1 kablo Gateway için PC'ye bağlı kalacak, diğerleri programlama/güç için. Kart soket tipine (Micro-USB / Type-C) uygun ve **veri aktaran** kablo olmalı. |
| 5 | **MPU-6050 IMU Sensör Modülü** | 1 | 0 | **1** | Enkaz Düğümü (#1) — 3 eksen ivme + jiroskop (I2C). Pin başlıkları (header) lehimli gelmezse lehim gerektirir. |
| 6 | **MAX4466 Mikrofon Modülü** | 1 | 0 | **1** | Enkaz Düğümü (#1) — Analog ses + kazanç ayar potansiyometresi. |
| 7 | **20 cm Dişi-Erkek Dupont Kablo Seti (40'lı)** | 1–2 set | 0 | **1–2 set** | Breakout modüllerden (özellikle erkek pinli SX1278 v4.0'dan) breadboard'a bağlantı için gerekli. |
| 8 | **20 cm Erkek-Erkek Dupont Kablo Seti (40'lı)** | 1–2 set | 1 set | **0 (Yeterli)** | Fotoğrafta 1 set mevcut; breadboard içi bağlantılar için yeterli. |
| 9 | **20 cm Dişi-Dişi Dupont Kablo (opsiyonel, 20–40'lı)** | 1 set | 0 | **1 set** | Adaptörlü RA-02 veya röle modülü erkek pinlerini doğrudan bağlamak için pratik. |

---

## 2. Maket Sarsıntı Simülasyonu ve Sürücü Elemanları (Aşama 4 & 7)

| # | Bileşen | Gerekli | Elde | Eksik | Kritik Mühendislik Notu |
|---|---|---:|---:|---:|---|
| 10 | **3V Titreşim Motoru (Mini DC Vibration Motor)** | 1 | 0 | **1** | Strafor maket üzerinde kontrollü sarsıntı simülasyonu için. **ESP32 GPIO'ya doğrudan BAĞLANMAZ!** |
| 11 | **Motor Sürücü Elemanları** (1× NPN Transistör `2N2222`/`BC547` veya mantık seviyesi N-MOSFET `IRLZ44N` + 1× `1 kΩ` direnç + 1× `1N4007`/`1N4148` diyot) | 1 set | 0 | **1 set** | Motoru ESP32'ye zarar vermeden sürmek ve ters EMK (back-EMF) voltaj sıçramasını bastırmak için zorunlu. |
| 12 | **1 Kanal 5V Elektrik Röle Modülü (Opsiyonel / Aşama 4)** | 1 | 0 | **1** | Harici 3V/5V motor veya uyarı devresi anahtarlamak için kullanılabilir; **LoRa Röle Düğümü değildir**. 3.3V tetik uyumu alınmadan önce kontrol edilmeli (low-level trigger + optokuplörlü tercih edilir). |

---

## 3. Enerji, Kararlılık ve Ölçüm Yardımcıları (Şiddetle Önerilen)

| # | Bileşen | Gerekli | Elde | Eksik | Neden Gerekli? |
|---|---|---:|---:|---:|---|
| 13 | **Taşınabilir Güç Kaynağı (5V USB Powerbank veya 5V Adaptör)** | 2 | 0* | **2** | Enkaz (#1) ve LoRa Röle (#2) düğümlerini bilgisayardan bağımsız uzak mesafe testinde beslemek için. (*Evde mevcut telefon powerbank/adaptörü kullanılabilir; powerbank düşük akımda otomatik kapanıyorsa test edilmelidir.) |
| 14 | **Dekuplaj Kondansatörleri (`100 µF` elektrolitik + `100 nF` seramik)** | 3'er adet | 0 | **3'er** | LoRa TX anındaki ~120 mA akım darbesinde ESP32 3.3V hattının çökmesini (brownout reset) engellemek için. |
| 15 | **3V Pil Yuvası (2×AA) + Pil (Motor için ayrı güç)** | 1 | 0 | **1** | Titreşim motorunun gürültüsünü ESP32 ve MAX4466 analog beslemesinden izole etmek için. |
| 16 | **Dijital Multimetre** | 1 | 0* | **1** | Güç vermeden önce 3.3V/5V doğrulama, kısa devre kontrolü ve Aşama 8 akım/enerji tüketimi ölçümü için. |
| 17 | **Havya + Lehim Teli (eğer modüller lehimsiz gelirse)** | 1 | 0* | **1** | MPU-6050, MAX4466 ve RA-02 pin başlıkları çoğunlukla lehimsiz gelir; lehimli sürüm tercih edilirse havya ihtiyacı azalır. |

---

## 4. Aşamalı Satın Alma Stratejisi (Tek Seferde Hata Yapmamak İçin)

1. **Şimdi (Aşama 1 ve 2):** **Hiçbir ek donanım satın alma!** Mevcut 30-pin ESP32 + USB Type-C ile USB seri haberleşmesini ve Python masaüstü arayüzünü doğrula.
2. **Alım Paketi 1 (Aşama 3–4 için):** MPU-6050 (lehimli pinli), MAX4466 (lehimli pinli), Dupont kablolar (D-E, E-E), 3V titreşim motoru + sürücü parçaları (transistör, 1kΩ direnç, 1N4007 diyot, 2×AA pil yuvası) ve kondansatörler.
3. **Alım Paketi 2 (Aşama 5–7 için):** +2 adet ESP32 30-pin Type-C, **3 adet 2.54 mm adaptörlü RA-02 SX1278 + 433 MHz anten**, +2 adet MB-102 breadboard, ekstra USB Type-C veri kablosu.

*(Not: Kargo tasarrufu için Paket 1 ve Paket 2 birlikte alınabilir, ancak önce Aşama 1'de eldeki ESP32 kartının sağlam ve pin uyumlu olduğu doğrulanmalıdır.)*
