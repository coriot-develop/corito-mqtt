#include "CoriotMQTT.h"

CoriotMQTT::CoriotMQTT(Client& networkClient,
                       const char* mqttHost,
                       uint16_t mqttPort,
                       const char* clientId)
    : _mqttHost(mqttHost),
      _mqttPort(mqttPort),
      _clientId(clientId),
      _mqttUsername(nullptr),
      _mqttPassword(nullptr),
      _reconnectIntervalMs(5000),
      _lastReconnectAttemptMs(0),
      _subscriptionTopic(),
      _subscriptionQos(1),
      _messageCallback(nullptr),
      _mqttClient(networkClient) {}

void CoriotMQTT::setCredentials(const char* username, const char* password) {
  _mqttUsername = username;
  _mqttPassword = password;
}

void CoriotMQTT::setReconnectInterval(unsigned long intervalMs) {
  _reconnectIntervalMs = intervalMs;
}

bool CoriotMQTT::begin() {
  _mqttClient.setServer(_mqttHost, _mqttPort);
  _mqttClient.setKeepAlive(60);
  _mqttClient.setBufferSize(1024);
  if (_messageCallback != nullptr) {
    _mqttClient.setCallback(_messageCallback);
  }

  return connectMQTT();
}

void CoriotMQTT::loop() {
  if (!_mqttClient.connected()) {
    if (millis() - _lastReconnectAttemptMs >= _reconnectIntervalMs) {
      _lastReconnectAttemptMs = millis();
      connectMQTT();
    }
    return;
  }

  _mqttClient.loop();
}

bool CoriotMQTT::connected() {
  return _mqttClient.connected();
}

bool CoriotMQTT::publish(const char* topic,
                         const char* payload,
                         bool retained) {
  if (!connected() && !connectMQTT()) {
    Serial.println("[CoriotMQTT] No se pudo publicar: MQTT desconectado.");
    return false;
  }

  bool result = _mqttClient.publish(topic, payload, retained);
  if (!result) {
    Serial.println("[CoriotMQTT] Error al publicar el mensaje.");
  }
  return result;
}

void CoriotMQTT::setMessageCallback(CoriotMessageCallback callback) {
  _messageCallback = callback;
  _mqttClient.setCallback(callback);
}

bool CoriotMQTT::subscribe(const char* topic, uint8_t qos) {
  if (topic == nullptr || strlen(topic) == 0 || qos > 1) {
    return false;
  }
  _subscriptionTopic = topic;
  _subscriptionQos = qos;
  if (!connected() && !connectMQTT()) {
    return false;
  }
  return _mqttClient.subscribe(_subscriptionTopic.c_str(), _subscriptionQos);
}

bool CoriotMQTT::unsubscribe() {
  if (_subscriptionTopic.isEmpty()) {
    return true;
  }
  const bool result = !connected() ||
                      _mqttClient.unsubscribe(_subscriptionTopic.c_str());
  if (result) {
    _subscriptionTopic = "";
  }
  return result;
}

bool CoriotMQTT::publish(const char* topic,
                         const String& payload,
                         bool retained) {
  return publish(topic, payload.c_str(), retained);
}

bool CoriotMQTT::connectMQTT() {
  if (_mqttClient.connected()) {
    return true;
  }

  Serial.print("[CoriotMQTT] Conectando al broker ");
  Serial.print(_mqttHost);
  Serial.print(":");
  Serial.println(_mqttPort);

  bool result;
  if (_mqttUsername != nullptr && strlen(_mqttUsername) > 0) {
    result = _mqttClient.connect(_clientId, _mqttUsername, _mqttPassword);
  } else {
    result = _mqttClient.connect(_clientId);
  }

  if (result) {
    Serial.println("[CoriotMQTT] MQTT conectado.");
    if (!_subscriptionTopic.isEmpty() &&
        !_mqttClient.subscribe(_subscriptionTopic.c_str(), _subscriptionQos)) {
      Serial.println("[CoriotMQTT] No se pudo restaurar la suscripción.");
    }
  } else {
    Serial.print("[CoriotMQTT] Falló MQTT. Estado: ");
    Serial.println(_mqttClient.state());
  }
  return result;
}
