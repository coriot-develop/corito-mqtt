#include <WiFi.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <time.h>

#include "CoriotMQTT.h"

// Instala "PubSubClient" y "ArduinoJson" desde el gestor de bibliotecas.
const char* WIFI_SSID = "NOMBRE_DE_TU_WIFI";
const char* WIFI_PASSWORD = "CLAVE_DE_TU_WIFI";

const char* MQTT_HOST = "emqx.coriotlab.co";
const uint16_t MQTT_PORT = 1883;
// Copia el código que la plataforma muestra al crear la aplicación.
const char* APPLICATION_CODE = "PEGA_AQUI_EL_CODIGO_DE_APLICACION";
// Debe coincidir con el código del dispositivo registrado en esa aplicación.
const char* DEVICE_CODE = "SENSOR-001";
const char* DATA_TYPE = "agua_calidad";
const unsigned long PUBLISH_INTERVAL_MS = 10000;

WiFiClient networkClient;
CoriotMQTT mqtt(
    networkClient, MQTT_HOST, MQTT_PORT, "esp32-coriot-sensor");

String telemetryTopic;
Preferences preferences;
uint32_t bootId = 0;
unsigned long lastPublishMs = 0;
uint32_t messageCounter = 0;

bool waitForUtcTime() {
  configTime(0, 0, "pool.ntp.org", "time.nist.gov");
  Serial.print("Sincronizando hora UTC");
  for (int attempt = 0; attempt < 30; ++attempt) {
    if (time(nullptr) > 1700000000) {
      Serial.println(" OK");
      return true;
    }
    delay(500);
    Serial.print(".");
  }
  Serial.println(" no disponible");
  return false;
}

bool publishTelemetry() {
  JsonDocument document;
  document["protocol_version"] = 1;
  document["boot_id"] = bootId;
  document["message_counter"] = messageCounter++;
  document["device_code"] = DEVICE_CODE;
  document["timestamp"] = static_cast<int64_t>(time(nullptr));

  JsonObject measurements = document["measurements"].to<JsonObject>();
  // Reemplaza estos valores por las lecturas reales de tus sensores.
  measurements["water_ph"] = 7.21;
  measurements["water_turb"] = 11.4;

  String payload;
  serializeJson(document, payload);
  if (!mqtt.publish(telemetryTopic.c_str(), payload)) {
    return false;
  }

  Serial.print("Publicado en ");
  Serial.print(telemetryTopic);
  Serial.print(": ");
  Serial.println(payload);
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(500);

  preferences.begin("coriot", false);
  bootId = preferences.getUInt("boot_id", 0) + 1;
  preferences.putUInt("boot_id", bootId);
  preferences.end();

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Conectando al WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  Serial.print("WiFi conectado. IP: ");
  Serial.println(WiFi.localIP());

  if (!waitForUtcTime()) {
    Serial.println("No se publicará hasta disponer de una hora UTC válida.");
  }

  telemetryTopic = String("coriot/") + APPLICATION_CODE + "/" + DATA_TYPE;
  Serial.print("Tópico de telemetría: ");
  Serial.println(telemetryTopic);

  mqtt.begin();
}

void loop() {
  // Es necesario llamar loop() continuamente para mantener la conexión.
  mqtt.loop();

  const unsigned long now = millis();
  if (mqtt.connected() && time(nullptr) > 1700000000 &&
      now - lastPublishMs >= PUBLISH_INTERVAL_MS) {
    lastPublishMs = now;
    publishTelemetry();
  }
}
