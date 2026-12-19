// Standalone test for check_fact_display.py. Link only the real Fact classes and Qt.
#include "QGCApplication.h"
#include "Fact.h"
#include "ParameterSearch.h"
#include "fact_unitless.h"
#include <QCoreApplication>
#include <QQmlContext>
#include <QQmlComponent>
#include <QRegularExpression>
#include <cassert>

static bool matches(Fact *fact, const QString &query)
{
    const ParameterSearch search(query.split(' ', Qt::SkipEmptyParts), qgcApp()->isEnhancedSimplifiedChinese());
    return search.matches(*fact);
}

int main(int argc, char **argv)
{
    QCoreApplication application(argc, argv);
    App app;
    testApp = &app;
    Fact mode(1, "FLTMODE1", FactMetaData::valueTypeInt32);
    Fact mask(1, "MASK", FactMetaData::valueTypeInt32);
    Fact fence(1, "FENCE_TYPE", FactMetaData::valueTypeInt32);
    fence.metaData()->setBitmaskInfo({"Circle", "VendorBit"}, {2, 128});
    fence.containerSetRawValue(2);
    fence.setFirmwareParameter(true);
    Fact local;
    int writes = 0;
    for (Fact *fact : {&mode, &mask, &fence, &local}) {
        QObject::connect(fact, &Fact::containerRawValueChanged, [&writes]() { ++writes; });
    }
    mode.setFirmwareParameter(true);
    mask.setFirmwareParameter(true);
    const QStringList keys{"Stabilize", "PosHold", "Custom"};
    const QVariantList values{0, 16, 42};
    mode.setEnumInfo(keys, values);
    mode.metaData()->setCategory("Standard");
    mode.metaData()->setGroup("Battery Calibration");
    local.setEnumInfo(keys, values);
    mode.metaData()->setShortDescription("Flight Mode 1");
    mode.metaData()->setLongDescription("Flight mode when pwm of Flightmode channel(FLTMODE_CH) is <= 1230");
    mask.metaData()->setBitmaskInfo({"Barometer", "Compass", "Custom", "VendorBit"}, {2, 4, 128, 256});
    mask.containerSetRawValue(2 | 128 | 256);

    app.engine.rootContext()->setContextProperty("sample", &mode);
    app.engine.rootContext()->setContextProperty("maskFact", &mask);
    QQmlComponent component(&app.engine);
    component.setData(R"(import QtQml
        QtObject {
            property string label: sample.enumStringValue
            property string summary: sample.enumOrValueString
            property string description: sample.shortDescription
            property string details: sample.longDescription
            property string option: sample.enumStrings[0]
            property string raw: sample.rawEnumStrings[0]
            property string bits: maskFact.selectedBitmaskStrings.join(",")
        })", QUrl());
    std::unique_ptr<QObject> view(component.create());
    assert(view && component.errors().isEmpty());
    for (bool enhanced : {false, true, false, true}) {
        app.enhanced = enhanced;
        app.engine.retranslate();
        const QString label = enhanced ? "Stabilize (自稳)" : "Stabilize";
        assert(view->property("label") == label && view->property("summary") == label);
        assert(view->property("option") == label && view->property("raw") == keys[0]);
        assert(view->property("description").toString().contains("飞行模式") == enhanced);
        assert(view->property("details").toString().contains("飞行模式") == enhanced);
        assert(view->property("bits") == (enhanced ? "Barometer (气压计),Custom (自定义),VendorBit" : "Barometer,Custom,VendorBit"));
        assert(mode.enumStrings() == keys && mode.enumValues() == values);
        assert(mode.enumStringValue() == keys[0] && mode.enumOrValueString() == keys[0]);
        assert(local.property("enumStrings").toStringList() == keys);
        assert(mask.bitmaskValues() == QVariantList({2, 4, 128, 256}));
        assert(mode.valueIndex(label) == 0 && mode.valueIndex("PosHold") == 1);
        assert(mode.valueIndex("missing") == -1);
        assert(matches(&mode, "飞行模式 1230") == enhanced);
        assert(matches(&mode, "FLTMODE 自稳") == enhanced);
        assert(matches(&mode, "^自稳$") == enhanced);
        assert(matches(&mode, "标准 电池校准") == enhanced);
        assert(fence.selectedBitmaskStrings().first() == (enhanced ? "Circle (圆形围栏)" : "Circle"));
        assert(fence.bitmaskStrings().last() == "VendorBit");
        assert(fence.metaData()->bitmaskStrings().first() == "Circle");
        assert(fence.rawValue().toInt() == 2);
        assert(matches(&fence, "圆形围栏") == enhanced);
        assert(!matches(&fence, "绕圈"));
        assert(matches(&mask, "罗盘") == enhanced); // Not currently selected.
        assert(matches(&mask, "^气压计$") == enhanced);
        assert(matches(&mask, "气压计(") == false);
        assert(!matches(&mode, "自稳 罗盘"));
        assert(!matches(&local, "自稳"));
        assert(!matches(&mode, "Stabilize")); // Do not broaden upstream English queries.
        assert(!matches(&mode, "Standard"));
        assert(!matches(&mask, "VendorBit"));
        mode.setFirmwareParameter(false);
        assert(!matches(&mode, "电池校准") && !matches(&mode, "标准"));
        assert(!matches(&mode, "自稳") && !matches(&mode, "飞行模式"));
        mode.setFirmwareParameter(true);
        mask.setFirmwareParameter(false);
        assert(!matches(&mask, "气压计"));
        mask.setFirmwareParameter(true);
        assert(matches(&mode, "^flight FLTMODE1") && !matches(&mode, "flight ["));
        for (int i = 0; i < keys.size(); ++i) {
            mode.containerSetRawValue(values[i]);
            mode.containerSetRawValue(values[i]);
            assert(mode.enumIndex() == i && mode.valueIndex(mode.displayEnumStringValue()) == i);
        }
        mode.containerSetRawValue(0);
        assert(writes == 0);
    }
    mode.containerSetRawValue(99);
    assert(mode.enumIndex() == 3 && mode.enumValues().last() == 99);
    mode.setEnumStringValue("missing");
    assert(writes == 0 && mode.rawValue() == 99);
    mode.setEnumStringValue(mode.displayEnumStrings()[1]);
    assert(writes == 1 && mode.rawValue() == 16);
    mode.setEnumStringValue("PosHold");
    assert(writes == 1);
    qInfo() << "Fact read, refresh, language, search and explicit write checks passed";
}
