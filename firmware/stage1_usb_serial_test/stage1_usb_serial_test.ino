/*
 * AFET SONRASI LoRa MESH VE UÇTA AKUSTİK TESPİT SİSTEMİ
 * AŞAMA 1 — ESP32 USB Seri Haberleşme ve Dahili LED Doğrulama Kodu
 *
 * Amaç:
 *   1) ESP32 kartına kod yükleme sürecini doğrulamak.
 *   2) Bilgisayar ile ESP32 arasında 115200 baud hızında çift yönlü
 *      USB Seri (UART) haberleşmeyi test etmek.
 *   3) Kartın işlemci bilgisini ve dahili LED'ini (genellikle GPIO 2) doğrulamak.
 *
 * Kullanım (Arduino IDE -> Seri Monitör):
 *   - Baud hızı : 115200
 *   - Satır sonu: "Yeni Satır" (Newline) veya "Hem NL hem CR" (Both NL & CR)
 *   - Komutlar  : PING | STATUS | LED ON | LED OFF | LED BLINK | HELP
 */

#include <Arduino.h>

// 30 pinli ESP32 geliştirme kartlarının çoğunda dahili mavi LED GPIO 2'ye bağlıdır.
// Bazı klon kartlarda dahili LED farklı pinde olabilir veya bulunmayabilir;
// bu durumda seri haberleşme testleri yine sorunsuz çalışacaktır.
constexpr uint8_t ONBOARD_LED_PIN = 2;
constexpr uint32_t SERIAL_BAUD_RATE = 115200;
constexpr uint32_t BLINK_INTERVAL_MS = 500;
constexpr uint32_t HEARTBEAT_INTERVAL_MS = 5000;

enum class LedMode {
  BLINK,
  FORCE_ON,
  FORCE_OFF
};

LedMode currentLedMode = LedMode::BLINK;
bool ledState = false;
uint32_t lastBlinkMs = 0;
uint32_t lastHeartbeatMs = 0;
String inputBuffer = "";

void printHelp() {
  Serial.println(F("=== KULLANILABİLİR KOMUTLAR ==="));
  Serial.println(F("  PING      -> ESP32'den PONG yanıtı alır (çift yönlü iletişim testi)"));
  Serial.println(F("  STATUS    -> Kart modeli, çalışma süresi ve LED durumunu gösterir"));
  Serial.println(F("  LED ON    -> Dahili LED'i (GPIO 2) sürekli yakar"));
  Serial.println(F("  LED OFF   -> Dahili LED'i (GPIO 2) söndürür"));
  Serial.println(F("  LED BLINK -> Dahili LED'i yanıp sönme moduna alır"));
  Serial.println(F("  HELP      -> Bu yardım listesini yazdırır"));
  Serial.println(F("==============================="));
}

void printStatus() {
  Serial.println(F("--- ESP32 DURUM BİLGİSİ ---"));
  Serial.print(F("Çip Modeli     : "));
  Serial.println(ESP.getChipModel());
  Serial.print(F("Çekirdek Sayısı: "));
  Serial.println(ESP.getChipCores());
  Serial.print(F("CPU Frekansı   : "));
  Serial.print(ESP.getCpuFreqMHz());
  Serial.println(F(" MHz"));
  Serial.print(F("Flash Boyutu   : "));
  Serial.print(ESP.getFlashChipSize() / (1024 * 1024));
  Serial.println(F(" MB"));
  Serial.print(F("Boş RAM (Heap) : "));
  Serial.print(ESP.getFreeHeap());
  Serial.println(F(" bayt"));
  Serial.print(F("Çalışma Süresi : "));
  Serial.print(millis());
  Serial.println(F(" ms"));
  Serial.print(F("LED Modu       : "));
  if (currentLedMode == LedMode::BLINK) {
    Serial.println(F("BLINK (Yanıp Sönüyor)"));
  } else if (currentLedMode == LedMode::FORCE_ON) {
    Serial.println(F("ON (Açık)"));
  } else {
    Serial.println(F("OFF (Kapalı)"));
  }
  Serial.println(F("---------------------------"));
}

void handleCommand(String cmd) {
  cmd.trim(); // Başındaki ve sonundaki boşluk / \r / \n karakterlerini temizle
  if (cmd.length() == 0) {
    return;
  }

  String upperCmd = cmd;
  upperCmd.toUpperCase();

  if (upperCmd == "PING") {
    Serial.print(F("PONG (uptime_ms="));
    Serial.print(millis());
    Serial.println(F(")"));
  } else if (upperCmd == "STATUS") {
    printStatus();
  } else if (upperCmd == "LED ON") {
    currentLedMode = LedMode::FORCE_ON;
    ledState = true;
    digitalWrite(ONBOARD_LED_PIN, HIGH);
    Serial.println(F("OK: GPIO 2 LED AÇIK (HIGH)"));
  } else if (upperCmd == "LED OFF") {
    currentLedMode = LedMode::FORCE_OFF;
    ledState = false;
    digitalWrite(ONBOARD_LED_PIN, LOW);
    Serial.println(F("OK: GPIO 2 LED KAPALI (LOW)"));
  } else if (upperCmd == "LED BLINK") {
    currentLedMode = LedMode::BLINK;
    Serial.println(F("OK: GPIO 2 LED YANIP SÖNME MODUNDA"));
  } else if (upperCmd == "HELP") {
    printHelp();
  } else {
    Serial.print(F("UYARI: Tanımsız komut alındı -> '"));
    Serial.print(cmd);
    Serial.println(F("'. Komutlar için HELP yazın."));
  }
}

void readSerialNonBlocking() {
  // delay() kullanmadan gelen karakterleri tek tek okur
  while (Serial.available() > 0) {
    char c = static_cast<char>(Serial.read());
    if (c == '\n') {
      handleCommand(inputBuffer);
      inputBuffer = "";
    } else if (c != '\r') {
      if (inputBuffer.length() < 120) {
        inputBuffer += c;
      }
    }
  }
}

void updateLed(uint32_t nowMs) {
  if (currentLedMode == LedMode::BLINK) {
    if (nowMs - lastBlinkMs >= BLINK_INTERVAL_MS) {
      lastBlinkMs = nowMs;
      ledState = !ledState;
      digitalWrite(ONBOARD_LED_PIN, ledState ? HIGH : LOW);
    }
  }
}

void sendHeartbeat(uint32_t nowMs) {
  if (nowMs - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatMs = nowMs;
    // İleride Gateway -> PC hattında kullanacağımız JSON Lines formatına ön hazırlık
    Serial.print(F("{\"type\":\"HEARTBEAT\",\"stage\":1,\"uptime_ms\":"));
    Serial.print(nowMs);
    Serial.print(F(",\"led_on\":"));
    Serial.print(ledState ? F("true") : F("false"));
    Serial.println(F("}"));
  }
}

void setup() {
  pinMode(ONBOARD_LED_PIN, OUTPUT);
  digitalWrite(ONBOARD_LED_PIN, LOW);

  Serial.begin(SERIAL_BAUD_RATE);
  delay(800); // Bilgisayarın Seri Monitör bağlantısının oturması için kısa başlangıç beklemesi

  Serial.println();
  Serial.println(F("================================================"));
  Serial.println(F("AFAD LoRa Prototip - AŞAMA 1 USB Seri Testi Hazır"));
  Serial.println(F("================================================"));
  printStatus();
  printHelp();
}

void loop() {
  uint32_t nowMs = millis();
  readSerialNonBlocking();
  updateLed(nowMs);
  sendHeartbeat(nowMs);
}
