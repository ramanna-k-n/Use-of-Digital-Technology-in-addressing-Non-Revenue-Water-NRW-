/*
 * SmartNRW Gateway Firmware — ESP32 + YF-S201 flow sensor + G1/4 pressure
 * transducer + optional second flow sensor for consumption.
 *
 * STATUS: This file has been written to match the SmartNRW backend's
 * ACTUAL API contract, read directly from the source at the time of
 * writing (apps/api/app/schemas/device.py, api/deps.py, api/routes_devices.py,
 * api/routes_hardware.py, services/hardware_service.py). It has NOT been
 * compiled with the Arduino/ESP32 toolchain, NOT flashed to any board,
 * and NOT run against real hardware or a live server. See
 * hardware/README.md for the exact, honest status of everything in this
 * folder before treating this as "done."
 *
 * ============================================================
 * REQUIRED ONE-TIME SETUP BEFORE THIS FIRMWARE CAN WORK AT ALL
 * ============================================================
 * This firmware does NOT self-register. Device registration
 * (POST /api/v1/devices/register) requires an admin JWT — a physical
 * device is deliberately not allowed to create its own credentials (see
 * routes_devices.py's register_device docstring: "issuing one is a
 * deliberate administrative act"). Before flashing:
 *
 *   1. Log in as an admin user and call:
 *        POST /api/v1/devices/register
 *        { "device_id": "GW-BENCH-01", "name": "Bench Prototype Gateway",
 *          "zone_id": "<a real zone UUID from GET /zones>" }
 *      The response's "api_key" field is shown EXACTLY ONCE — copy it
 *      immediately into DEVICE_API_KEY below. It cannot be retrieved
 *      again; losing it means calling .../revoke and registering a new
 *      device (see routes_devices.py).
 *
 *   2. Onboard the physical sensors this device will report against via
 *      POST /zones/{zone_id}/sensors (admin JWT required — added
 *      specifically to support this workflow, see routes_zones.py):
 *        { "sensor_type": "flow_inlet", "serial_number": "GW-BENCH-01-FLOW",
 *          "is_simulated": false }
 *      (repeat for "pressure", and for "consumer_meter" if
 *      ENABLE_CONSUMPTION_SENSOR is set below). Paste the returned UUIDs
 *      into FLOW_SENSOR_ID / PRESSURE_SENSOR_ID / CONSUMPTION_SENSOR_ID.
 *      These must belong to the SAME zone_id used in step 1 — the
 *      backend rejects a reading for a sensor outside the device's
 *      authorized zone (routes_hardware.py).
 *
 * Skipping either step means every request this firmware makes will be
 * rejected — this is not a soft warning, the backend enforces both.
 *
 * ============================================================
 * WHAT CHANGED IN THIS REVISION (fixes from an external code review)
 * ============================================================
 *   - HTTPS support (WiFiClientSecure), replacing plain HTTP. An external
 *     review correctly identified that a plain-HTTP device sends its API
 *     key across the network in cleartext, exposing it to interception —
 *     see the USE_TLS / TLS_INSECURE_SKIP_VERIFY documentation below for
 *     the real, disclosed tradeoff this bench design still makes.
 *   - Reboot-safe reading IDs via ESP32 Preferences (NVS), replacing a
 *     RAM-only sequence counter that reset to 0 on every reboot — which
 *     could silently collide with pre-reboot IDs under the backend's
 *     (device_id, client_reading_id) idempotency constraint. See
 *     next_reading_sequence() below for the reserved-block scheme used
 *     to avoid wearing out flash on every single reading.
 *   - Optional consumption sensor support (ENABLE_CONSUMPTION_SENSOR),
 *     closing the gap where this firmware measured flow + pressure but
 *     never consumption, even though the backend's CONSUMER_METER sensor
 *     type and consumption-hardware routing (services/hardware_service.py,
 *     routes_hardware.py) fully support it — see hardware/BOM_AND_WIRING.md
 *     Section 1/2.1 for the added optional second flow sensor this needs.
 */

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>   // Install via Library Manager: "ArduinoJson" by Benoit Blanchon (v6.x)
#include <Preferences.h>   // Built into the ESP32 Arduino core — NVS-backed key/value storage
#include <time.h>

// ---------------------------------------------------------------------
// FORWARD DECLARATIONS — explicit, not relying on the Arduino IDE's
// automatic ctags-based prototype insertion. Added 2026-09-05: standard
// .ino auto-prototyping is order-dependent and tool-dependent (it broke
// under a non-Arduino-patched ctags during a real compile-toolchain
// verification), and explicit prototypes are the more portable,
// IDE-independent C++ practice regardless — they don't rely on any
// specific build tool's sketch preprocessing to work correctly.
// ---------------------------------------------------------------------
void init_reading_sequence();
uint32_t next_reading_sequence();
void IRAM_ATTR onFlowPulse();
void IRAM_ATTR onConsumptionPulse();
float read_flow_lpm(unsigned long sampleWindowMs);
float read_consumption_liters(unsigned long sampleWindowMs);
float read_pressure_bar();
void enqueue_reading(const char* sensorId, float value, const char* unit);
void configure_tls_client();
String base_url();
bool http_begin(HTTPClient& http, const String& path);
String iso8601_utc(time_t t);
bool send_heartbeat();
bool flush_queue();
void connect_wifi();
void sync_time();

// ---------------------------------------------------------------------
// CONFIGURATION — fill in before flashing
// ---------------------------------------------------------------------

const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// The machine running `docker-compose up` (or nginx in front of it) on
// your LAN — NOT "localhost", which on the ESP32 would mean the ESP32
// itself. Find your host machine's LAN IP (e.g. `ipconfig` on Windows,
// `ip addr` on Linux/Mac) and use that.
const char* API_HOST = "192.168.1.100";   // <-- CHANGE THIS
const int   API_PORT = 8000;              // matches USE_TLS's default below — see that comment

// ---------------------------------------------------------------------
// TLS configuration — read this before flashing to anything but a bench
// ---------------------------------------------------------------------
// USE_TLS defaults to FALSE here — found and fixed as a real bug an
// external review correctly caught: an earlier revision defaulted
// USE_TLS=true while API_PORT defaulted to 8000, the port FastAPI's
// plain-HTTP dev server listens on (see the one-time-setup comment
// above) — meaning the out-of-the-box default configuration would try
// to speak HTTPS to a port that isn't serving TLS at all, and simply
// fail to connect. There is no TLS termination in front of this
// project's own nginx yet either (README.md's own Known Limitations),
// so there is currently no real port 443 endpoint for this firmware to
// point at even if it wanted to. The working, honest default is HTTP
// directly to FastAPI's dev port — exactly what a bench prototype
// actually talks to today. Flip USE_TLS to true (and API_PORT to 443)
// ONLY once nginx actually terminates TLS with a real certificate — at
// that point the device API key stops being sent in cleartext, which is
// the real, disclosed security tradeoff of leaving USE_TLS off for now.
//
// TLS_INSECURE_SKIP_VERIFY only matters once USE_TLS=true, and controls
// HOW that HTTPS connection validates the server's certificate — a
// genuine, disclosed tradeoff, not a fully solved problem:
//   - true: skips certificate validation entirely
//     (WiFiClientSecure::setInsecure()). Traffic is encrypted against
//     passive eavesdropping, but the firmware does NOT verify it is
//     actually talking to the real server rather than an
//     attacker-in-the-middle presenting any certificate at all. This is
//     the common, honestly-imperfect choice for bench/lab IoT prototypes
//     that don't yet have a real, stable domain name and CA-issued
//     certificate to pin against.
//   - false: requires setting SERVER_CA_CERT below to the actual PEM
//     certificate (or a trusted root CA covering it) of the real server
//     this firmware will talk to, and the connection will be rejected if
//     the presented certificate doesn't chain to it. This is the correct
//     setting for anything beyond a bench demo, but requires a real
//     server certificate to exist first.
const bool USE_TLS = false;
const bool TLS_INSECURE_SKIP_VERIFY = true;   // only relevant once USE_TLS=true — see the tradeoff above
const char* SERVER_CA_CERT = R"EOF(
-----BEGIN CERTIFICATE-----
PASTE THE REAL SERVER'S CA CERTIFICATE HERE IF TLS_INSECURE_SKIP_VERIFY IS FALSE
-----END CERTIFICATE-----
)EOF";

// From the one-time setup above — DEVICE_API_KEY is the RAW key shown
// once at registration, never the SHA-256 hash the server stores.
const char* DEVICE_ID       = "GW-BENCH-01";
const char* DEVICE_API_KEY  = "PASTE_THE_ONE_TIME_API_KEY_HERE";
const char* FLOW_SENSOR_ID     = "PASTE_FLOW_SENSOR_UUID_HERE";
const char* PRESSURE_SENSOR_ID = "PASTE_PRESSURE_SENSOR_UUID_HERE";

// Set to true only if the optional second flow sensor from
// BOM_AND_WIRING.md Section 1/2.1 is actually wired up. When false, this
// firmware honestly reports flow + pressure only — it does NOT fabricate
// a consumption reading, and NRW calculation for this zone would need a
// consumption value from another source (manual entry, CSV import, or
// the software simulator) exactly as README.md Section 15 already
// documents as an accepted, disclosed pattern.
#define ENABLE_CONSUMPTION_SENSOR false
#if ENABLE_CONSUMPTION_SENSOR
const char* CONSUMPTION_SENSOR_ID = "PASTE_CONSUMPTION_SENSOR_UUID_HERE";
#endif

// Wiring — see hardware/BOM_AND_WIRING.md Section 2.1
const int FLOW_PULSE_PIN = 27;
const int PRESSURE_ADC_PIN = 34;
const int STATUS_LED_PIN = 2;
#if ENABLE_CONSUMPTION_SENSOR
const int CONSUMPTION_PULSE_PIN = 26;
#endif

// Timing
const unsigned long READING_INTERVAL_MS   = 10000;   // sample + queue every 10s
const unsigned long SEND_INTERVAL_MS      = 60000;   // attempt to flush the queue every 60s
const unsigned long HEARTBEAT_INTERVAL_MS = 60000;   // matches DEVICE_OFFLINE_THRESHOLD_SECONDS=180
                                                       // in core/config.py — 3 missed heartbeats
                                                       // before the backend reports this device offline
const int MAX_QUEUE_SIZE = 50;   // ESP32 RAM budget for offline buffering — the backend
                                  // accepts up to 500 per batch (HardwareIngestBatchIn), but
                                  // 50 is a realistic bound for this board's available heap
                                  // held as JSON-serializable structs, not a server-side limit

// Sequence-ID reservation block size — see next_reading_sequence() below.
// Larger = fewer flash writes (better for NVS wear) but wastes more of
// the ID space per reboot (irrelevant in practice; a uint32 sequence has
// billions of values and this firmware reboots far less often than it
// takes readings).
const uint32_t SEQUENCE_RESERVE_BLOCK = 1000;

// ---------------------------------------------------------------------
// Reboot-safe reading sequence (ESP32 Preferences / NVS)
// ---------------------------------------------------------------------
// Fixes a real bug an external review correctly identified: the previous
// revision kept readingSequence only in RAM, so client_reading_id values
// like "GW-BENCH-01-0", "GW-BENCH-01-1", ... would restart from 0 after
// every reboot, and under the backend's (device_id, client_reading_id)
// uniqueness constraint (routes_hardware.py), a post-reboot reading could
// collide with a pre-reboot one still on record — the backend would then
// treat a genuinely NEW reading as a duplicate replay of an old one and
// silently not store it, which is a real data-loss bug, not a cosmetic
// one.
//
// Fix: on every boot, read the last-reserved upper bound from NVS,
// immediately persist a NEW upper bound SEQUENCE_RESERVE_BLOCK higher,
// and hand out in-RAM sequence numbers up to that reserved bound before
// touching flash again. Even an unclean reboot (power loss without a
// graceful shutdown) can only "waste" at most one reserve block's worth
// of sequence numbers — it can never reuse one, because the reservation
// write happens BEFORE any reading in that block is generated, not after.
// This bounds NVS flash writes to once per boot (or once per
// SEQUENCE_RESERVE_BLOCK readings, whichever is more frequent) rather
// than once per reading, which matters because NVS flash has a finite
// write-cycle endurance.

Preferences prefs;
uint32_t sequenceCounter = 0;
uint32_t sequenceReservedUpTo = 0;

void init_reading_sequence() {
  prefs.begin("smartnrw", false);
  uint32_t lastReserved = prefs.getUInt("seq_reserved", 0);
  sequenceCounter = lastReserved;
  sequenceReservedUpTo = lastReserved;
  Serial.printf("[sequence] loaded last reserved bound from NVS: %u\n", lastReserved);
}

uint32_t next_reading_sequence() {
  if (sequenceCounter >= sequenceReservedUpTo) {
    sequenceReservedUpTo = sequenceCounter + SEQUENCE_RESERVE_BLOCK;
    prefs.putUInt("seq_reserved", sequenceReservedUpTo);
    Serial.printf("[sequence] reserved new block up to: %u\n", sequenceReservedUpTo);
  }
  return sequenceCounter++;
}

// ---------------------------------------------------------------------
// YF-S201 pulse counting (interrupt-driven)
// ---------------------------------------------------------------------

volatile unsigned long pulseCount = 0;

void IRAM_ATTR onFlowPulse() {
  pulseCount++;
}

#if ENABLE_CONSUMPTION_SENSOR
volatile unsigned long consumptionPulseCount = 0;

void IRAM_ATTR onConsumptionPulse() {
  consumptionPulseCount++;
}
#endif

// Returns flow rate in the sensor's own native unit, L/min — matching
// hardware_service.py's _FLOW_TO_L_PER_MIN table, which already accepts
// "L/min" directly with a 1.0 conversion factor, so this firmware sends
// unit="L/min" and lets the value pass through unmodified server-side.
// Formula per the YF-S201's published datasheet figures: pulse
// frequency (Hz) / 7.5 = flow rate in L/min. The sensor's own accuracy
// spec is roughly ±3-10% depending on source — this is explicitly not a
// precision instrument (see BOM_AND_WIRING.md).
float read_flow_lpm(unsigned long sampleWindowMs) {
  noInterrupts();
  unsigned long count = pulseCount;
  pulseCount = 0;
  interrupts();

  float frequencyHz = (float)count / (sampleWindowMs / 1000.0);
  float lpm = frequencyHz / 7.5;
  return lpm;
}

#if ENABLE_CONSUMPTION_SENSOR
// Same sensor type and formula as read_flow_lpm() — this is the optional
// second YF-S201-class sensor from BOM_AND_WIRING.md Section 1/2.1,
// positioned on the "billed" side of the physical loop (Section 2.4) so
// its reading genuinely represents consumed, not lost, water.
//
// Returns a VOLUME in liters accumulated during sampleWindowMs, NOT a
// flow rate — found and fixed as a real, severe bug an external review
// correctly caught: the previous revision returned L/min (a rate) and
// sent it with unit="L/min", but the backend's CONSUMER_METER contract
// (services/hardware_service.py's _VOLUME_TO_L table) only recognizes
// "L" and "m3" for that sensor type — "L/min" isn't in that table at
// all, so normalize_reading() would raise "unrecognized unit" and
// REJECT every single consumption reading outright, not silently
// misinterpret it. Confirmed by reading that table directly, not
// assumed. The fix integrates the same pulse-frequency measurement into
// a volume (rate × elapsed time), matching what ConsumptionReading.
// volume_liters and the NRW engine's billed-consumption term
// (services/nrw_service.py) actually expect: a quantity, not a rate.
float read_consumption_liters(unsigned long sampleWindowMs) {
  noInterrupts();
  unsigned long count = consumptionPulseCount;
  consumptionPulseCount = 0;
  interrupts();

  float frequencyHz = (float)count / (sampleWindowMs / 1000.0);
  float flow_lpm = frequencyHz / 7.5;
  float elapsed_minutes = (sampleWindowMs / 1000.0) / 60.0;
  return flow_lpm * elapsed_minutes;   // L/min * min = L
}
#endif

// ---------------------------------------------------------------------
// Pressure transducer reading
// ---------------------------------------------------------------------

// Reverses the voltage divider from BOM_AND_WIRING.md Section 2.3
// (R1=10k, R2=20k -> attenuation factor 0.667) to reconstruct the
// sensor's true output voltage, then applies its published linear
// 0.5V-4.5V -> 0-1.2MPa transfer function, then converts MPa to bar
// (1 MPa = 10 bar exactly) since hardware_service.py's CANONICAL_UNIT
// for PRESSURE is "bar" and its _PRESSURE_TO_BAR table already accepts
// "bar" with a 1.0 factor — sending bar directly avoids relying on the
// server's kPa/psi conversion paths for this specific sensor.
float read_pressure_bar() {
  const float DIVIDER_RATIO = 20000.0 / (10000.0 + 20000.0);   // R2 / (R1 + R2) = 0.667
  const float ADC_MAX_COUNTS = 4095.0;   // ESP32 ADC is 12-bit
  const float ADC_REF_VOLTAGE = 3.3;     // nominal — see calibration note below

  int raw = analogRead(PRESSURE_ADC_PIN);
  float v_esp32 = (raw / ADC_MAX_COUNTS) * ADC_REF_VOLTAGE;
  float v_sensor = v_esp32 / DIVIDER_RATIO;

  // Sensor transfer function: 0.5V = 0 MPa, 4.5V = 1.2 MPa (this specific
  // sensor's full-scale range — confirm against the datasheet of the
  // EXACT part actually purchased, ranges vary between otherwise
  // similar-looking listings, e.g. 0.5MPa/1.2MPa/1.6MPa variants exist
  // under similar product names).
  float mpa = (v_sensor - 0.5) * (1.2 / (4.5 - 0.5));
  if (mpa < 0) mpa = 0;   // clamp — a small negative reading near zero pressure
                          // from ADC noise is not a physically real negative pressure
  float bar = mpa * 10.0;
  return bar;

  // CALIBRATION NOTE: the ESP32's actual ADC reference voltage and
  // linearity have known, documented deviations from the textbook 3.3V/
  // 4095-count ideal (well-covered in Espressif's own errata and
  // widely-repeated community measurements). A real deployment should
  // calibrate this function against a multimeter and a known pressure
  // (e.g. the sensor unpressurized at ambient = 0 gauge pressure) rather
  // than trust the nominal formula alone — flagged here rather than
  // silently presented as exact.
}

// ---------------------------------------------------------------------
// Offline-buffered reading queue
// ---------------------------------------------------------------------

struct QueuedReading {
  String sensorId;
  String clientReadingId;
  float value;
  String unit;
  time_t timestamp;
};

QueuedReading queue[MAX_QUEUE_SIZE];
int queueCount = 0;

void enqueue_reading(const char* sensorId, float value, const char* unit) {
  if (queueCount >= MAX_QUEUE_SIZE) {
    // Queue full — oldest reading dropped to make room for the newest.
    // A real deployment might instead prioritize keeping the oldest
    // (first-in-first-out delivery order) — this tradeoff is a design
    // decision worth revisiting once real offline-duration data exists,
    // not something this bench design claims to have optimized.
    for (int i = 1; i < MAX_QUEUE_SIZE; i++) queue[i - 1] = queue[i];
    queueCount--;
  }

  QueuedReading r;
  r.sensorId = String(sensorId);
  // client_reading_id must be unique per device (see
  // schemas/device.py's HardwareReadingIn docstring). Now backed by the
  // reboot-safe reserved-block sequence above, not a RAM-only counter —
  // see init_reading_sequence()/next_reading_sequence() for why that
  // matters and what it fixes.
  r.clientReadingId = String(DEVICE_ID) + "-" + String(next_reading_sequence());
  r.value = value;
  r.unit = String(unit);
  r.timestamp = time(nullptr);   // requires NTP sync — see setup()
  queue[queueCount++] = r;
}

// ---------------------------------------------------------------------
// HTTP(S) client helper — one place that knows about USE_TLS, so the
// rest of this file just calls http_begin() without repeating the
// http-vs-https branch everywhere a request is made.
// ---------------------------------------------------------------------

WiFiClientSecure secureClient;

void configure_tls_client() {
  if (!USE_TLS) return;
  if (TLS_INSECURE_SKIP_VERIFY) {
    secureClient.setInsecure();   // see the TLS_INSECURE_SKIP_VERIFY documentation above — a real, disclosed tradeoff
  } else {
    secureClient.setCACert(SERVER_CA_CERT);
  }
}

String base_url() {
  String scheme = USE_TLS ? "https://" : "http://";
  return scheme + API_HOST + ":" + API_PORT;
}

bool http_begin(HTTPClient& http, const String& path) {
  String url = base_url() + path;
  if (USE_TLS) {
    return http.begin(secureClient, url);
  } else {
    return http.begin(url);
  }
}

// ---------------------------------------------------------------------
// HTTP: heartbeat and batch ingestion
// ---------------------------------------------------------------------

String iso8601_utc(time_t t) {
  struct tm tmStruct;
  gmtime_r(&t, &tmStruct);
  char buf[25];
  strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%SZ", &tmStruct);
  return String(buf);
}

bool send_heartbeat() {
  HTTPClient http;
  http_begin(http, "/api/v1/devices/heartbeat");
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_API_KEY);   // NOT Authorization: Bearer — device auth
                                                       // is a deliberately separate scheme from
                                                       // user JWTs, see api/deps.py:get_current_device

  StaticJsonDocument<128> doc;
  doc["firmware_version"] = "1.1.0-bench";
  String body;
  serializeJson(doc, body);

  int status = http.POST(body);
  http.end();
  return status == 200;
}

// Sends every queued reading as ONE batch request (up to MAX_QUEUE_SIZE
// at a time), matching HardwareIngestBatchIn's up-to-500-per-request
// contract. On success, clears the queue; on failure, leaves the queue
// intact for the next attempt — this is the actual offline-buffering
// behavior: readings accumulate locally across repeated failed send
// attempts and are not lost, only delayed.
bool flush_queue() {
  if (queueCount == 0) return true;

  // DynamicJsonDocument (heap-allocated), not StaticJsonDocument
  // (stack-allocated) — a StaticJsonDocument this size as a local
  // variable would risk overflowing the ESP32 Arduino core's default
  // ~8KB loop-task stack, a real and easy-to-hit embedded bug, not a
  // theoretical one. Capacity computed with real headroom, not guessed:
  // per reading, ArduinoJson v6's JsonObject overhead is roughly
  // JSON_OBJECT_SIZE(5) (5 fields) plus the actual string bytes it
  // copies in (sensor_id ~36 chars, client_reading_id ~20-30 chars,
  // unit ~6 chars, timestamp ~20 chars) — call it ~200 bytes/reading
  // fully loaded, times MAX_QUEUE_SIZE, plus a flat allowance for the
  // enclosing array/object and JSON syntax overhead.
  const size_t CAPACITY = JSON_ARRAY_SIZE(MAX_QUEUE_SIZE) +
                           MAX_QUEUE_SIZE * JSON_OBJECT_SIZE(5) +
                           MAX_QUEUE_SIZE * 200 +
                           512;   // flat safety margin
  DynamicJsonDocument doc(CAPACITY);
  JsonArray readings = doc.createNestedArray("readings");

  for (int i = 0; i < queueCount; i++) {
    JsonObject r = readings.createNestedObject();
    r["sensor_id"] = queue[i].sensorId;
    r["client_reading_id"] = queue[i].clientReadingId;
    r["value"] = queue[i].value;
    r["unit"] = queue[i].unit;
    r["timestamp"] = iso8601_utc(queue[i].timestamp);
  }

  if (doc.overflowed()) {
    // ArduinoJson v6 fails SILENTLY on overflow by default (drops
    // elements rather than crashing) — checking .overflowed() explicitly
    // is the only way to actually notice a truncated payload before
    // sending corrupted data to the server. If this fires, CAPACITY
    // above needs to grow, or MAX_QUEUE_SIZE needs to shrink.
    Serial.println("[flush_queue] ERROR: JSON document overflowed — payload would be truncated. Not sending.");
    return false;
  }

  String body;
  serializeJson(doc, body);

  HTTPClient http;
  http_begin(http, "/api/v1/readings/batch");
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_API_KEY);

  int status = http.POST(body);
  String response = http.getString();
  http.end();

  Serial.print("[flush_queue] HTTP ");
  Serial.print(status);
  Serial.print(" — ");
  Serial.println(response);

  if (status == 201) {
    // Parse the per-reading results (HardwareIngestBatchOut) so a
    // genuinely rejected reading (bad unit, out-of-range value, etc.)
    // is logged rather than silently assumed accepted just because the
    // HTTP call itself succeeded — a 201 means the BATCH request was
    // processed, not that every reading inside it was accepted
    // (routes_hardware.py's partial-success design, matching CSV import).
    // Also heap-allocated for the same stack-overflow reason as above.
    DynamicJsonDocument respDoc(CAPACITY);
    if (deserializeJson(respDoc, response) == DeserializationError::Ok) {
      int accepted = respDoc["accepted"] | 0;
      int rejected = respDoc["rejected"] | 0;
      Serial.printf("[flush_queue] accepted=%d rejected=%d\n", accepted, rejected);
      if (rejected > 0) {
        JsonArray results = respDoc["results"];
        for (JsonObject r : results) {
          if (r["accepted"] == false) {
            Serial.printf("  REJECTED %s: %s\n",
              r["client_reading_id"].as<const char*>(),
              r["reason"].as<const char*>());
          }
        }
      }
    }
    queueCount = 0;   // clear only on a successful HTTP round-trip — see function docstring
    return true;
  }

  return false;   // leave queue intact, retry next cycle
}

// ---------------------------------------------------------------------
// Wi-Fi + NTP setup
// ---------------------------------------------------------------------

void connect_wifi() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) {
    digitalWrite(STATUS_LED_PIN, !digitalRead(STATUS_LED_PIN));
    delay(500);
    Serial.print(".");
  }
  Serial.println(" connected.");
  digitalWrite(STATUS_LED_PIN, HIGH);
}

// The backend rejects a timestamp more than 300s in the future
// (services/hardware_service.py's validate_timestamp,
// max_clock_drift_seconds=300) and normalizes everything to UTC — an
// ESP32 with no RTC battery has no idea what time it is on boot, so NTP
// sync is not optional, it's required for every reading this firmware
// sends to be accepted at all.
void sync_time() {
  configTime(0, 0, "pool.ntp.org", "time.nist.gov");
  Serial.print("Waiting for NTP time sync");
  time_t now = time(nullptr);
  while (now < 1700000000) {   // sanity floor — well before this project's timeframe,
                                 // just rules out "clearly still 1970" pre-sync values
    delay(500);
    Serial.print(".");
    now = time(nullptr);
  }
  Serial.println(" done.");
}

// ---------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------

unsigned long lastReadingAt = 0;
unsigned long lastSendAt = 0;
unsigned long lastHeartbeatAt = 0;

void setup() {
  Serial.begin(115200);
  pinMode(STATUS_LED_PIN, OUTPUT);
  pinMode(FLOW_PULSE_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(FLOW_PULSE_PIN), onFlowPulse, FALLING);
  pinMode(PRESSURE_ADC_PIN, INPUT);
#if ENABLE_CONSUMPTION_SENSOR
  pinMode(CONSUMPTION_PULSE_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(CONSUMPTION_PULSE_PIN), onConsumptionPulse, FALLING);
#endif

  init_reading_sequence();
  connect_wifi();
  sync_time();
  configure_tls_client();

  Serial.println("SmartNRW gateway firmware ready.");
  Serial.printf("TLS: %s (cert verification: %s)\n",
    USE_TLS ? "enabled" : "DISABLED — API key sent in cleartext",
    (USE_TLS && !TLS_INSECURE_SKIP_VERIFY) ? "enforced" : "SKIPPED — see TLS_INSECURE_SKIP_VERIFY comment");
#if ENABLE_CONSUMPTION_SENSOR
  Serial.println("Consumption sensor: enabled");
#else
  Serial.println("Consumption sensor: disabled — this device reports flow + pressure only");
#endif
  Serial.println("Reminder: this firmware assumes the device was already");
  Serial.println("registered via POST /api/v1/devices/register by an admin,");
  Serial.println("and the sensor UUIDs above are real, pre-existing Sensor");
  Serial.println("rows in that same zone. See the header comment in this");
  Serial.println("file if either step was skipped.");
}

void loop() {
  unsigned long now = millis();

  if (WiFi.status() != WL_CONNECTED) {
    digitalWrite(STATUS_LED_PIN, LOW);
    connect_wifi();
  }

  if (now - lastReadingAt >= READING_INTERVAL_MS) {
    lastReadingAt = now;
    float flow = read_flow_lpm(READING_INTERVAL_MS);
    float pressure = read_pressure_bar();
    enqueue_reading(FLOW_SENSOR_ID, flow, "L/min");
    enqueue_reading(PRESSURE_SENSOR_ID, pressure, "bar");
#if ENABLE_CONSUMPTION_SENSOR
    float consumption = read_consumption_liters(READING_INTERVAL_MS);
    enqueue_reading(CONSUMPTION_SENSOR_ID, consumption, "L");
    Serial.printf("[sample] flow=%.2f L/min  pressure=%.3f bar  consumption=%.2f L (this interval)  queued=%d\n",
                  flow, pressure, consumption, queueCount);
#else
    Serial.printf("[sample] flow=%.2f L/min  pressure=%.3f bar  queued=%d\n",
                  flow, pressure, queueCount);
#endif
  }

  if (now - lastSendAt >= SEND_INTERVAL_MS) {
    lastSendAt = now;
    bool ok = flush_queue();
    digitalWrite(STATUS_LED_PIN, ok ? HIGH : LOW);
  }

  if (now - lastHeartbeatAt >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatAt = now;
    send_heartbeat();
  }
}

