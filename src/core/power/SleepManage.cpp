#include <esp_sleep.h>
#include "SleepManage.h"

// Shared application state. Changing it leaves the radio and CPU awake.
enum DeviceStatus { ACTIVE, INACTIVE };
static DeviceStatus currentStatus = ACTIVE;

String getStatusJson() {
  String status = (currentStatus == ACTIVE) ? "active" : "inactive";
  return "{\"status\":\"" + status + "\"}";
}

void setDeviceActive(bool active) {
  currentStatus = active ? ACTIVE : INACTIVE;
}

void enterLightSleep(uint64_t durationMicroseconds) {
  esp_sleep_enable_timer_wakeup(durationMicroseconds);
  esp_light_sleep_start();
}
