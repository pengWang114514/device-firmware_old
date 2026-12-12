#include <WebServer.h>
#include "LightManage.h"

extern WebServer server;  // defined in src/core/http/HttpManage.cpp

void registerLightRoutes() {
  analogReadResolution(12);
  server.on("/api/light", HTTP_GET, []() {
    // Voltage divider on GPIO2: raw ADC count, not calibrated lux.
    const int raw = analogRead(2);
    server.send(200, "application/json", String("{\"light_raw\":") + raw + "}");
  });
}
