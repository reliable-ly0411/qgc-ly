#pragma once

#include "UnitsSettings.h"
#include "SettingsManager.h"

// The unitless fixtures must never access global unit preferences.
SettingsManager *SettingsManager::instance() { abort(); }
UnitsSettings *SettingsManager::unitsSettings() const { abort(); }
Fact *UnitsSettings::areaUnits() { abort(); }
Fact *UnitsSettings::speedUnits() { abort(); }
Fact *UnitsSettings::horizontalDistanceUnits() { abort(); }
Fact *UnitsSettings::verticalDistanceUnits() { abort(); }
Fact *UnitsSettings::temperatureUnits() { abort(); }
Fact *UnitsSettings::weightUnits() { abort(); }
