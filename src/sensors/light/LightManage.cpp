#include <WebServer.h>
#include "LightManage.h"

extern WebServer server;  // defined in src/core/http/HttpManage.cpp

String getLight() {
  // Voltage divider on GPIO2: raw ADC count, not calibrated lux.
  const int raw = analogRead(2);
  return String("{\"light_raw\":") + raw + "}";
}

void registerLightRoutes() {
  analogReadResolution(12);
  server.on("/api/light", HTTP_GET, []() {
    server.send(200, "application/json", getLight());
  });
}
