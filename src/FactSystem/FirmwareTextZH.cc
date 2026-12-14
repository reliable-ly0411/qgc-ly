#include "FirmwareTextZH.h"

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
    return bilingual(source, catalog);
}

} // namespace FirmwareTextZH
