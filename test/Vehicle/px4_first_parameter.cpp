#include "PX4ParameterMetaData.h"
#include <QCoreApplication>
#include <QDebug>
#include <QTemporaryFile>

static FactMetaData* lookup(PX4ParameterMetaData& parser, const QString& name)
{
    return parser.getMetaDataForFact(name, MAV_TYPE_GENERIC, FactMetaData::valueTypeInt32);
}

int main(int argc, char** argv)
{
    QCoreApplication app(argc, argv);
    QLoggingCategory::setFilterRules("*.debug=false");
    int failures = 0;
    auto check = [&](bool ok, const char* label) {
        qInfo() << (ok ? "PASS" : "FAIL") << label;
        failures += !ok;
    };

    PX4ParameterMetaData bundled;
    bundled.loadParameterFactMetaDataFile(app.arguments().at(1));
    auto first = lookup(bundled, "ctl_bw");
    check(first->name() == "ctl_bw" && first->rawDefaultValue().toInt() == 75, "bundled attributes");
    check(first->shortDescription() == "Speed controller bandwidth" &&
          first->longDescription().startsWith("Speed controller bandwidth, in Hz.") &&
          first->rawUnits() == "Hz" && first->rawMin().toInt() == 10 &&
          first->rawMax().toInt() == 250, "bundled first child fields");
    auto second = lookup(bundled, "ctl_dir");
    check(second->shortDescription() == "Reverse direction" && second->rawMin().toInt() == 0 &&
          second->rawMax().toInt() == 1, "bundled second");

    const QByteArray xml = R"xml(<parameters><version>3</version><group name="Sample">
      <parameter name="FIRST" type="INT32" default="7">
        <short_desc>Choice</short_desc><long_desc>Sample choices</long_desc>
        <min>-3</min><max>7</max><unit>Hz</unit>
        <values><value code="-3">Low</value><value code="7">High</value></values>
      </parameter>
      <parameter name="DUP" type="INT32" default="1"><short_desc>Old</short_desc></parameter>
      <parameter name="DUP" type="INT32" default="2"><short_desc>New</short_desc><min>1</min></parameter>
      <parameter name="LAST" type="INT32" default="8"><short_desc>Last</short_desc><unit>Hz</unit></parameter>
    </group></parameters>)xml";
    QTemporaryFile file;
    if (!file.open() || file.write(xml) != xml.size() || !file.flush()) {
        return 2;
    }
    file.close();
    PX4ParameterMetaData sample;
    sample.loadParameterFactMetaDataFile(file.fileName());
    auto choice = lookup(sample, "FIRST");
    check(choice->shortDescription() == "Choice" && choice->longDescription() == "Sample choices" &&
          choice->rawUnits() == "Hz" && choice->rawMin().toInt() == -3 && choice->rawMax().toInt() == 7 &&
          choice->rawDefaultValue().toInt() == 7, "synthetic first fields");
    check(choice->enumStrings() == QStringList({"Low", "High"}) &&
          choice->enumValues() == QVariantList({-3, 7}), "synthetic enum order and codes");
    auto duplicate = lookup(sample, "DUP");
    check(duplicate->shortDescription().isEmpty() && !duplicate->defaultValueAvailable() &&
          duplicate->minIsDefaultForType(), "duplicate discarded");
    auto last = lookup(sample, "LAST");
    check(last->shortDescription() == "Last" && last->rawUnits() == "Hz" &&
          last->rawDefaultValue().toInt() == 8, "after duplicate");
    qInfo() << qVersion() << failures << "failures";
    return failures ? 1 : 0;
}
