#include <WebServer.h>
#include "LedManage.h"

extern WebServer server;  // defined in src/core/http/HttpManage.cpp

// GPIO of an external LED (e.g. 4); -1 = no external LED, only the onboard RGB LED (RGB@IO8 on the ESP32-C6 board)
const int EXT_LED_PIN = -1;
const uint8_t RGB_LEVEL = 40;  // onboard RGB LED brightness, 0-255

bool ledOn = false;

void applyLed() {
#ifdef RGB_BUILTIN
  uint8_t v = ledOn ? RGB_LEVEL : 0;
  rgbLedWrite(RGB_BUILTIN, v, v, v);
#endif
  if (EXT_LED_PIN >= 0) {
    digitalWrite(EXT_LED_PIN, ledOn ? HIGH : LOW);
  }
}

String getLedJson() {
  return String("{\"led\":\"") + (ledOn ? "on" : "off") + "\"}";
}

void setLed(bool on) {
  ledOn = on;
  applyLed();
}

void sendLedJson() {
  server.send(200, "application/json", getLedJson());
}

void handleGetLed() { sendLedJson(); }

void handleLedOn() {
  setLed(true);
  sendLedJson();
}

void handleLedOff() {
  setLed(false);
  sendLedJson();
}

void setupLed() {
  if (EXT_LED_PIN >= 0) {
    pinMode(EXT_LED_PIN, OUTPUT);
  }
  applyLed();
}

void registerLedRoutes() {
  server.on("/api/led", HTTP_GET, handleGetLed);       // status
  server.on("/api/led/on", HTTP_POST, handleLedOn);    // allumer
  server.on("/api/led/off", HTTP_POST, handleLedOff);  // eteindre
}
