/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#pragma once

#include "../FirmwarePlugin/PX4/px4_custom_mode.h"

#include <QCoreApplication>
#include <QStringList>

namespace PX4JoystickMode
{
namespace Detail
{
struct Mode {
    quint32 id;
    const char* sourceTitle;
    const char* legacyChineseTitle;
};

constexpr quint32 customMode(quint32 mainMode, quint32 subMode = 0)
{
    return (mainMode << 16) | (subMode << 24);
}

// The two shipped Chinese catalogs used the same PX4 titles for these modes.
// Keep those spellings readable even when a later catalog changes the display.
inline constexpr Mode modes[] = {
    { customMode(PX4_CUSTOM_MAIN_MODE_MANUAL),        "Manual",         "手动Manual" },
    { customMode(PX4_CUSTOM_MAIN_MODE_STABILIZED),    "Stabilized",     "自稳Stabilized" },
    { customMode(PX4_CUSTOM_MAIN_MODE_ACRO),          "Acro",           "特技Acro" },
    { customMode(PX4_CUSTOM_MAIN_MODE_RATTITUDE),     "Rattitude",      "半自稳Rattitude" },
    { customMode(PX4_CUSTOM_MAIN_MODE_ALTCTL),        "Altitude",       "高度" },
    { customMode(PX4_CUSTOM_MAIN_MODE_OFFBOARD),      "Offboard",       "板外Offboard" },
    { customMode(PX4_CUSTOM_MAIN_MODE_POSCTL),        "Position",       "定点Position" },
    { customMode(PX4_CUSTOM_MAIN_MODE_AUTO, PX4_CUSTOM_SUB_MODE_AUTO_LOITER),   "Hold",           "等待" },
    { customMode(PX4_CUSTOM_MAIN_MODE_AUTO, PX4_CUSTOM_SUB_MODE_AUTO_MISSION),  "Mission",        "任务" },
    { customMode(PX4_CUSTOM_MAIN_MODE_AUTO, PX4_CUSTOM_SUB_MODE_AUTO_RTL),      "Return",         "返航Return" },
    { customMode(PX4_CUSTOM_MAIN_MODE_AUTO, PX4_CUSTOM_SUB_MODE_AUTO_PRECLAND), "Precision Land", "精准降落" },
    { customMode(PX4_CUSTOM_MAIN_MODE_AUTO, PX4_CUSTOM_SUB_MODE_AUTO_FOLLOW_TARGET), "Follow Me", "跟随Follow Me" },
};

inline const Mode* modeForTitle(const QString& title)
{
    const Mode* match = nullptr;
    for (const Mode& mode : modes) {
        if (title == QLatin1String(mode.sourceTitle) ||
            title == QString::fromUtf8(mode.legacyChineseTitle) ||
            title == QCoreApplication::translate("PX4FirmwarePlugin", mode.sourceTitle)) {
            if (match) {
                return nullptr;
            }
            match = &mode;
        }
    }
    return match;
}
} // namespace Detail

inline QString canonicalTitle(const QString& title)
{
    const auto* mode = Detail::modeForTitle(title);
    return mode ? QString::fromLatin1(mode->sourceTitle) : QString();
}

inline QString titleForAction(const QString& action, const QStringList& availableTitles)
{
    const auto* assigned = Detail::modeForTitle(action);
    if (!assigned) {
        return {};
    }

    QString result;
    for (const QString& title : availableTitles) {
        const auto* offered = Detail::modeForTitle(title);
        if (offered && offered->id == assigned->id) {
            if (!result.isEmpty()) {
                return {};
            }
            result = title;
        }
    }
    return result;
}
} // namespace PX4JoystickMode
