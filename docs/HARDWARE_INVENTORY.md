# Mevcut Donanım Envanteri (HARDWARE_INVENTORY)

**Son Güncelleme:** 2026-12-14

## Şu An Elde Bulunan Donanımlar (Fotoğrafla Doğrulanan — 2026-12-14)

| # | Bileşen | Adet | Durum | Doğrulama Notu |
|---|---|---|---|---|
| 1 | 30 Pinli ESP32 DevKit Geliştirme Kartı | 1 | Elde (breadboard üzerinde) | Fotoğrafta Micro-USB soketli ve kare USB-Seri çipli (muhtemelen CP2102) görünüyor; COM port ve sürücü Aşama 1'de kesin doğrulanacak |
| 2 | MB-102 Breadboard (830 pin) | 2 | Elde (yan yana birleştirilmiş) | Çift breadboard olması 30-pin ESP32'nin her iki tarafında boş pin bırakmak için büyük avantaj |
| 3 | USB Veri Kablosu | 1 | Elde (henüz takılı değil) | Veri (data) desteği Aşama 1'de doğrulanacak |
| 4 | Ai-Thinker Ra-02 (`SX1278 LoRa 433MHz v4.0`) Modülü + 433 MHz Harici Anten | 1 | Elde (2×4 erkek pinli + IPEX anten takılı) | **Güç vermeden önce pinout fotoğrafla doğrulanacak** |
| 5 | Dişi-Erkek (Female-Male) Dupont Kablo Demeti (20 cm) | 1 set | Elde | Ra-02 erkek pinlerinden breadboard'a bağlantı için birebir uygun! |

## Mevcut Donanımın Yeterlilik Değerlendirmesi

- **Aşama 1 (ESP32 Tanıma & USB Seri Haberleşme):** **Yeterli.** Ek donanım gerekmez.
- **Aşama 2 (Masaüstü Uygulaması — Simüle & Gerçek ESP32 Seri Veri Akışı):** **Yeterli.** Mevcut ESP32 kartı geçici olarak seri veri üreten test gateway'i gibi kullanılabilir.
- **Aşama 3 (Sensör Entegrasyonu):** **Yetersiz.** MPU-6050, MAX4466 ve Dupont kablolar gerekir.
- **Aşama 5 (Noktadan Noktaya LoRa Testi):** **Yetersiz.** En az **2× ESP32** ve **2× RA-02 SX1278 + Anten** gerekir.
- **Aşama 5–7 (3 Düğümlü Tam Prototip: Enkaz + Röle + Gateway):** **Yetersiz.** Toplam **3× ESP32** ve **3× RA-02 SX1278 + Anten** gerekir. Tek bir ESP32 ve tek bir RA-02 ile kablosuz haberleşme testi dahi yapılamaz (en az 1 verici + 1 alıcı şarttır).
