#ifndef SLEEP_MANAGE_H
#define SLEEP_MANAGE_H

#include <stdint.h>
#include <WString.h>

String getStatusJson();
void setDeviceActive(bool active);
void enterLightSleep(uint64_t durationMicroseconds);

#endif
