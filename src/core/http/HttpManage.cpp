#include <WebServer.h>
#include "HttpManage.h"
#include "../power/SleepManage.h"

WebServer server(80);

enum DeviceStatus { ACTIVE, INACTIVE };
DeviceStatus currentStatus = ACTIVE;

void sendStatusJson() {
  String status = (currentStatus == ACTIVE) ? "active" : "inactive";
  server.send(200, "application/json", "{\"status\":\"" + status + "\"}");
}

void handleGetSleep() { sendStatusJson(); }
void handlePostSleep() {
  currentStatus = INACTIVE;
  sendStatusJson();
}

void handleGetWakeup() { sendStatusJson(); }
void handlePostWakeup() {
  currentStatus = ACTIVE;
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
