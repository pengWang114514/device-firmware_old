#include <Arduino.h>
#include <mqtt_client.h>
#include <atomic>
#include "MqttManage.h"
#include "../../sensors/led/LedManage.h"
#include "../../sensors/light/LightManage.h"

namespace {
constexpr char light[] = "esp32_01/light";
constexpr char command[] = "esp32_01/led/command";
constexpr char status[] = "esp32_01/led/status";
esp_mqtt_client_handle_t client = nullptr;
QueueHandle_t commands = nullptr;
std::atomic<bool> connected{false};

// ESP-MQTT runs in a separate task. Only the Arduino loop touches the LED.
void onEvent(void *, esp_event_base_t, int32_t id, void *data) {
  auto event = static_cast<esp_mqtt_event_handle_t>(data);
  switch (id) {
    case MQTT_EVENT_CONNECTED:
      connected = true;
      if (esp_mqtt_client_subscribe(client, command, 1) < 0)
        Serial.println("MQTT subscribe failed");
      break;
    case MQTT_EVENT_DISCONNECTED:
      connected = false;
      break;
    case MQTT_EVENT_DATA: {
      // Only accept complete, non-retained commands for this device.
      if (event->retain || event->current_data_offset != 0 ||
          event->data_len != event->total_data_len ||
          event->topic_len != sizeof(command) - 1 ||
          memcmp(event->topic, command, sizeof(command) - 1) != 0) return;
      bool on = event->data_len == 2 && memcmp(event->data, "ON", 2) == 0;
      if (!on && !(event->data_len == 3 && memcmp(event->data, "OFF", 3) == 0)) return;
      if (xQueueSend(commands, &on, 0) != pdTRUE)
        Serial.println("MQTT command queue full");
      break;
    }
  }
}

void sendJson(const char *topic, const String &body, int qos) {
  if (esp_mqtt_client_enqueue(client, topic, body.c_str(), body.length(),
                              qos, false, true) < 0)
    Serial.println("MQTT enqueue failed");
}
}

void setupMqtt(const char *uri) {
  esp_mqtt_client_config_t config{};
  config.broker.address.uri = uri;
  commands = xQueueCreate(8, sizeof(bool));
  if (!commands) {
    Serial.println("MQTT queue allocation failed");
    return;
  }
  client = esp_mqtt_client_init(&config);
  if (!client ||
      esp_mqtt_client_register_event(client, MQTT_EVENT_ANY, onEvent, nullptr) != ESP_OK ||
      esp_mqtt_client_start(client) != ESP_OK) {
    Serial.println("MQTT startup failed");
    if (client) esp_mqtt_client_destroy(client);
    client = nullptr;
    vQueueDelete(commands);
    commands = nullptr;
  }
}

void handleMqtt() {
  if (!client) return;
  bool on;
  if (xQueueReceive(commands, &on, 0) == pdTRUE) {
    setLed(on);
    sendJson(status, getLedJson(), 1);
  }
  static uint32_t last = 0;
  const uint32_t now = millis();
  if (connected && now - last >= 1000) {
    last = now;
    sendJson(light, getLight(), 0);
  }
}
