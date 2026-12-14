#include "PX4AirframeLoader.h"
#include "AirframeComponentAirframes.h"
#include "FirmwareTextZH.h"

namespace AppSettings { constexpr int EnhancedSimplifiedChinese = 10000; }
class AirframeComponentController {
public:
    QString airframeLabel(const QString& source, int language) const;
};
#include "label.inc"

int main(int argc, char** argv)
{
    QCoreApplication app(argc, argv);
    QTemporaryDir settings;
    if (!settings.isValid()) {
        return 2;
    }
    QSettings::setDefaultFormat(QSettings::IniFormat);
    QSettings::setPath(QSettings::IniFormat, QSettings::UserScope, settings.path());
    QCoreApplication::setOrganizationName("Test");
    QLoggingCategory::setFilterRules("*.debug=false");
    if (!QResource::registerResource("data.rcc")) {
        return 2;
    }
    const QString test = app.arguments().at(1);
    const bool translated = app.arguments().at(2).toInt();
    const bool bundled = test == "bundled" || test == "unit";
    const QString cache = PX4AirframeLoader::aiframeMetaDataFile();
    if (!QDir::cleanPath(cache).startsWith(settings.path() + '/')) {
        return 3;
    }
    if (QFileInfo("cache.xml").size()) {
        QDir().mkpath(QFileInfo(cache).path());
        if (test == "cache-link") {
            if (!QFile::link(QFileInfo("cache.xml").absoluteFilePath(), cache)) return 3;
        } else if (!QFile::copy("cache.xml", cache)) {
            return 3;
        }
    }

    AirframeComponentController controller;
    const bool before = controller.airframeLabel("Airship", 10000) == "Airship";
    PX4AirframeLoader::loadAirframeMetaData();
    auto group = AirframeComponentAirframes::get().value("Airship");
    if (!group || group->name != "Airship" || group->rgAirframeInfo.isEmpty()) {
        return 4;
    }
    const auto& items = group->rgAirframeInfo;
    const bool original = items.first()->name == "Cloudship" && items.first()->autostartId == (bundled ? 2507 : 91)
        && (bundled || (items.size() == 2 && items.last()->name == "Cloudship custom" && items.last()->autostartId == 17));
    const auto groupText = controller.airframeLabel(group->name, 10000);
    const auto itemText = controller.airframeLabel(items.first()->name, 10000);
    const bool labels = groupText == (translated ? "飞艇 (Airship)" : "Airship")
        && itemText == (translated ? "云飞艇 (Cloudship)" : "Cloudship")
        && controller.airframeLabel("Cloudship custom", 10000) == "Cloudship custom"
        && controller.airframeLabel("Airship", 31) == "Airship";
    // The table is process-wide. Changing the cache after loading must not change its provenance.
    QFile::remove(cache);
    PX4AirframeLoader::loadAirframeMetaData();
    const bool stable = AirframeComponentAirframes::get().value("Airship") == group
        && controller.airframeLabel("Airship", 10000) == groupText;
    qInfo() << test << before << original << labels << stable << groupText << itemText;
    AirframeComponentAirframes::clear();
    return before && original && labels && stable ? 0 : 1;
}
