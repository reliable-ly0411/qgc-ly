#pragma once

#include <QtCore/QString>

// Display only. Firmware metadata, option ordering and identifiers remain unchanged.
namespace FirmwareTextZH
{
QString group(const QString &source);
QString airframe(const QString &source);
QString description(const QString &source);
QString option(const QString &source);
}
