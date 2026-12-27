/*
 * NODE-3 - AFAD GATEWAY (GW-01)
 * ESP32 + SX1278 Ra-02 (433.5 MHz). NODE-1 dogrudan veya NODE-2 roleli paketlerini alir.
 *
 * Pin Baglantilari (Dogrulanmis):
 *   Ra-02 3V3  -> ESP32 3V3   (ASLA 5V/VIN DEGIL!)
 *   Ra-02 GND  -> ESP32 GND
 *   Ra-02 NSS  -> ESP32 D5    (GPIO 5)
 *   Ra-02 SCK  -> ESP32 D18   (GPIO 18)
 *   Ra-02 MISO -> ESP32 D19   (GPIO 19)
 *   Ra-02 MOSI -> ESP32 D23   (GPIO 23)
 *   Ra-02 RST  -> ESP32 D14   (GPIO 14)
 *   Ra-02 DIO0 -> ESP32 D26   (GPIO 26)
 *   Harici LED -> ESP32 D13   (GPIO 13, 330 Ohm direnc + GND)
 *   Dahili LED -> ESP32 D2    (GPIO 2)
 *
 * Ortak RF Ayarlari (BTK 433.05-434.79 MHz SRD Band Ici):
 *   Frekans = 433.5 MHz | SF = 7 | BW = 125 kHz | CR = 4/5 | SyncWord = 0x12 | CRC = ACIK
 *
 * USB Serial cikislari (115200 baud, desktop_app ile tam uyumlu):
 *   - HEARTBEAT (5 sn): {"protocol_version":1,"type":"HEARTBEAT","gateway_id":"GW-01",...}
 *   - RX_JSON|RSSI:<dBm>|SNR:<snr>|DATA:<JSON>
 *   - GW_META|ID:<id>|SOURCE:<src>|LAST_HOP:<hop>|HOPS:<n>|RX_COUNT:<c>
 *   - RX_DUPLICATE|ID:<id>
 *   - RX_DROP|INVALID_OR_UNSUPPORTED_PACKET
 */

#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>

#define LORA_SS     5
#define LORA_RST    14
#define LORA_DIO0   26
#define LORA_SCK    18
#define LORA_MISO   19
#define LORA_MOSI   23

#define LED_PIN     13
#define BUILTIN_LED 2

#define LORA_FREQ_HZ   433500000L
#define LORA_SF        7
#define LORA_BW_HZ     125000L
#define LORA_CR_DENOM  5
#define LORA_SYNC_WORD 0x12
#define DEDUP_SIZE     64

constexpr uint32_t HEARTBEAT_INTERVAL_MS = 5000;
constexpr uint32_t RX_LED_PULSE_MS = 35;

String seenIds[DEDUP_SIZE];
uint8_t seenIndex = 0;
unsigned long receivedCount = 0;
unsigned long duplicateCount = 0;
unsigned long invalidCount = 0;
uint32_t lastHeartbeatMs = 0;

String jsonString(const String &json, const char *key) {
  String token = String("\"") + key + "\"";
  int p = json.indexOf(token);
  if (p < 0) return "";
  p = json.indexOf(':', p + token.length());
  if (p < 0) return "";
  p = json.indexOf('"', p + 1);
  if (p < 0) return "";
  int e = json.indexOf('"', p + 1);
  if (e < 0) return "";
  return json.substring(p + 1, e);
}

long jsonLong(const String &json, const char *key, long fallback) {
  String token = String("\"") + key + "\"";
  int p = json.indexOf(token);
  if (p < 0) return fallback;
  p = json.indexOf(':', p + token.length());
  if (p < 0) return fallback;
  p++;
  while (p < (int)json.length() && json[p] == ' ') p++;
  int e = p;
  if (e < (int)json.length() && json[e] == '-') e++;
  while (e < (int)json.length() && isDigit(json[e])) e++;
  if (e == p) return fallback;
  return json.substring(p, e).toInt();
}

bool seen(const String &id) {
  if (id.length() == 0) return false;
  for (uint8_t i = 0; i < DEDUP_SIZE; i++) {
    if (seenIds[i] == id) return true;
  }
  return false;
}

void remember(const String &id) {
  seenIds[seenIndex] = id;
  seenIndex = (seenIndex + 1) % DEDUP_SIZE;
}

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
  Serial.print(receivedCount);
  Serial.print(F(",\"dup_count\":"));
  Serial.print(duplicateCount);
  Serial.print(F(",\"drop_count\":"));
  Serial.print(invalidCount);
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

  SPI.begin(LORA_SCK, LORA_MISO, LORA_MOSI, LORA_SS);
  LoRa.setPins(LORA_SS, LORA_RST, LORA_DIO0);

  if (!LoRa.begin(LORA_FREQ_HZ)) {
    Serial.println(F("{\"type\":\"SYS\",\"status\":\"ERROR\",\"gateway_id\":\"GW-01\",\"msg\":\"Ra-02 baslatilamadi\"}"));
    while (true) {
      blinkBothLeds(1, 500);
    }
  }

  LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW_HZ);
  LoRa.setCodingRate4(LORA_CR_DENOM);
  LoRa.setSyncWord(LORA_SYNC_WORD);
  LoRa.enableCrc();
  LoRa.receive();

  blinkBothLeds(2, 150);

  Serial.println(F("{\"type\":\"SYS\",\"status\":\"READY\",\"gateway_id\":\"GW-01\",\"freq\":\"433.5MHz\",\"sf\":7,\"msg\":\"AFAD Gateway dinlemede\"}"));
  lastHeartbeatMs = millis();
  sendHeartbeat(lastHeartbeatMs);
}

void loop() {
  int packetSize = LoRa.parsePacket();
  if (packetSize) {
    String data;
    data.reserve(packetSize + 1);
    while (LoRa.available()) {
      data += (char)LoRa.read();
    }
    data.trim();

    int rssi = LoRa.packetRssi();
    float snr = LoRa.packetSnr();

    String id = jsonString(data, "message_id");
    long version = jsonLong(data, "protocol_version", 0);
    String source = jsonString(data, "source_id");
    String lastHop = jsonString(data, "last_hop");
    long hops = jsonLong(data, "hop_count", 0);

    if (!data.startsWith("{") || version != 1 || id.length() == 0 || source.length() == 0) {
      invalidCount++;
      Serial.println(F("RX_DROP|INVALID_OR_UNSUPPORTED_PACKET"));
      LoRa.receive();
      return;
    }

    if (seen(id)) {
      duplicateCount++;
      Serial.print(F("RX_DUPLICATE|ID:"));
      Serial.println(id);
      LoRa.receive();
      return;
    }

    remember(id);
    receivedCount++;

    // desktop_app'in tek satirlik standart JSON ciktisi
    Serial.print(F("RX_JSON|RSSI:"));
    Serial.print(rssi);
    Serial.print(F("|SNR:"));
    Serial.print(snr, 1);
    Serial.print(F("|DATA:"));
    Serial.println(data);

    // Tanilama satiri: kaynagi ve aktarim yolunu bildirir
    Serial.print(F("GW_META|ID:"));
    Serial.print(id);
    Serial.print(F("|SOURCE:"));
    Serial.print(source);
    Serial.print(F("|LAST_HOP:"));
    Serial.print(lastHop);
    Serial.print(F("|HOPS:"));
    Serial.print(hops);
    Serial.print(F("|RX_COUNT:"));
    Serial.println(receivedCount);

    // Kisa LED darbesi (35 ms): gateway alimini uzun sure bloklamaz
    digitalWrite(LED_PIN, HIGH);
    digitalWrite(BUILTIN_LED, HIGH);
    delay(RX_LED_PULSE_MS);
    digitalWrite(LED_PIN, LOW);
    digitalWrite(BUILTIN_LED, LOW);

    LoRa.receive();
  }

  uint32_t nowMs = millis();
  if (nowMs - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatMs = nowMs;
    sendHeartbeat(nowMs);
  }
}
