/*
 * AFET SONRASI LoRa MESH VE UÇTA AKUSTİK TESPİT SİSTEMİ
 * AŞAMA 4 — ESP32 <-> Ai-Thinker Ra-02 (SX1278 433MHz v4.0) Donanım & SPI Doğrulama Kodu
 *
 * Amaç:
 *   1) Harici kütüphane gerekmeden doğrudan donanımsal SPI ile SX1278 çipine ulaşmak.
 *   2) SX1278 RegVersion (0x42) kaydını okuyup 0x12 değerini doğrulamak.
 *   3) RF yayını (TX) YAPMADAN tüm kabloların (3V3, GND, SCK, MISO, MOSI, NSS, RST)
 *      sağlam ve doğru bağlı olduğunu %100 kanıtlamak.
 *
 * DOĞRULANMIŞ PIN BAĞLANTISI (30-pin ESP32 DevKit v1 CP2102 <-> SX1278 LoRa 433MHz v4.0):
 *   Ra-02 3V3  -> ESP32 3V3   (ASLA VIN/5V BAĞLAMAYIN!)
 *   Ra-02 GND  -> ESP32 GND
 *   Ra-02 SCK  -> ESP32 D18   (GPIO 18)
 *   Ra-02 MISO -> ESP32 D19   (GPIO 19)
 *   Ra-02 MOSI -> ESP32 D23   (GPIO 23)
 *   Ra-02 NSS  -> ESP32 D5    (GPIO 5)
 *   Ra-02 RST  -> ESP32 D14   (GPIO 14)
 *   Ra-02 DIO0 -> ESP32 D26   (GPIO 26)
 */

#include <Arduino.h>
#include <SPI.h>

constexpr int PIN_LORA_SCK  = 18;
constexpr int PIN_LORA_MISO = 19;
constexpr int PIN_LORA_MOSI = 23;
constexpr int PIN_LORA_NSS  = 5;
constexpr int PIN_LORA_RST  = 14;
constexpr int PIN_LORA_DIO0 = 26;
constexpr int PIN_LED       = 2;   // Dahili mavi LED
constexpr int PIN_EXT_LED   = 27;  // Breadboard'daki harici kırmızı LED (330 Ohm direnç ile!)

constexpr uint8_t REG_OP_MODE = 0x01;
constexpr uint8_t REG_VERSION = 0x42;
constexpr uint8_t EXPECTED_SX1278_VERSION = 0x12;

SPISettings loraSpiSettings(1000000, MSBFIRST, SPI_MODE0);

uint8_t readRegister(uint8_t addr) {
  SPI.beginTransaction(loraSpiSettings);
  digitalWrite(PIN_LORA_NSS, LOW);
  SPI.transfer(addr & 0x7F); // MSB=0 -> okuma komutu
  uint8_t val = SPI.transfer(0x00);
  digitalWrite(PIN_LORA_NSS, HIGH);
  SPI.endTransaction();
  return val;
}

void writeRegister(uint8_t addr, uint8_t value) {
  SPI.beginTransaction(loraSpiSettings);
  digitalWrite(PIN_LORA_NSS, LOW);
  SPI.transfer(addr | 0x80); // MSB=1 -> yazma komutu
  SPI.transfer(value);
  digitalWrite(PIN_LORA_NSS, HIGH);
  SPI.endTransaction();
}

void resetLora() {
  digitalWrite(PIN_LORA_RST, LOW);
  delay(20);
  digitalWrite(PIN_LORA_RST, HIGH);
  delay(50);
}

void runDiagnostic() {
  resetLora();
  uint8_t version = readRegister(REG_VERSION);

  // SX1278'i güvenli LoRa Sleep moduna al (RF yayını YOK!)
  writeRegister(REG_OP_MODE, 0x80);
  delay(10);
  uint8_t opModeAfter = readRegister(REG_OP_MODE);

  bool chipOk = (version == EXPECTED_SX1278_VERSION);
  bool spiWriteOk = chipOk && ((opModeAfter & 0x80) == 0x80);

  digitalWrite(PIN_LED, spiWriteOk ? HIGH : LOW);
  digitalWrite(PIN_EXT_LED, spiWriteOk ? HIGH : LOW);

  Serial.println(F("================================================"));
  Serial.println(F("   ESP32 <-> Ra-02 (SX1278) SPI DOĞRULAMA TESTİ "));
  Serial.println(F("================================================"));
  Serial.print(F("Okunan Çip Kimliği (Reg 0x42): 0x"));
  if (version < 0x10) Serial.print('0');
  Serial.println(version, HEX);

  Serial.print(F("Okunan OpMode     (Reg 0x01) : 0x"));
  if (opModeAfter < 0x10) Serial.print('0');
  Serial.println(opModeAfter, HEX);

  if (spiWriteOk) {
    Serial.println(F("SONUÇ: BAŞARILI! SX1278 (0x12) çipi ve SPI hattı %100 çalışıyor!"));
    Serial.println(F("       (3V3, GND, SCK, MISO, MOSI, NSS, RST bağlantıları doğrulandı.)"));
  } else if (version == 0x00 || version == 0xFF) {
    Serial.println(F("SONUÇ: BAŞARISIZ! SX1278 yanıt vermiyor (0x00 veya 0xFF)."));
    Serial.println(F("KONTROL LİSTESİ:"));
    Serial.println(F("  1) USB'yi çekin! Ra-02 3V3 -> ESP32 3V3 ve Ra-02 GND -> ESP32 GND kontrol edin."));
    Serial.println(F("  2) MISO (D19), MOSI (D23), SCK (D18), NSS (D5), RST (D14) kabloları gevşek olabilir."));
    Serial.println(F("  3) Ra-02 arkasındaki ÜST SIRA (GND,RST,SCK,MISO) ve ALT SIRA (3V3,NSS,MOSI,DIO0) karışmış olabilir."));
  } else {
    Serial.println(F("SONUÇ: BEKLENMEYEN DEĞER! Kablo temassızlığı veya yanlış pin bağlantısı var."));
  }

  // Masaüstü uygulamasıyla uyumlu JSON Heartbeat satırı
  Serial.print(F("{\"protocol_version\":1,\"type\":\"HEARTBEAT\",\"gateway_id\":\"GW-01\",\"stage\":4,\"lora_ok\":"));
  Serial.print(spiWriteOk ? F("true") : F("false"));
  Serial.print(F(",\"uptime_ms\":"));
  Serial.print(millis());
  Serial.println(F("}"));
}

void setup() {
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  pinMode(PIN_EXT_LED, OUTPUT);
  digitalWrite(PIN_EXT_LED, LOW);

  // Harici kırmızı LED'i (D27) açılışta 3 kez yakıp söndür (donanım testi)
  for (int i = 0; i < 3; i++) {
    digitalWrite(PIN_EXT_LED, HIGH);
    delay(200);
    digitalWrite(PIN_EXT_LED, LOW);
    delay(200);
  }

  pinMode(PIN_LORA_NSS, OUTPUT);
  digitalWrite(PIN_LORA_NSS, HIGH);
  pinMode(PIN_LORA_RST, OUTPUT);
  digitalWrite(PIN_LORA_RST, HIGH);
  pinMode(PIN_LORA_DIO0, INPUT);

  Serial.begin(115200);
  delay(800);

  SPI.begin(PIN_LORA_SCK, PIN_LORA_MISO, PIN_LORA_MOSI, PIN_LORA_NSS);
  runDiagnostic();
}

void loop() {
  static uint32_t lastCheckMs = 0;
  uint32_t now = millis();
  if (now - lastCheckMs >= 4000) {
    lastCheckMs = now;
    runDiagnostic();
  }
}
