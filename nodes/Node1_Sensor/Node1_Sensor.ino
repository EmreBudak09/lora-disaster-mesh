
/*
 * ============================================================================
 *  BLE + LoRa Hibrit Mesh Afet Ağı - NODE-1
 * ----------------------------------------------------------------------------
 *  Kart      : ESP32-WROOM-32 Dev Module
 *  Modüller  : SX1278 Ra-02 (433.5 MHz), GY-521 (MPU-6050),
 *              MAX4466, Sarı LED
 *
 *  Kütüphaneler:
 *  - SPI.h
 *  - LoRa.h (Sandeep Mistry)
 *  - Wire.h
 *  - math.h
 *
 *  MPU6050:
 *  Adafruit kütüphanesi KULLANILMAZ.
 *  I2C üzerinden doğrudan register okuması yapılır.
 *
 *  I2C adresi       : 0x68
 *  WHO_AM_I         : Kontrol amacıyla okunabilir, zorunlu değildir.
 *  ACCEL_XOUT_H     : 0x3B
 *  PWR_MGMT_1       : 0x6B
 *
 *  Sarsıntı:
 *  0.25g üzeri ivme değişimi 3 ardışık örnekte görülürse QUAKE.
 *
 *  Not:
 *  Ana döngüde bloklayıcı delay kullanılmaz.
 * ============================================================================
 */

#include <SPI.h>
#include <LoRa.h>
#include <Wire.h>
#include <math.h>
#include <esp_system.h>

// ============================ PIN TANIMLARI =================================

#define PIN_LORA_NSS          5
#define PIN_LORA_SCK          18
#define PIN_LORA_MOSI         23
#define PIN_LORA_MISO         19
#define PIN_LORA_RST          14
#define PIN_LORA_DIO0         26

#define PIN_I2C_SDA           21
#define PIN_I2C_SCL           22

#define PIN_MIC               34
#define PIN_LED               25

// ==================== LoRa RF PARAMETRELERİ ================================

#define LORA_FREQ_HZ          433500000L
#define LORA_SF               7
#define LORA_BW_HZ            125000L
#define LORA_CR_DENOM         5
#define LORA_SYNC_WORD        0x12
#define LORA_TX_POWER_DBM     10

// ========================= MESH AYARLARI ====================================

#define NODE_ID               "NODE01"
#define MSG_ID_PREFIX         "NODE01"
#define MESH_TTL              5

// ========================= MPU6050 REGISTERLARI =============================

#define MPU_I2C_ADDR          0x68

#define MPU_REG_PWR_MGMT_1    0x6B
#define MPU_REG_SMPLRT_DIV    0x19
#define MPU_REG_CONFIG        0x1A
#define MPU_REG_ACCEL_CONFIG  0x1C
#define MPU_REG_ACCEL_XOUT_H  0x3B

// ±8g hassasiyet: 4096 LSB/g
#define MPU_ACCEL_SCALE       4096.0f

// ========================= MPU AYARLARI =====================================

#define MPU_SAMPLE_MS         60UL
#define MPU_CALIB_SAMPLES     50
#define MPU_CALIB_DURATION_MS 2000UL

#define MPU_RETRY_MS          10000UL
#define MPU_PROBE_MS          2000UL

// Sarsıntı eşiği
#define QUAKE_DELTA_G_THRESH  0.25f
#define QUAKE_CONSEC_SAMPLES  3

// Yerçekimi referansı yumuşatma
#define GRAVITY_FILTER_ALPHA  0.01f

// Eğim hesaplaması
#define TILT_EMA_ALPHA        0.30f

// ========================= MİKROFON AYARLARI ================================

#define SND_THRESHOLD_ADC     1500
#define SND_RATIO             2.5f
#define SND_MIN_DELTA_ADC     300

#define SND_ALPHA_NORMAL      0.02f
#define SND_ALPHA_ALARM       0.002f

#define SND_WARMUP_MS         3000UL
#define SND_CONSEC_WINDOWS    2

#define MIC_WINDOW_MS         50UL

// ========================= ALARM AYARLARI ===================================

#define EMERGENCY_HOLD_MS     3000UL

// ========================= TX ZAMANLAMASI ===================================

#define HEARTBEAT_INTERVAL_MS 5000UL
#define EMERGENCY_INTERVAL_MS 1500UL
#define EMERGENCY_MIN_GAP_MS  500UL
#define LORA_RETRY_MS         10000UL

// ========================= DEBUG ============================================

#define ENABLE_DEBUG_LINE     true
#define DEBUG_INTERVAL_MS     500UL

// ========================= LED ==============================================

#define LED_PULSE_MS          80UL
#define LED_BOOT_BLINKS       3
#define LED_BOOT_BLINK_MS     100

#define SERIAL_BAUD           115200

// ========================= MPU DURUMLARI ===================================

#define MPU_ABSENT            0
#define MPU_CALIB             1
#define MPU_READY             2

// ========================= OLAY TÜRLERİ =====================================

#define EVT_HEARTBEAT         0
#define EVT_WHISTLE           1
#define EVT_QUAKE             2
#define EVT_COLLAPSE          3

// ========================= GLOBAL DEĞİŞKENLER ===============================

// MPU durumu
uint8_t mpuState = MPU_ABSENT;

uint32_t mpuLastTryMs = 0;
uint32_t mpuLastReadMs = 0;
uint32_t mpuLastProbeMs = 0;

// Başlangıç duruş vektörü
float baseUx = 0.0f;
float baseUy = 0.0f;
float baseUz = 1.0f;

// Yerçekimi referansı (g)
float gravityXG = 0.0f;
float gravityYG = 0.0f;
float gravityZG = 1.0f;

// Kalibrasyon
uint16_t calibCount = 0;
uint32_t calibLastMs = 0;

float calibSumX = 0.0f;
float calibSumY = 0.0f;
float calibSumZ = 0.0f;

// İvme ölçümleri
float lastDeltaG = 0.0f;
float peakDeltaG = 0.0f;

float currentTiltDeg = 0.0f;
bool tiltFilteredInit = false;

// Sarsıntı sayacı
uint8_t quakeConsecCount = 0;

// Eğim
bool tiltOverLimit = false;
uint32_t tiltOverStartMs = 0;

// Mikrofon
int micMin = 4095;
int micMax = 0;

uint32_t micWinStartMs = 0;

uint16_t lastMicP2P = 0;
uint16_t peakSnd = 0;

float ambientP2P = -1.0f;

uint8_t sndConsecHits = 0;

uint32_t bootMs = 0;

// Alarm bayrakları
bool flagQUAKE = false;
bool flagCOLLAPSE = false;
bool flagWHISTLE = false;

uint32_t quakeLastMs = 0;
uint32_t collapseLastMs = 0;
uint32_t soundLastMs = 0;

// LoRa
bool loraOK = false;

uint32_t loraLastTryMs = 0;
uint32_t pktCounter = 1;

uint32_t lastTxMs = 0;

bool txEver = false;
bool prevEmergency = false;

uint8_t lastSentEvent = EVT_HEARTBEAT;

// Debug
uint32_t lastDebugMs = 0;

// LED
uint8_t ledPattern = 0;
uint8_t ledStep = 0;

uint32_t ledStepStartMs = 0;

// ========================= YARDIMCI FONKSİYONLAR ============================

const char* eventText(uint8_t evt) {

  switch (evt) {

    case EVT_COLLAPSE:
      return "COLLAPSE";

    case EVT_QUAKE:
      return "QUAKE";

    case EVT_WHISTLE:
      return "WHISTLE";

    default:
      return "HEARTBEAT";
  }
}

// ========================= LED ==============================================

void ledTrigger(bool doubleFlash) {

  ledPattern = doubleFlash ? 2 : 1;

  ledStep = 0;
  ledStepStartMs = millis();

  digitalWrite(PIN_LED, HIGH);
}

void ledUpdate(uint32_t now) {

  if (ledPattern == 0) return;

  if (now - ledStepStartMs < LED_PULSE_MS) return;

  ledStepStartMs = now;

  if (ledPattern == 1) {

    digitalWrite(PIN_LED, LOW);
    ledPattern = 0;

    return;
  }

  if (ledStep == 0) {

    digitalWrite(PIN_LED, LOW);
    ledStep = 1;

  } else if (ledStep == 1) {

    digitalWrite(PIN_LED, HIGH);
    ledStep = 2;

  } else {

    digitalWrite(PIN_LED, LOW);
    ledPattern = 0;
  }
}

void ledBootBlink() {

  for (uint8_t i = 0; i < LED_BOOT_BLINKS; i++) {

    digitalWrite(PIN_LED, HIGH);
    delay(LED_BOOT_BLINK_MS);

    digitalWrite(PIN_LED, LOW);
    delay(LED_BOOT_BLINK_MS);
  }
}

// ========================= LoRa =============================================

bool loraTryInit() {

  Serial.println(F("[LORA] Ra-02 baslatiliyor..."));

  if (!LoRa.begin(LORA_FREQ_HZ)) {

    Serial.println(F("[LORA] HATA: Modul yanit vermiyor."));
    return false;
  }

  LoRa.setSyncWord(LORA_SYNC_WORD);
  LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW_HZ);
  LoRa.setCodingRate4(LORA_CR_DENOM);
  LoRa.setTxPower(LORA_TX_POWER_DBM);
  LoRa.enableCrc();

  Serial.println(F("[LORA] Hazir."));

  return true;
}

// ========================= MPU6050 I2C ======================================

// MPU registerına bir byte yaz
bool mpuWriteRegister(uint8_t reg, uint8_t value) {

  Wire.beginTransmission(MPU_I2C_ADDR);

  Wire.write(reg);
  Wire.write(value);

  return Wire.endTransmission() == 0;
}

// MPU registerından bir byte oku
bool mpuReadRegister(uint8_t reg, uint8_t &value) {

  Wire.beginTransmission(MPU_I2C_ADDR);
  Wire.write(reg);

  if (Wire.endTransmission(false) != 0) {
    return false;
  }

  if (Wire.requestFrom((uint8_t)MPU_I2C_ADDR, (uint8_t)1) != 1) {
    return false;
  }

  value = Wire.read();

  return true;
}

// I2C bağlantı kontrolü
bool mpuProbe() {

  Wire.beginTransmission(MPU_I2C_ADDR);

  return Wire.endTransmission() == 0;
}

// Ham ivme verilerini doğrudan 0x3B registerından oku
bool mpuReadAccel(float &axG, float &ayG, float &azG) {

  Wire.beginTransmission(MPU_I2C_ADDR);
  Wire.write(MPU_REG_ACCEL_XOUT_H);

  if (Wire.endTransmission(false) != 0) {
    return false;
  }

  uint8_t received = Wire.requestFrom(
    (uint8_t)MPU_I2C_ADDR,
    (uint8_t)6
  );

  if (received != 6) {
    while (Wire.available()) Wire.read();
    return false;
  }

  int16_t rawX = (int16_t)((Wire.read() << 8) | Wire.read());
  int16_t rawY = (int16_t)((Wire.read() << 8) | Wire.read());
  int16_t rawZ = (int16_t)((Wire.read() << 8) | Wire.read());

  // ±8g ayarında 4096 LSB = 1g
  axG = (float)rawX / MPU_ACCEL_SCALE;
  ayG = (float)rawY / MPU_ACCEL_SCALE;
  azG = (float)rawZ / MPU_ACCEL_SCALE;

  return true;
}

// MPU başlatma
bool mpuInitialize() {

  Serial.println(F("[MPU] Dogrudan I2C baslatma..."));

  if (!mpuProbe()) {

    Serial.println(F("[MPU] I2C cihaz bulunamadi."));
    return false;
  }

  // Sensörü uyandır
  if (!mpuWriteRegister(MPU_REG_PWR_MGMT_1, 0x00)) {
    return false;
  }

  delay(100);

  // Örnekleme ve filtre ayarları
  if (!mpuWriteRegister(MPU_REG_SMPLRT_DIV, 0x09)) {
    return false;
  }

  // DLPF yaklaşık 21 Hz
  if (!mpuWriteRegister(MPU_REG_CONFIG, 0x04)) {
    return false;
  }

  // İvmeölçer ±8g
  if (!mpuWriteRegister(MPU_REG_ACCEL_CONFIG, 0x10)) {
    return false;
  }

  Serial.println(F("[MPU] Dogrudan I2C okuma hazir."));

  return true;
}

// Ölçüm değerlerini sıfırla
void mpuResetMeasurements() {

  lastDeltaG = 0.0f;
  peakDeltaG = 0.0f;

  currentTiltDeg = 0.0f;
  tiltFilteredInit = false;

  quakeConsecCount = 0;

  tiltOverLimit = false;

  flagQUAKE = false;
  flagCOLLAPSE = false;
}

// Kalibrasyon başlat
void mpuStartCalibration(uint32_t now) {

  mpuState = MPU_CALIB;

  calibCount = 0;
  calibLastMs = now;

  calibSumX = 0.0f;
  calibSumY = 0.0f;
  calibSumZ = 0.0f;

  mpuResetMeasurements();

  Serial.println(F("[MPU] 2 saniyelik referans olcumu basladi."));
  Serial.println(F("[MPU] Bu sirada sensoru sabit tutun."));
}

// MPU başlatma ve yeniden deneme
void mpuTryInit(uint32_t now) {

  mpuLastTryMs = now;

  if (!mpuInitialize()) {

    mpuState = MPU_ABSENT;

    Serial.println(F("[MPU] Baslatilamadi. 10 saniye sonra tekrar denenecek."));

    return;
  }

  mpuStartCalibration(now);
}

// ========================= MPU GÖREVİ =======================================

void mpuTask(uint32_t now) {

  // Sensör bulunamadıysa tekrar dene
  if (mpuState == MPU_ABSENT) {

    if (now - mpuLastTryMs >= MPU_RETRY_MS) {
      mpuTryInit(now);
    }

    return;
  }

  // Bağlantı kontrolü
  if (now - mpuLastProbeMs >= MPU_PROBE_MS) {

    mpuLastProbeMs = now;

    if (!mpuProbe()) {

      mpuState = MPU_ABSENT;
      mpuLastTryMs = now;

      mpuResetMeasurements();

      Serial.println(F("[MPU] Baglanti koptu!"));

      return;
    }
  }

  // Sensör kalibrasyonu
  if (mpuState == MPU_CALIB) {

    if (now - calibLastMs >=
        (MPU_CALIB_DURATION_MS / MPU_CALIB_SAMPLES)) {

      calibLastMs = now;

      float ax, ay, az;

      if (!mpuReadAccel(ax, ay, az)) {
        return;
      }

      calibSumX += ax;
      calibSumY += ay;
      calibSumZ += az;

      calibCount++;

      if (calibCount >= MPU_CALIB_SAMPLES) {

        float avgX = calibSumX / MPU_CALIB_SAMPLES;
        float avgY = calibSumY / MPU_CALIB_SAMPLES;
        float avgZ = calibSumZ / MPU_CALIB_SAMPLES;

        float norm = sqrtf(
          avgX * avgX +
          avgY * avgY +
          avgZ * avgZ
        );

        if (norm >= 0.2f) {

          baseUx = avgX / norm;
          baseUy = avgY / norm;
          baseUz = avgZ / norm;

          gravityXG = avgX;
          gravityYG = avgY;
          gravityZG = avgZ;

        } else {

          baseUx = 0.0f;
          baseUy = 0.0f;
          baseUz = 1.0f;

          gravityXG = 0.0f;
          gravityYG = 0.0f;
          gravityZG = 1.0f;
        }

        mpuState = MPU_READY;

        mpuLastReadMs = now;

        Serial.println(F("[MPU] Kalibrasyon tamamlandi."));
        Serial.printf(
          "[MPU] Referans: X=%.3f Y=%.3f Z=%.3f g\n",
          gravityXG,
          gravityYG,
          gravityZG
        );
      }
    }

    return;
  }

  // Normal ölçüm
  if (now - mpuLastReadMs >= MPU_SAMPLE_MS) {

    mpuLastReadMs = now;

    float axG, ayG, azG;

    if (!mpuReadAccel(axG, ayG, azG)) {
      return;
    }

    // Toplam ivme
    float totalG = sqrtf(
      axG * axG +
      ayG * ayG +
      azG * azG
    );

    if (totalG < 0.05f) {
      return;
    }

    // Yerçekimi referansından fark
    float dx = axG - gravityXG;
    float dy = ayG - gravityYG;
    float dz = azG - gravityZG;

    float deltaG = sqrtf(
      dx * dx +
      dy * dy +
      dz * dz
    );

    lastDeltaG = deltaG;

    if (deltaG > peakDeltaG) {
      peakDeltaG = deltaG;
    }

    // Sarsıntı algılama
    if (deltaG > QUAKE_DELTA_G_THRESH) {

      if (quakeConsecCount < 255) {
        quakeConsecCount++;
      }

      if (quakeConsecCount >= QUAKE_CONSEC_SAMPLES) {

        flagQUAKE = true;
        quakeLastMs = now;
      }

    } else {

      quakeConsecCount = 0;
    }

    // Sensör sakin olduğunda yerçekimi referansını yavaşça güncelle
    if (deltaG < QUAKE_DELTA_G_THRESH) {

      gravityXG += GRAVITY_FILTER_ALPHA * (axG - gravityXG);
      gravityYG += GRAVITY_FILTER_ALPHA * (ayG - gravityYG);
      gravityZG += GRAVITY_FILTER_ALPHA * (azG - gravityZG);
    }

    // Eğim hesabı (pakette bilgi amaçlı tutulur)
    float dot = (
      axG * baseUx +
      ayG * baseUy +
      azG * baseUz
    ) / totalG;

    if (dot > 1.0f) dot = 1.0f;
    if (dot < -1.0f) dot = -1.0f;

    float rawTiltDeg = acosf(dot) * 57.2957795f;

    if (!tiltFilteredInit) {

      currentTiltDeg = rawTiltDeg;
      tiltFilteredInit = true;

    } else {

      currentTiltDeg +=
        TILT_EMA_ALPHA * (rawTiltDeg - currentTiltDeg);
    }
  }
}

// ========================= MAX4466 MİKROFON ================================

void micTask(uint32_t now) {

  int v = analogRead(PIN_MIC);

  if (v < micMin) micMin = v;
  if (v > micMax) micMax = v;

  if (now - micWinStartMs >= MIC_WINDOW_MS) {

    uint16_t p2p = (micMax >= micMin)
      ? (uint16_t)(micMax - micMin)
      : 0;

    lastMicP2P = p2p;

    if (p2p > peakSnd) {
      peakSnd = p2p;
    }

    if (ambientP2P < 0.0f) {
      ambientP2P = (float)p2p;
    }

    float limit = ambientP2P * SND_RATIO + SND_MIN_DELTA_ADC;

    bool warm = (now - bootMs) >= SND_WARMUP_MS;

    bool hit =
      warm &&
      (p2p > SND_THRESHOLD_ADC) &&
      ((float)p2p > limit);

    if (hit) {

      if (sndConsecHits < 255) {
        sndConsecHits++;
      }

      if (sndConsecHits >= SND_CONSEC_WINDOWS) {

        flagWHISTLE = true;
        soundLastMs = now;
      }

    } else {

      sndConsecHits = 0;
    }

    float alpha = hit ? SND_ALPHA_ALARM : SND_ALPHA_NORMAL;

    ambientP2P += alpha * ((float)p2p - ambientP2P);

    micMin = 4095;
    micMax = 0;

    micWinStartMs = now;
  }
}

// ========================= DEBUG ============================================

void debugTask(uint32_t now) {

#if ENABLE_DEBUG_LINE

  if (now - lastDebugMs < DEBUG_INTERVAL_MS) {
    return;
  }

  lastDebugMs = now;

  const char* mpuStr =
    (mpuState == MPU_READY) ? "OK" :
    (mpuState == MPU_CALIB) ? "CALIB" : "ABSENT";

  Serial.printf(
    "[DBG] MPU=%s | delta_g=%.3fg | threshold=%.2fg | "
    "q_cnt=%u | mic_p2p=%u | amb=%.0f\n",

    mpuStr,
    lastDeltaG,
    QUAKE_DELTA_G_THRESH,
    (unsigned)quakeConsecCount,
    (unsigned)lastMicP2P,
    (ambientP2P < 0.0f) ? 0.0f : ambientP2P
  );

#endif
}

// ========================= LoRa PAKET GÖNDERİMİ =============================

bool sendPacket(bool emergency, uint8_t evt) {

  if (!loraOK) {
    return false;
  }

  char msgId[24];

  snprintf(
    msgId,
    sizeof(msgId),
    "%s-%04lu",
    MSG_ID_PREFIX,
    (unsigned long)pktCounter
  );

  char buf[256];

  int len = snprintf(
    buf,
    sizeof(buf),

    "{\"protocol_version\":1,"
    "\"message_id\":\"%s\","
    "\"node_id\":\"%s\","
    "\"source_id\":\"%s\","
    "\"last_hop\":\"%s\","
    "\"destination\":\"GATEWAY\","
    "\"event_type\":\"%s\","
    "\"severity\":\"%s\","
    "\"ttl\":%d,"
    "\"hop_count\":0,"
    "\"acc_peak\":%.2f,"
    "\"tilt\":%.1f,"
    "\"snd_peak\":%u}",

    msgId,
    NODE_ID,
    NODE_ID,
    NODE_ID,
    eventText(evt),
    emergency ? "HIGH" : "LOW",
    MESH_TTL,
    peakDeltaG,
    currentTiltDeg,
    (unsigned)peakSnd
  );

  if (len <= 0 || len >= (int)sizeof(buf)) {

    Serial.println(F("[TX] JSON tampon hatasi."));
    return false;
  }

  if (!LoRa.beginPacket()) {
    return false;
  }

  LoRa.print(buf);
  LoRa.endPacket(true);

  ledTrigger(emergency);

  Serial.print(F("[TX] "));
  Serial.println(buf);

  pktCounter++;

  peakDeltaG = 0.0f;
  peakSnd = 0;

  return true;
}

// ========================= TX GÖREVİ ========================================

void txTask(uint32_t now) {

  // Süresi dolan alarm bayraklarını temizle
  if (flagQUAKE &&
      (now - quakeLastMs >= EMERGENCY_HOLD_MS)) {

    flagQUAKE = false;
  }

  if (flagWHISTLE &&
      (now - soundLastMs >= EMERGENCY_HOLD_MS)) {

    flagWHISTLE = false;
  }

  // Olay önceliği: QUAKE > WHISTLE > HEARTBEAT
  uint8_t evt = EVT_HEARTBEAT;

  if (flagQUAKE) {
    evt = EVT_QUAKE;
  }
  else if (flagWHISTLE) {
    evt = EVT_WHISTLE;
  }

  bool emergency = (evt != EVT_HEARTBEAT);

  bool due = false;

  if (emergency) {

    if (!prevEmergency) {
      due = true;
    }
    else if (
      evt != lastSentEvent &&
      (now - lastTxMs >= EMERGENCY_MIN_GAP_MS)
    ) {
      due = true;
    }
    else if (now - lastTxMs >= EMERGENCY_INTERVAL_MS) {
      due = true;
    }

    if (due && sendPacket(emergency, evt)) {

      lastTxMs = now;

      txEver = true;
      prevEmergency = true;

      lastSentEvent = evt;
    }

  } else {

    // HEARTBEAT gönderimi kapalı: sadece QUAKE veya WHISTLE algılandığında TX yapılır.
    prevEmergency = false;
    lastSentEvent = EVT_HEARTBEAT;
  }
}

// ========================= SETUP ============================================

void setup() {

  Serial.begin(SERIAL_BAUD);

  delay(300);

  Serial.println();
  Serial.println(F("=== NODE-1 BASLATILIYOR ==="));

  switch (esp_reset_reason()) {

    case ESP_RST_POWERON:
      Serial.println(F("[SYS] Reset: Guc acilisi"));
      break;

    case ESP_RST_BROWNOUT:
      Serial.println(F("[SYS] Reset: BROWNOUT"));
      break;

    case ESP_RST_PANIC:
      Serial.println(F("[SYS] Reset: PANIC"));
      break;

    case ESP_RST_SW:
      Serial.println(F("[SYS] Reset: Yazilim"));
      break;

    case ESP_RST_WDT:
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
      Serial.println(F("[SYS] Reset: Watchdog"));
      break;

    default:
      Serial.println(F("[SYS] Reset: Diger"));
      break;
  }

  // LED
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);

  // Mikrofon ADC
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_MIC, ADC_11db);
  pinMode(PIN_MIC, INPUT);

  // I2C
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(100000);
  Wire.setTimeOut(50);

  // LoRa SPI
  SPI.begin(
    PIN_LORA_SCK,
    PIN_LORA_MISO,
    PIN_LORA_MOSI,
    PIN_LORA_NSS
  );

  LoRa.setPins(
    PIN_LORA_NSS,
    PIN_LORA_RST,
    PIN_LORA_DIO0
  );

  loraOK = loraTryInit();

  loraLastTryMs = millis();

  // MPU doğrudan I2C başlatma
  mpuTryInit(millis());

  micWinStartMs = millis();
  bootMs = millis();

  lastDebugMs = millis();

  if (loraOK) {

    ledBootBlink();

  } else {

    digitalWrite(PIN_LED, HIGH);
    delay(1000);
    digitalWrite(PIN_LED, LOW);
  }

  Serial.println(F("[SYS] Ana dongu basliyor."));
}

// ========================= LOOP =============================================

void loop() {

  uint32_t now = millis();

  ledUpdate(now);

  mpuTask(now);

  micTask(now);

  // LoRa yeniden başlatma
  if (
    !loraOK &&
    (now - loraLastTryMs >= LORA_RETRY_MS)
  ) {

    loraLastTryMs = now;

    loraOK = loraTryInit();
  }

  txTask(now);

  debugTask(now);
}
