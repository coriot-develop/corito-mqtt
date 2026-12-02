#include <ArduinoJson.h>
#include <Preferences.h>
#include <WiFi.h>
#include <time.h>

#include "CoriotMQTT.h"

// Ejemplo ESP32 exclusivo para comandos de temporizadores CORIOT.
const char* WIFI_SSID = "NOMBRE_DE_TU_WIFI";
const char* WIFI_PASSWORD = "CLAVE_DE_TU_WIFI";
const char* MQTT_HOST = "emqx.coriotlab.co";
const uint16_t MQTT_PORT = 1883;
const char* APPLICATION_CODE = "A7F3C9";
const char* PUMP_CODE = "PUMP-01";
const uint8_t PUMP_PIN = 26;

const size_t MAX_TIMERS = 12;
const char* TIMEZONE_RULE = "COT5";  // America/Bogota, sin horario de verano.

struct TimerConfig {
  bool used = false;
  String timerId;
  bool enabled = false;
  uint16_t startMinute = 0;
  uint32_t intervalSeconds = 0;
  uint32_t durationSeconds = 0;
  bool days[7] = {false, false, false, false, false, false, false};
  int32_t lastOccurrenceKey = -1;
};

WiFiClient networkClient;
CoriotMQTT mqtt(networkClient, MQTT_HOST, MQTT_PORT, "esp32-coriot-commands");
Preferences preferences;
TimerConfig timers[MAX_TIMERS];
String commandsTopic;
String responseTopic;
unsigned long pumpOffAtMs = 0;
bool pumpOn = false;

void saveTimers();
void handleCommand(char* topic, uint8_t* payload, unsigned int length);

void publishResponse(const char* commandId, const char* status) {
  JsonDocument response;
  response["protocol_version"] = 1;
  response["command_id"] = commandId;
  response["pump_code"] = PUMP_CODE;
  response["status"] = status;
  response["timestamp"] = static_cast<int64_t>(time(nullptr));
  String body;
  serializeJson(response, body);
  mqtt.publish(responseTopic.c_str(), body);
}

int findTimer(const String& timerId) {
  for (size_t i = 0; i < MAX_TIMERS; ++i) {
    if (timers[i].used && timers[i].timerId == timerId) return i;
  }
  return -1;
}

int freeTimer() {
  for (size_t i = 0; i < MAX_TIMERS; ++i) {
    if (!timers[i].used) return i;
  }
  return -1;
}

bool parseStartTime(const char* value, uint16_t& result) {
  if (value == nullptr || strlen(value) != 5 || value[2] != ':') return false;
  const int hour = (value[0] - '0') * 10 + value[1] - '0';
  const int minute = (value[3] - '0') * 10 + value[4] - '0';
  if (hour < 0 || hour > 23 || minute < 0 || minute > 59) return false;
  result = hour * 60 + minute;
  return true;
}

bool applyUpsert(JsonDocument& command) {
  const char* timerId = command["timer_id"];
  const char* startTime = command["start_time"];
  if (timerId == nullptr || startTime == nullptr ||
      !command["enabled"].is<bool>() ||
      !command["duration_seconds"].is<uint32_t>() ||
      !command["days_of_week"].is<JsonArray>()) {
    return false;
  }
  const uint32_t duration = command["duration_seconds"];
  const uint32_t interval = command["interval_seconds"] | 0;
  uint16_t startMinute;
  if (duration == 0 || !parseStartTime(startTime, startMinute)) return false;

  bool selectedDays[7] = {false, false, false, false, false, false, false};
  size_t dayCount = 0;
  for (JsonVariant dayValue : command["days_of_week"].as<JsonArray>()) {
    if (!dayValue.is<int>()) return false;
    const int day = dayValue.as<int>();
    if (day < 1 || day > 7 || selectedDays[day - 1]) return false;
    selectedDays[day - 1] = true;
    ++dayCount;
  }
  if (dayCount == 0) return false;

  int index = findTimer(timerId);
  if (index < 0) index = freeTimer();
  if (index < 0) return false;
  TimerConfig& timer = timers[index];
  timer.used = true;
  timer.timerId = timerId;
  timer.enabled = command["enabled"];
  timer.startMinute = startMinute;
  timer.intervalSeconds = interval;
  timer.durationSeconds = duration;
  timer.lastOccurrenceKey = -1;
  memcpy(timer.days, selectedDays, sizeof(selectedDays));
  saveTimers();
  return true;
}

bool applyDelete(JsonDocument& command) {
  const char* timerId = command["timer_id"];
  if (timerId == nullptr) return false;
  const int index = findTimer(timerId);
  if (index >= 0) timers[index] = TimerConfig();
  saveTimers();  // Eliminar un timer inexistente también es idempotente.
  return true;
}

void handleCommand(char* topic, uint8_t* payload, unsigned int length) {
  if (commandsTopic != topic) return;
  JsonDocument command;
  if (deserializeJson(command, payload, length) != DeserializationError::Ok) {
    Serial.println("[Commands] JSON inválido; no existe command_id confiable.");
    return;
  }
  const char* commandId = command["command_id"];
  const char* action = command["action"];
  const char* pumpCode = command["pump_code"];
  if (commandId == nullptr || action == nullptr || pumpCode == nullptr) return;

  publishResponse(commandId, "received");
  if (strcmp(pumpCode, PUMP_CODE) != 0) {
    publishResponse(commandId, "rejected");
    return;
  }
  const bool applied = strcmp(action, "upsert") == 0
                           ? applyUpsert(command)
                           : strcmp(action, "delete") == 0
                                 ? applyDelete(command)
                                 : false;
  publishResponse(commandId, applied ? "applied" : "rejected");
}

void saveTimers() {
  JsonDocument document;
  JsonArray items = document.to<JsonArray>();
  for (const TimerConfig& timer : timers) {
    if (!timer.used) continue;
    JsonObject item = items.add<JsonObject>();
    item["timer_id"] = timer.timerId;
    item["enabled"] = timer.enabled;
    item["start_minute"] = timer.startMinute;
    item["interval_seconds"] = timer.intervalSeconds;
    item["duration_seconds"] = timer.durationSeconds;
    JsonArray days = item["days"].to<JsonArray>();
    for (size_t day = 0; day < 7; ++day) {
      if (timer.days[day]) days.add(day + 1);
    }
  }
  String stored;
  serializeJson(document, stored);
  preferences.putString("timers", stored);
}

void loadTimers() {
  const String stored = preferences.getString("timers", "[]");
  JsonDocument document;
  if (deserializeJson(document, stored) != DeserializationError::Ok) return;
  size_t index = 0;
  for (JsonObject item : document.as<JsonArray>()) {
    if (index >= MAX_TIMERS) break;
    TimerConfig& timer = timers[index++];
    timer.used = true;
    timer.timerId = item["timer_id"].as<String>();
    timer.enabled = item["enabled"] | false;
    timer.startMinute = item["start_minute"] | 0;
    timer.intervalSeconds = item["interval_seconds"] | 0;
    timer.durationSeconds = item["duration_seconds"] | 0;
    for (int day : item["days"].as<JsonArray>()) {
      if (day >= 1 && day <= 7) timer.days[day - 1] = true;
    }
  }
}

void runTimers() {
  struct tm localTime;
  if (!getLocalTime(&localTime, 10)) return;
  const int weekday = localTime.tm_wday == 0 ? 7 : localTime.tm_wday;
  const uint32_t secondsNow = localTime.tm_hour * 3600UL +
                              localTime.tm_min * 60UL + localTime.tm_sec;
  for (TimerConfig& timer : timers) {
    if (!timer.used || !timer.enabled || !timer.days[weekday - 1]) continue;
    const uint32_t startSeconds = timer.startMinute * 60UL;
    if (secondsNow < startSeconds) continue;
    const uint32_t elapsed = secondsNow - startSeconds;
    const uint32_t occurrence = timer.intervalSeconds > 0
                                    ? elapsed / timer.intervalSeconds
                                    : 0;
    const uint32_t scheduled = startSeconds +
                               occurrence * timer.intervalSeconds;
    if (timer.intervalSeconds == 0 && elapsed >= 60) continue;
    if (secondsNow - scheduled >= 2) continue;
    const int32_t occurrenceKey = localTime.tm_yday * 86400L + scheduled;
    if (timer.lastOccurrenceKey == occurrenceKey) continue;
    timer.lastOccurrenceKey = occurrenceKey;
    digitalWrite(PUMP_PIN, HIGH);
    pumpOn = true;
    pumpOffAtMs = millis() + timer.durationSeconds * 1000UL;
    Serial.printf("[Timer] %s ON por %lu segundos\n",
                  timer.timerId.c_str(), timer.durationSeconds);
  }
  if (pumpOn && static_cast<int32_t>(millis() - pumpOffAtMs) >= 0) {
    digitalWrite(PUMP_PIN, LOW);
    pumpOn = false;
    Serial.println("[Timer] Actuador OFF");
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PUMP_PIN, OUTPUT);
  digitalWrite(PUMP_PIN, LOW);
  preferences.begin("coriot", false);
  loadTimers();

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) delay(500);
  configTzTime(TIMEZONE_RULE, "pool.ntp.org", "time.nist.gov");

  commandsTopic = "coriot/" + String(APPLICATION_CODE) + "/commands";
  responseTopic = "coriot/" + String(APPLICATION_CODE) + "/command-response";
  mqtt.setMessageCallback(handleCommand);
  mqtt.begin();
  mqtt.subscribe(commandsTopic.c_str(), 1);
}

void loop() {
  mqtt.loop();
  runTimers();
  delay(10);
}
