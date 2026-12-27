/*
 * NODE-2 - AFAD ARA ISTASYON / STORE-AND-FORWARD ROLE
 * ESP32 + SX1278 Ra-02 + SPI OLED SH1106
 * NODE-1 ile ortak RF: 433.5 MHz, SF7, BW125kHz, CR4/5, SyncWord 0x12, CRC ON.
 * NODE-2 sensor node degildir. Gelen JSON mesajini kontrol eder, TTL/hop bilgisi
 * gunceller ve yeniden yayinlar. OLED yalnizca durum gostergesidir.
 */
#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>
#include <U8g2lib.h>

#define LORA_SS 5
#define LORA_RST 14
#define LORA_DIO0 26
#define LORA_SCK 18
#define LORA_MISO 19
#define LORA_MOSI 23
#define OLED_CS 15
#define OLED_DC 2
#define OLED_RES 4
#define LED_PIN 27
#define LORA_FREQ_HZ 433500000L
#define LORA_SF 7
#define LORA_BW_HZ 125000L
#define LORA_CR_DENOM 5
#define LORA_SYNC_WORD 0x12
#define NODE_ID "NODE02"
#define DEDUP_SIZE 32
#define MAX_PACKET_LEN 240

U8G2_SH1106_128X64_NONAME_F_4W_HW_SPI u8g2(U8G2_R0, OLED_CS, OLED_DC, OLED_RES);
String seenIds[DEDUP_SIZE];
uint8_t seenIndex = 0;
uint32_t forwardedCount = 0, duplicateCount = 0, rejectedCount = 0;

void screen(const String &title, const String &a, const String &b, const String &c) {
  u8g2.clearBuffer(); u8g2.setFont(u8g2_font_6x12_tr);
  u8g2.drawStr(0, 12, title.c_str()); u8g2.drawHLine(0, 15, 128);
  u8g2.drawStr(0, 30, a.c_str()); u8g2.drawStr(0, 45, b.c_str());
  u8g2.drawStr(0, 60, c.c_str()); u8g2.sendBuffer();
}

String jsonString(const String &json, const char *key) {
  String token = String("\"") + key + "\"";
  int p = json.indexOf(token); if (p < 0) return "";
  p = json.indexOf(':', p + token.length()); if (p < 0) return "";
  p = json.indexOf('"', p + 1); if (p < 0) return "";
  int e = json.indexOf('"', p + 1); if (e < 0) return "";
  return json.substring(p + 1, e);
}

long jsonLong(const String &json, const char *key, long fallback) {
  String token = String("\"") + key + "\"";
  int p = json.indexOf(token); if (p < 0) return fallback;
  p = json.indexOf(':', p + token.length()); if (p < 0) return fallback;
  p++;
  while (p < (int)json.length() && json[p] == ' ') p++;
  int e = p; if (e < (int)json.length() && json[e] == '-') e++;
  while (e < (int)json.length() && isDigit(json[e])) e++;
  if (e == p) return fallback;
  return json.substring(p, e).toInt();
}

String jsonNumber(const String &json, const char *key, const char *fallback) {
  String token = String("\"") + key + "\"";
  int p = json.indexOf(token); if (p < 0) return String(fallback);
  p = json.indexOf(':', p + token.length()); if (p < 0) return String(fallback);
  p++; while (p < (int)json.length() && json[p] == ' ') p++;
  int e = p;
  while (e < (int)json.length() && (isDigit(json[e]) || json[e]=='-' || json[e]=='.')) e++;
  if (e == p) return String(fallback);
  return json.substring(p, e);
}

bool wasSeen(const String &id) {
  if (id.length() == 0) return true;
  for (uint8_t i=0; i<DEDUP_SIZE; i++) if (seenIds[i] == id) return true;
  return false;
}
void rememberId(const String &id) { seenIds[seenIndex] = id; seenIndex = (seenIndex + 1) % DEDUP_SIZE; }

bool validPacket(const String &j) {
  return j.length() > 10 && j.startsWith("{") && j.endsWith("}") &&
         jsonLong(j, "protocol_version", 0) == 1 &&
         jsonString(j, "message_id").length() > 0 &&
         jsonString(j, "source_id").length() > 0 &&
         jsonLong(j, "ttl", -1) >= 0;
}

bool forwardPacket(const String &incoming) {
  String id = jsonString(incoming, "message_id");
  String source = jsonString(incoming, "source_id");
  String event = jsonString(incoming, "event_type");
  String severity = jsonString(incoming, "severity");
  long ttl = jsonLong(incoming, "ttl", 0);
  long hops = jsonLong(incoming, "hop_count", 0);
  if (ttl <= 0 || id.length()==0 || source.length()==0) return false;

  String out = "{\"protocol_version\":1,\"message_id\":\"" + id +
    "\",\"node_id\":\"" + source + "\",\"source_id\":\"" + source +
    "\",\"last_hop\":\"" NODE_ID "\",\"destination\":\"GATEWAY\",\"event_type\":\"" + event +
    "\",\"severity\":\"" + severity + "\",\"ttl\":" + String(ttl-1) +
    ",\"hop_count\":" + String(hops+1) +
    ",\"acc_peak\":" + jsonNumber(incoming,"acc_peak","0") +
    ",\"tilt\":" + jsonNumber(incoming,"tilt","0") +
    ",\"snd_peak\":" + jsonNumber(incoming,"snd_peak","0") + "}";
  if (out.length() >= MAX_PACKET_LEN) return false;

  // Kisa rastgele bekleme: ayni anda yayin kaynakli cakisma olasiligini azaltir.
  delay(random(80, 260));
  LoRa.idle();
  if (!LoRa.beginPacket()) return false;
  LoRa.print(out);
  if (LoRa.endPacket() != 1) return false;
  forwardedCount++;
  digitalWrite(LED_PIN, HIGH); delay(70); digitalWrite(LED_PIN, LOW);
  Serial.print("RELAY_TX|"); Serial.println(out);
  screen("NODE-2: AKTARILDI", "Kaynak: " + source,
         "Hop: " + String(hops+1) + " TTL: " + String(ttl-1),
         "RSSI/SNR: paket iletildi");
  return true;
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT); digitalWrite(LED_PIN, LOW);
  pinMode(LORA_SS, OUTPUT); digitalWrite(LORA_SS, HIGH);
  pinMode(OLED_CS, OUTPUT); digitalWrite(OLED_CS, HIGH);
  SPI.begin(LORA_SCK, LORA_MISO, LORA_MOSI, LORA_SS);
  u8g2.begin();
  screen("NODE-2: ROLE", "Baslatiliyor...", "433.5 MHz / SF7", "AFAD ara istasyon");
  LoRa.setPins(LORA_SS, LORA_RST, LORA_DIO0);
  if (!LoRa.begin(LORA_FREQ_HZ)) {
    Serial.println("{\"type\":\"SYS\",\"status\":\"ERROR\",\"node\":\"NODE02\",\"msg\":\"LoRa init failed\"}");
    screen("LORA HATASI", "Ra-02 baglantisini", "ve 3.3V beslemeyi", "kontrol edin");
    while (true) delay(1000);
  }
  LoRa.setSyncWord(LORA_SYNC_WORD); LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW_HZ); LoRa.setCodingRate4(LORA_CR_DENOM);
  LoRa.enableCrc(); LoRa.receive();
  randomSeed(esp_random());
  Serial.println("{\"type\":\"SYS\",\"status\":\"READY\",\"node\":\"NODE02\",\"role\":\"RELAY\",\"freq\":\"433.5MHz\",\"sf\":7}");
  screen("NODE-2: DINLEMEDE", "Rol: Store/Forward", "Sync: 0x12 CRC: ON", "Paket bekleniyor...");
}

void loop() {
  int packetSize = LoRa.parsePacket();
  if (!packetSize) return;
  String packet; packet.reserve(packetSize + 1);
  while (LoRa.available()) packet += (char)LoRa.read();
  int rssi = LoRa.packetRssi(); float snr = LoRa.packetSnr();

  if (!validPacket(packet)) {
    rejectedCount++;
    Serial.println("RELAY_DROP|INVALID_OR_UNSUPPORTED_PACKET");
    screen("PAKET REDDEDILDI", "Format/protokol", "gecersiz", "CRC kontrol edildi");
    LoRa.receive(); return;
  }
  String id = jsonString(packet, "message_id");
  if (wasSeen(id)) {
    duplicateCount++;
    Serial.print("RELAY_DUPLICATE|"); Serial.println(id);
    screen("TEKRAR PAKET", id, "Iletim yapilmadi", "Kopya engellendi");
    LoRa.receive(); return;
  }
  rememberId(id); // Aktarim basarisiz olsa da dongu halinde tekrar yayini engeller.
  String src = jsonString(packet, "source_id");
  long ttl = jsonLong(packet, "ttl", 0);
  Serial.print("RELAY_RX|ID:"); Serial.print(id);
  Serial.print("|SRC:"); Serial.print(src);
  Serial.print("|RSSI:"); Serial.print(rssi);
  Serial.print("|SNR:"); Serial.println(snr, 1);
  screen("PAKET ALINDI", "Kaynak: " + src,
         "RSSI: " + String(rssi) + " dBm",
         "SNR: " + String(snr,1) + " TTL:" + String(ttl));

  if (ttl <= 0) {
    rejectedCount++; Serial.println("RELAY_DROP|TTL_EXPIRED");
    screen("TTL BITTI", id, "Iletim yapilmadi", "Paket omru doldu");
  } else if (!forwardPacket(packet)) {
    rejectedCount++; Serial.println("RELAY_DROP|FORWARD_FAILED");
    screen("AKTARIM HATASI", id, "Tekrar kontrol edin", "Gateway erisimi yok");
  }
  LoRa.receive();
}
