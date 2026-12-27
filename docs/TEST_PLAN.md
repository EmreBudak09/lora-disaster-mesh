# Aşamalı Test ve Doğrulama Planı (TEST_PLAN)

> **İlke:** Gerçek ölçüm yapılmadan başarı oranı, menzil, gecikme veya doğruluk değeri yazılmayacaktır. Her aşama kendi tamamlanma kriterini geçmeden bir sonraki aşamaya geçilmez.

## Aşama Bazlı Doğrulama Kapıları

| Aşama | Test Konusu | Yöntem | Başarı / Tamamlanma Kriteri | Durum |
|---|---|---|---|---|
| **Aşama 1** | ESP32 USB Seri & LED | Arduino IDE ile yükleme + 115200 baud Seri Monitör `PING`/`STATUS`/`LED` testi | COM portu kararlı tanınır, kod hatasız yüklenir, `PING` → `PONG` yanıtı alınır | **GEÇTİ (COM7, 4 MB Flash, 336 KB Heap, BLINK doğrulandı)** |
| **Aşama 2** | Masaüstü İzleme Uygulaması | Birim testler + simülatör + gerçek ESP32 seri port verisiyle canlı arayüz testi | COM bağlanma/kopma kararlı, JSON Lines doğrulama çalışır, alarm harita + kart + SQLite'a işlenir | **GEÇTİ (8/8 pytest + 81 İl Türkiye Haritası + Canlı `COM7` `Heartbeat: CANLI (Aşama 4)` + SQLite doğrulandı)** |
| **Aşama 3A** | MPU-6050 Sarsıntı Algılama | I2C tarama + durgun kalibrasyon + kontrollü titreşim/sarsıntı kayıtları | I2C okuma kesintisiz, durgun gürültü ve sarsıntı ayrımı ölçümle kanıtlanmış | Bekliyor |
| **Aşama 3B** | MAX4466 Düdük & Vurma Tespiti | Gerçek ortam gürültüsü, düdük ve ritmik vurma kayıtlarıyla karışıklık matrisi (TP/FP/FN) | Rastgele eşik yerine gerçek test kayıtlarıyla ölçülmüş TP, FP, FN değerleri | Bekliyor |
| **Aşama 4** | Elektronik Devreler & Güç | Multimetre ile voltaj/süreklilik kontrolü + motor sürücü yük testi | Kısa devre yok, 3.3V hattı kararlı, motor çalışırken ESP32 reset atmıyor | Bekliyor |
| **Aşama 5** | LoRa P2P & Sabit Röle | 2 düğüm P2P testi → 3 düğüm (Enkaz → Röle → Gateway) paket kaybı, RSSI, SNR, yineleme testi | Paket kaybı, RSSI, SNR, gecikme ve yinelenen paket engellemesi ölçülmüş | **P2P GEÇTİ (`433.5 MHz`, `RSSI -42..-48 dBm`, `SNR 9.5..10.8 dB`, canlı JSON paket akışı doğrulandı); 3. Röle düğümü sırada** |
| **Aşama 6** | Gateway–PC Entegrasyonu | Gerçek LoRa olayı → Gateway → USB JSON Lines → PySide6 UI + SQLite | Uçtan uca alarm gecikmesi ölçülmüş, bozuk paketlerde uygulama çökmüyor | Bekliyor |
| **Aşama 7–8** | Tam Prototip & Akademik Ölçüm | Strafor maket üzerinde çoklu deneme: TP/FP/FN, paket kaybı, gecikme, RSSI/SNR, röle başarısı, akım/süre | Tüm metrikler tablo ve grafiklerle belgelenmiş | Bekliyor |
