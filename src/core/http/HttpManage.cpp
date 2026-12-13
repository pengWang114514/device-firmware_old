#include <WebServer.h>
#include "HttpManage.h"
#include "../power/SleepManage.h"

WebServer server(80);

void sendStatusJson() {
  server.send(200, "application/json", getStatusJson());
}

void handleGetSleep() { sendStatusJson(); }
void handlePostSleep() {
  setDeviceActive(false);
  sendStatusJson();
}

void handleGetWakeup() { sendStatusJson(); }
void handlePostWakeup() {
  setDeviceActive(true);
  sendStatusJson();
}

void setupHttpServer() {
  server.on("/api/core/sleep", HTTP_GET, handleGetSleep);
  server.on("/api/core/sleep", HTTP_POST, handlePostSleep);
  server.on("/api/core/wakeup", HTTP_GET, handleGetWakeup);
  server.on("/api/core/wakeup", HTTP_POST, handlePostWakeup);
  server.begin();
}

void handleHttpClient() {
  server.handleClient();
}
