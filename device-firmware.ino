// device-firmware: entry point of the Arduino sketch.
// The Arduino IDE compiles every .cpp under src/ by itself,
// so only headers are included here (never .cpp files).
#include "secrets.h"  // WIFI_SSID / WIFI_PASSWORD, not committed (see secrets.example.h)
#include "src/core/wifi/WifiManage.h"
#include "src/core/http/HttpManage.h"
#include "src/core/coap/CoapManage.h"
#if __has_include("mqtt.local.h")
#include "mqtt.local.h"
#include "src/core/mqtt/MqttManage.h"
#endif
#include "src/sensors/led/LedManage.h"
#include "src/sensors/light/LightManage.h"

void setup() {
  Serial.begin(115200);

  connectWifi(WIFI_SSID, WIFI_PASSWORD);
  setupLed();
  registerLedRoutes();
  registerLightRoutes();
  setupHttpServer();
  setupCoapServer();
#ifdef MQTT_BROKER_URI
  setupMqtt(MQTT_BROKER_URI);
#endif
}

void loop() {
  handleHttpClient();
  handleCoapClient();
#ifdef MQTT_BROKER_URI
  handleMqtt();
#endif
}
