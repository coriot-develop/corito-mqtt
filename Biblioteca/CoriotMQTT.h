#ifndef CORIOT_MQTT_H
#define CORIOT_MQTT_H

#include <Arduino.h>
#include <Client.h>
#include <PubSubClient.h>

typedef void (*CoriotMessageCallback)(char* topic,
                                      uint8_t* payload,
                                      unsigned int length);

class CoriotMQTT {
 public:
  CoriotMQTT(Client& networkClient,
             const char* mqttHost = "emqx.coriotlab.co",
             uint16_t mqttPort = 1883,
             const char* clientId = "arduino-mqtt-client");

  void setCredentials(const char* username, const char* password);
  void setReconnectInterval(unsigned long intervalMs);

  bool begin();
  void loop();
  bool connected();

  bool publish(const char* topic, const char* payload, bool retained = false);
  bool publish(const char* topic, const String& payload, bool retained = false);
  void setMessageCallback(CoriotMessageCallback callback);
  bool subscribe(const char* topic, uint8_t qos = 1);
  bool unsubscribe();

 private:
  bool connectMQTT();

  const char* _mqttHost;
  uint16_t _mqttPort;
  const char* _clientId;
  const char* _mqttUsername;
  const char* _mqttPassword;
  unsigned long _reconnectIntervalMs;
  unsigned long _lastReconnectAttemptMs;
  String _subscriptionTopic;
  uint8_t _subscriptionQos;
  CoriotMessageCallback _messageCallback;

  PubSubClient _mqttClient;
};

#endif
