/*
 * AFET SONRASI LoRa MESH VE UÇTA AKUSTİK TESPİT SİSTEMİ
 * AŞAMA 2 — ESP32 -> Masaüstü Uygulaması USB Seri JSON Lines Test Kodu
 *
 * ÖNEMLİ NOT:
 *   Bu yazılım GERÇEK sensör veya LoRa verisi üretmez!
 *   Yalnızca ESP32 (COM7) ile Windows PySide6 Masaüstü Uygulaması arasındaki
 *   JSON Lines haberleşme hattını, alarm kartlarını, harita güncellemelerini
 *   ve SQLite kayıt sistemini gerçek USB seri akışıyla test etmek içindir.
 *   Tüm üretilen olaylar "simulated":true olarak açıkça işaretlenir.
 *
 * Komutlar (Masaüstü uygulamasındaki Canlı Seri Konsol'dan gönderilebilir):
 *   PING       -> PONG yanıtı
 *   SIM NOW    -> Hemen bir örnek olay paketi gönderir
 *   SIM PAUSE  -> Otomatik 5 sn olay gönderimini duraklatır
 *   SIM RESUME -> Otomatik 5 sn olay gönderimini sürdürür
 *   LED ON/OFF -> Dahili GPIO 2 LED kontrolü
 */

#include <Arduino.h>

constexpr uint8_t ONBOARD_LED_PIN = 2;
constexpr uint32_t SERIAL_BAUD_RATE = 115200;
constexpr uint32_t EVENT_INTERVAL_MS = 5000;
constexpr uint32_t HEARTBEAT_INTERVAL_MS = 5000;

bool autoSimEnabled = true;
uint32_t lastEventMs = 0;
uint32_t lastHeartbeatMs = 0;
uint32_t seqCounter = 0;
String inputBuffer = "";

struct SimScenario {
  const char* buildingId;
  const char* nodeId;
  const char* eventType;
  const char* severity;
  float confidence;
  int rssi;
  float snr;
  int hopCount;
  const char* relayedBy;
};

const SimScenario SCENARIOS[] = {
  {"B-01", "NODE-01", "WHISTLE",        "HIGH",     0.89f, -84,  8.5f, 0, nullptr},
  {"B-02", "NODE-02", "RHYTHMIC_KNOCK", "CRITICAL", 0.94f, -93,  5.8f, 1, "RELAY-01"},
  {"B-03", "NODE-03", "VIBRATION",      "MEDIUM",   0.77f, -79, 10.2f, 0, nullptr},
  {"B-04", "NODE-04", "COMBINED",       "CRITICAL", 0.91f, -98,  3.4f, 1, "RELAY-01"}
};

constexpr size_t SCENARIO_COUNT = sizeof(SCENARIOS) / sizeof(SCENARIOS[0]);

void sendHeartbeat(uint32_t nowMs) {
  Serial.print(F("{\"protocol_version\":1,\"type\":\"HEARTBEAT\",\"gateway_id\":\"GW-01-SIM\",\"stage\":2,\"lora_ok\":false,\"uptime_ms\":"));
  Serial.print(nowMs);
  Serial.println(F("}"));
}

void sendSimulatedEvent(uint32_t nowMs) {
  seqCounter++;
  const SimScenario& s = SCENARIOS[(seqCounter - 1) % SCENARIO_COUNT];

  // Her pakette kısa LED parlaması
  digitalWrite(ONBOARD_LED_PIN, HIGH);

  Serial.print(F("{\"protocol_version\":1,\"type\":\"EVENT\",\"message_id\":\"ESP-SIM-"));
  Serial.print(seqCounter);
  Serial.print(F("\",\"node_id\":\""));
  Serial.print(s.nodeId);
  Serial.print(F("\",\"building_id\":\""));
  Serial.print(s.buildingId);
  Serial.print(F("\",\"event_type\":\""));
  Serial.print(s.eventType);
  Serial.print(F("\",\"severity\":\""));
  Serial.print(s.severity);
  Serial.print(F("\",\"confidence\":"));
  Serial.print(s.confidence, 2);
  Serial.print(F(",\"hop_count\":"));
  Serial.print(s.hopCount);
  if (s.relayedBy != nullptr) {
    Serial.print(F(",\"relayed_by\":\""));
    Serial.print(s.relayedBy);
    Serial.print(F("\""));
  }
  Serial.print(F(",\"rssi\":"));
  Serial.print(s.rssi);
  Serial.print(F(",\"snr\":"));
  Serial.print(s.snr, 1);
  Serial.print(F(",\"node_uptime_ms\":"));
  Serial.print(nowMs);
  Serial.println(F(",\"simulated\":true}"));

  delay(60);
  digitalWrite(ONBOARD_LED_PIN, LOW);
}

void handleCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;
  String up = cmd;
  up.toUpperCase();

  if (up == "PING") {
    Serial.print(F("PONG (stage=2, uptime_ms="));
    Serial.print(millis());
    Serial.println(F(")"));
  } else if (up == "SIM NOW") {
    sendSimulatedEvent(millis());
  } else if (up == "SIM PAUSE") {
    autoSimEnabled = false;
    Serial.println(F("INFO: Otomatik simülasyon duraklatıldı."));
  } else if (up == "SIM RESUME") {
    autoSimEnabled = true;
    Serial.println(F("INFO: Otomatik simülasyon devam ediyor."));
  } else if (up == "LED ON") {
    digitalWrite(ONBOARD_LED_PIN, HIGH);
    Serial.println(F("OK: LED ON"));
  } else if (up == "LED OFF") {
    digitalWrite(ONBOARD_LED_PIN, LOW);
    Serial.println(F("OK: LED OFF"));
  } else {
    Serial.print(F("INFO: Komut alındı -> "));
    Serial.println(cmd);
  }
}

void readSerial() {
  while (Serial.available() > 0) {
    char c = static_cast<char>(Serial.read());
    if (c == '\n') {
      handleCommand(inputBuffer);
      inputBuffer = "";
    } else if (c != '\r' && inputBuffer.length() < 120) {
      inputBuffer += c;
    }
  }
}

void setup() {
  pinMode(ONBOARD_LED_PIN, OUTPUT);
  digitalWrite(ONBOARD_LED_PIN, LOW);

  Serial.begin(SERIAL_BAUD_RATE);
  delay(800);
  sendHeartbeat(millis());
}

void loop() {
  uint32_t nowMs = millis();
  readSerial();

  if (nowMs - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatMs = nowMs;
    sendHeartbeat(nowMs);
  }

  if (autoSimEnabled && (nowMs - lastEventMs >= EVENT_INTERVAL_MS)) {
    lastEventMs = nowMs;
    sendSimulatedEvent(nowMs);
  }
}
