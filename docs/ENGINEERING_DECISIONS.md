# Mühendislik Kararları Günlüğü (ENGINEERING_DECISIONS)

Bu belge, proje boyunca alınan önemli teknik kararları, gerekçelerini ve alternatiflerini (ADR — Architecture Decision Record formatında) kaydeder.

---

## ADR-001: Proje Kök Dizin Yapısı
- **Tarih:** 2026-12-14
- **Karar:** Çalışma alanı klasörü (`lisans-tez/`) doğrudan proje kökü olarak kullanılacaktır; içine ikinci bir `AFAD_LORA_PROJECT/` klasörü açılmayacaktır.
- **Gerekçe:** Çift iç içe klasör (`lisans-tez/AFAD_LORA_PROJECT/...`) Git, Python sanal ortamı ve Arduino yollarını gereksiz uzatır. Önerilen tüm alt dizinler (`docs/`, `hardware/`, `firmware/`, `desktop_app/`, `simulators/`, `scripts/`, `tests/`) doğrudan kökte oluşturulmuştur.

## ADR-002: ESP32 Geliştirme Ortamı — Arduino IDE 2.x (Arduino Framework)
- **Tarih:** 2026-12-14
- **Karar:** Başlangıç ve ana geliştirme ortamı olarak halihazırda bilgisayarda kurulu olan **Arduino IDE 2.3.10** (ve kurulu ESP32 kart paketi) kullanılacaktır.
- **Gerekçe:** Kullanıcı gömülü sistemlerde başlangıç seviyesindedir; Arduino IDE 2.3.10 ve ESP32 paketi bilgisayarda zaten mevcuttur. Ek araç kurulum yükü oluşturmadan hızlı ve güvenli doğrulama sağlar. Kodlar modüler `.h/.cpp` dosyaları halinde yazılarak ileride gerekirse PlatformIO'ya geçişe açık tutulacaktır.

## ADR-003: Masaüstü Uygulaması Python Sürümü ve Sanal Ortam
- **Tarih:** 2026-12-14
- **Karar:** Aşama 2'de masaüstü uygulaması için **Python 3.13.7** tabanlı proje içi sanal ortam (`.venv`) kullanılacaktır.
- **Gerekçe:** Bilgisayarda Python 3.13.7, Python 3.14.5 ve Anaconda 3.13.9 bulunmaktadır. PySide6 ve pyserial gibi ikili (binary wheel) paketlerin Python 3.13 üzerindeki uyumluluğu Python 3.14'e göre çok daha kararlıdır. Proje içi `.venv` sistem Python'unu kirletmez.

## ADR-004: Zaman Damgası (Timestamp) Kaynağı
- **Tarih:** 2026-12-14
- **Karar:** ESP32 düğümleri bağımsız takvim saati uydurmayacak; `uptime_ms` (açılıştan beri geçen milisaniye) bildirecektir. Gerçek takvim zaman damgası (ISO-8601) Windows masaüstü yazılımında mesaj alındığı anda eklenecektir.
- **Gerekçe:** Donanım listesinde pil destekli RTC (DS3231 vb.) veya GPS modülü bulunmamaktadır; ESP32 yeniden başladığında gerçek tarih/saati bilemez.

## ADR-005: Ağ Topolojisi Tanımı — Sabit Röleli (Store-and-Forward) Yapı
- **Tarih:** 2026-12-14
- **Karar:** 3 düğümlü prototip "dinamik çok yollu mesh" olarak değil, "yazılım katmanlı sabit röle destekli LoRa haberleşme ağı" (`message_id`, `ttl`, `hop_count`, duplicate filter, CRC) olarak tasarlanacak ve akademik tezde bu ayrım açıkça belirtilecektir.
- **Gerekçe:** Bilimsel dürüstlük ve 3 düğümlü donanım kapsamına uygun sade, kararlı, test edilebilir tasarım.

## ADR-006: RF Frekans ve Düzenleme Doğrulaması (BTK Resmî Doğrulandı)
- **Tarih:** 2026-12-14
- **Karar:** SX1278 (Ra-02) modülleri Türkiye BTK *"Frekans Tahsisinden Muaf Telsiz Cihaz ve Sistemlerine İlişkin Teknik Ölçütler"* (KET/SRD) düzenlemesine uygun olarak **`433.5 MHz`** (yasal `433.05 – 434.79 MHz` bandı içi), azami **`10 dBm` (`10 mW ERP`)** çıkış gücü ve **$\le \%10$ görev döngüsü (duty cycle)** ile çalıştırılacaktır. Anten takılı olmadan asla RF yayını yapılmayacaktır.
- **Gerekçe:** Resmî BTK (`btk.gov.tr`) mevzuat uyumluluğu ve akademik doğruluk.

## ADR-007: Masaüstü Harita Ekranı — 3 Kademeli Çevrimdışı (Offline-First) Türkiye → İl → İlçe → Sektör Haritası
- **Tarih:** 2026-12-14
- **Karar:** Masaüstü uygulamasının harita bileşeni, internet gerektiren WebEngine yerine doğrudan PySide6 (`QPainter`/`QPainterPath`) üzerinde çalışan **3 kademeli çevrimdışı vektör harita** (`Türkiye 81 İl GeoJSON` → `İl Silueti & Gerçek İlçeler` → `Enkaz Sektörü Maketi`) olarak tasarlanmıştır.
- **Gerekçe:** Afet sonrası senaryoda internet kesiktir; `PySide6-WebEngine` ayrıca bu bilgisayarda gözlemlenen Electron/Chromium GPU çökme riskini taşır. Diğer 80 il "Bağlı Gateway Yok (Pasif)" olarak gösterilerek yalnızca fiziksel prototipin bağlı olduğu 1 Pilot İl/İlçe canlı veri alır (bilimsel dürüstlük).
