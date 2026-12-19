#include "FirmwareTextZH.h"

#include <QtCore/QDebug>
#include <QtCore/QFile>
#include <QtCore/QJsonDocument>
#include <QtCore/QJsonObject>

namespace {

QJsonObject loadCatalog(const QString &name)
{
    QFile file(QStringLiteral(":/firmware/zh_CN/") + name);
    if (!file.open(QIODevice::ReadOnly)) {
        qWarning() << "Missing firmware translations:" << file.fileName();
        return {};
    }
    const auto catalog = QJsonDocument::fromJson(file.readAll()).object();
    if (catalog.isEmpty()) {
        qWarning() << "Invalid firmware translations:" << file.fileName();
    }
    return catalog;
}

// Match the active firmware's complete string, including spacing, units and numbers.
// Unknown fields (e.g. from a newer version) are deliberately left untouched.
QString bilingual(const QString &source, const QJsonObject &catalog)
{
    const QString label = catalog.value(source).toString();
    return label.isEmpty() ? source : label + QStringLiteral(" (") + source + QLatin1Char(')');
}

} // namespace

namespace FirmwareTextZH {

bool matchesArduPilot(const QString &fileName, int major, int minor, bool offline)
{
    if (!fileName.startsWith(QStringLiteral(":/FirmwarePlugin/APM/APMParameterFactMetaData."))) {
        return false;
    }
    // The offline editor has no connected firmware. It uses a bundled reference file.
    return offline || (major >= 0 && minor >= 0 && fileName.endsWith(QStringLiteral(".%1.%2.xml").arg(major).arg(minor)));
}

bool matchesPX4Metadata(int major, int minor)
{
    // Parameter schema of the bundled PX4ParameterFactMetaData.xml, not the PX4 release.
    return major == 1 && minor == 15;
}

QString group(const QString &source)
{
    static const auto catalog = loadCatalog(QStringLiteral("Groups.json"));
    return bilingual(source, catalog);
}

QString airframe(const QString &source)
{
    static const auto catalog = loadCatalog(QStringLiteral("Airframes.json"));
    return bilingual(source, catalog);
}

QString description(const QString &source)
{
    static const auto catalog = loadCatalog(QStringLiteral("Descriptions.json"));
    return bilingual(source, catalog);
}

QString option(const QString &source)
{
    static const auto catalog = loadCatalog(QStringLiteral("Options.json"));
    // Options keep their original key first so the firmware spelling is visible in narrow fields.
    const QString label = catalog.value(source).toString();
    return label.isEmpty() ? source : source + QStringLiteral(" (") + label + QLatin1Char(')');
}

} // namespace FirmwareTextZH
