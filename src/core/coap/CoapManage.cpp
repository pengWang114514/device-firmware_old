#include <WiFiUdp.h>
#include <coap-simple.h>
#include "CoapManage.h"
#include "../power/SleepManage.h"
#include "../../sensors/led/LedManage.h"
#include "../../sensors/light/LightManage.h"

static WiFiUDP udp;
static Coap coap(udp);

static void sendJson(CoapPacket &packet, IPAddress ip, int port,
                     COAP_RESPONSE_CODE code, const String &body) {
  coap.sendResponse(ip, port, packet.messageid, body.c_str(), body.length(),
                    code, COAP_APPLICATION_JSON, packet.token, packet.tokenlen);
}

using Action = String (*)();

// The library stores one callback per path, so dispatch both methods here.
static void addRoute(const char *path, Action get, Action post = nullptr) {
  coap.server([get, post](CoapPacket &packet, IPAddress ip, int port) {
    if (packet.code == COAP_GET && get) {
      sendJson(packet, ip, port, COAP_CONTENT, get());
    } else if (packet.code == COAP_POST && post) {
      sendJson(packet, ip, port, COAP_CHANGED, post());
    } else {
      sendJson(packet, ip, port, COAP_METHOD_NOT_ALLOWED, "{\"error\":\"method not allowed\"}");
    }
  }, path);
}

void setupCoapServer() {
  addRoute("api/core/sleep", getStatusJson, []() {
    setDeviceActive(false);
    return getStatusJson();
  });
  addRoute("api/core/wakeup", getStatusJson, []() {
    setDeviceActive(true);
    return getStatusJson();
  });
  addRoute("api/light", getLight);
  addRoute("api/led", getLedJson);
  addRoute("api/led/on", nullptr, []() {
    setLed(true);
    return getLedJson();
  });
  addRoute("api/led/off", nullptr, []() {
    setLed(false);
    return getLedJson();
  });
  coap.start(COAP_DEFAULT_PORT);
}

void handleCoapClient() {
  coap.loop();
}
