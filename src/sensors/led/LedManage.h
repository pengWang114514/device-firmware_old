#ifndef LED_MANAGE_H
#define LED_MANAGE_H

#include <WString.h>

String getLedJson();
void setLed(bool on);
void setupLed();
void registerLedRoutes();

#endif
