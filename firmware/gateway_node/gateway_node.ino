/*
 * AFET SONRASI LoRa MESH VE UÇTA AKUSTİK TESPİT SİSTEMİ
 * AŞAMA 5/6 — AFAD GATEWAY (GW-01) GERÇEK 433.5 MHz LoRa ALICI YAZILIMI
 *
 * Pin Bağlantıları (Doğrulanmış):
 *   Ra-02 3V3  -> ESP32 3V3   (ASLA 5V/VIN DEĞİL!)
 *   Ra-02 GND  -> ESP32 GND
 *   Ra-02 NSS  -> ESP32 D5    (GPIO 5)
 *   Ra-02 SCK  -> ESP32 D18   (GPIO 18)
 *   Ra-02 MISO -> ESP32 D19   (GPIO 19)
 *   Ra-02 MOSI -> ESP32 D23   (GPIO 23)
 *   Ra-02 RST  -> ESP32 D14   (GPIO 14)
 *   Ra-02 DIO0 -> ESP32 D26   (GPIO 26)
 *   Harici LED -> ESP32 D13   (GPIO 13, 330 Ohm direnç + GND)
 *   Dahili LED -> ESP32 D2    (GPIO 2)
 *
 * Ortak RF Ayarları (BTK 433.05–434.79 MHz SRD Band İçi):
 *   Frekans = 433.5 MHz | SF = 7 | BW = 125 kHz | CR = 4/5 | SyncWord = 0x12 | CRC = AÇIK
 */

#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>

#define LORA_SS     5
#define LORA_RST    14
#define LORA_DIO0   26

#define LED_PIN     13
#define BUILTIN_LED 2

constexpr uint32_t HEARTBEAT_INTERVAL_MS = 5000;

unsigned long alinanPaketSayisi = 0;
uint32_t lastHeartbeatMs = 0;

void blinkBothLeds(int count, int ms) {
  for (int i = 0; i < count; i++) {
    digitalWrite(LED_PIN, HIGH);
    digitalWrite(BUILTIN_LED, HIGH);
    delay(ms);
    digitalWrite(LED_PIN, LOW);
    digitalWrite(BUILTIN_LED, LOW);
    delay(ms);
  }
}

void sendHeartbeat(uint32_t nowMs) {
  Serial.print(F("{\"protocol_version\":1,\"type\":\"HEARTBEAT\",\"gateway_id\":\"GW-01\",\"stage\":5,\"lora_ok\":true,\"rx_count\":"));
  Serial.print(alinanPaketSayisi);
  Serial.print(F(",\"uptime_ms\":"));
  Serial.print(nowMs);
  Serial.println(F("}"));
}

void setup() {
  Serial.begin(115200);
  delay(500);

  pinMode(LED_PIN, OUTPUT);
  pinMode(BUILTIN_LED, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  digitalWrite(BUILTIN_LED, LOW);

  // Donanım SPI ve LoRa Pin Tanımlaması
  SPI.begin(18, 19, 23, 5);
  LoRa.setPins(LORA_SS, LORA_RST, LORA_DIO0);

  if (!LoRa.begin(433500000)) { // 433.5 MHz BTK SRD Band İçi
    Serial.println(F("{\"type\":\"SYS\",\"status\":\"ERROR\",\"msg\":\"Ra-02 baslatilamadi\"}"));
    while (1) {
      blinkBothLeds(1, 500);
    }
  }

  // Ortak RF Parametreleri (Verici ile birebir aynı!)
  LoRa.setSpreadingFactor(7);
  LoRa.setSignalBandwidth(125E3);
  LoRa.setCodingRate4(5);
  LoRa.setSyncWord(0x12);
  LoRa.enableCrc();

  // Açılış onayı: LED 2 kez yanıp söner
  blinkBothLeds(2, 150);

  Serial.println(F("{\"type\":\"SYS\",\"status\":\"READY\",\"freq\":\"433.5MHz\",\"msg\":\"AFAD Gateway dinlemede\"}"));
  sendHeartbeat(millis());
}

void loop() {
  int packetSize = LoRa.parsePacket();
  if (packetSize) {
    String gelenJson = "";
    while (LoRa.available()) {
      gelenJson += (char)LoRa.read();
    }
    gelenJson.trim();

    int rssi = LoRa.packetRssi();
    float snr = LoRa.packetSnr();
    alinanPaketSayisi++;

    // Python AFAD Arayüzünün tek satırda parse ettiği standart çıktı
    Serial.print(F("RX_JSON|RSSI:"));
    Serial.print(rssi);
    Serial.print(F("|SNR:"));
    Serial.print(snr, 1);
    Serial.print(F("|DATA:"));
    Serial.println(gelenJson);

    // Paket yakalandığında hem harici (D13) hem dahili (D2) LED yanıp söner
    digitalWrite(LED_PIN, HIGH);
    digitalWrite(BUILTIN_LED, HIGH);
    delay(150);
    digitalWrite(LED_PIN, LOW);
    digitalWrite(BUILTIN_LED, LOW);
  }

  uint32_t nowMs = millis();
  if (nowMs - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatMs = nowMs;
    sendHeartbeat(nowMs);
  }
}
