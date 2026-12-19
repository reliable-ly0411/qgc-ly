#include "Fact.h"

#include <QGuiApplication>
class QGCApplication : public QGuiApplication {
    Q_OBJECT
  public:
    using QGuiApplication::QGuiApplication;
    bool enhanced = false;
    bool isEnhancedSimplifiedChinese() const { return enhanced; }
    QGCApplication *toolbox() { return this; }
    QGCApplication *corePlugin() { return this; }
    void adjustSettingMetaData(const QString &, FactMetaData &) {}
    bool runningUnitTests() { return true; }
    void showRebootAppMessage(QString) {}
  signals:
    void languageChanged(QLocale);
};
QGCApplication *qgcApp() { return static_cast<QGCApplication *>(qApp); }
class FactValueSliderListModel : public QObject {
  public:
    FactValueSliderListModel(Fact &) {}
};

#include "probe.moc"
#include "Fact.cc"
#include "metadata.inc"
#include "moc_Fact.cpp"
#include "moc_FactMetaData.cpp"

QString FirmwareTextZH::option(const QString &s) {
    if (s == "Quad") return "Quad (四旋翼)";
    if (s == "X") return "X (X 形)";
    if (s == "H") return "H (H 形)";
    if (s == "Plus") return "Plus (十字形)";
    return s == "Compass" ? "Compass (罗盘)" : s;
}
QString FirmwareTextZH::description(const QString &s) { return s == "Battery" ? "电池 (Battery)" : s; }

#include <cassert>
int main(int argc, char **argv) {
    QGCApplication app(argc, argv);
    qmlRegisterType<Fact>("QGroundControl.FactSystem", 1, 0, "Fact");
    qmlRegisterModule("QGroundControl.Palette", 1, 0);
    qmlRegisterModule("QGroundControl.Controls", 1, 0);
    Fact fence(1, "FENCE_TYPE", FactMetaData::valueTypeInt32);
    fence.metaData()->setBitmaskInfo({"Circle", "VendorBit"}, {2, 128});
    fence._containerSetRawValue(2);
    fence.setFirmwareParameter(true);
    int fenceWrites = 0;
    QObject::connect(&fence, &Fact::_containerRawValueChanged, [&] { ++fenceWrites; });
    assert(fence.bitmaskStrings().first() == "Circle");
    Fact f;
    f.metaData()->setShortDescription("Battery");
    f.metaData()->setLongDescription("Battery");
    f.metaData()->setBitmaskInfo({"Compass"}, {2});
    f.setEnumInfo({"Other", "Compass"}, {1, 2});
    f._containerSetRawValue(2);
    int writes = 0, values = 0, raw = 0;
    QObject::connect(&f, &Fact::_containerRawValueChanged, [&] { writes++; });
    QObject::connect(&f, &Fact::valueChanged, [&] { values++; });
    QObject::connect(&f, &Fact::rawValueChanged, [&] { raw++; });
    QQmlEngine engine;
    engine.addImportPath(QDir::currentPath());

    // The card excludes Y6B and lists X before Plus, unlike the parameter.
    Fact frameClass, frameType;
    frameClass.setEnumInfo({"Undefined", "Quad"}, {0, 1});
    frameType.setEnumInfo({"Plus", "Y6B", "X", "H"}, {0, 10, 1, 3});
    frameClass._containerSetRawValue(1);
    frameType._containerSetRawValue(0);
    int frameWrites = 0;
    for (auto fact : {&frameClass, &frameType}) {
        fact->setFirmwareParameter(true);
        QObject::connect(fact, &Fact::_containerRawValueChanged, [&] { ++frameWrites; });
    }
    engine.rootContext()->setContextProperty("frameClassFact", &frameClass);
    engine.rootContext()->setContextProperty("frameTypeFact", &frameType);
    QQmlComponent card(&engine, QUrl::fromLocalFile(QDir::current().absoluteFilePath("Card.qml")));
    if (card.isError()) qFatal("%s", qPrintable(card.errorString()));
    QScopedPointer<QObject> item(card.create());
    for (bool enhanced : {false, true, false}) {
        app.enhanced = enhanced;
        emit app.languageChanged(QLocale::Chinese);
        app.processEvents();
        if (enhanced) assert(item->property("wrapped").toBool());
        assert(item->property("result").toString() == (enhanced ?
            "Quad (四旋翼);Plus;1;X (X 形)|Plus (十字形)|Vendor" : "Quad;Plus;1;X|Plus|Vendor"));
    }
    app.enhanced = true;
    emit app.languageChanged(QLocale::Chinese);
    QMetaObject::invokeMethod(item.data(), "removeType");
    assert(item->property("result").toString() == "Quad (四旋翼);Plus;1;X|Plus|Vendor");
    assert(frameWrites == 0);
    item.reset();
    app.enhanced = false;
    emit app.languageChanged(QLocale::Chinese);

    engine.rootContext()->setContextProperty("sample", &f);
    QQmlComponent c(&engine);
    c.setData(R"qml(import QtQuick 2.12
FactComboBox {
    fact: sample
    indexModel: false
    property string result: [fact.shortDescription,fact.longDescription,fact.enumStringValue,fact.enumOrValueString,fact.bitmaskStrings[0],fact.selectedBitmaskStrings[0]].join("|")
    function selectFirst() { activated(0) }
    function custom() { model = ["Own","Other"] }
}
)qml",
              QUrl::fromLocalFile(QDir::current().absoluteFilePath("page.qml")));
    if (c.isError())
        qFatal("%s", qPrintable(c.errorString()));
    QScopedPointer<QObject> box(c.create());
    auto check = [&](int index, QString label) {
        for (int j = 0; j < 5; j++)
            app.processEvents();
        auto text = box->findChild<QObject *>("label")->property("text").toString();
        qInfo() << qVersion() << box->property("result") << text << box->property("currentIndex") << writes
                << values << raw;
        assert(text == label && box->property("currentIndex").toInt() == index);
    };
    check(1, "Compass");
    app.enhanced = true;
    emit app.languageChanged(QLocale::Chinese);
    check(1, "Compass");
    assert(fence.selectedBitmaskStrings() == QStringList{"Circle (圆形围栏)"});
    assert(fence.bitmaskStrings().last() == "VendorBit");
    assert(fence.metaData()->bitmaskStrings().first() == "Circle");
    assert(fence.rawValue().toInt() == 2 && fenceWrites == 0);
    f.setFirmwareParameter(true);
    check(1, "Compass (罗盘)");
    assert(box->property("result").toString() ==
           "电池 (Battery)|电池 (Battery)|Compass (罗盘)|Compass (罗盘)|Compass (罗盘)|Compass (罗盘)");
    assert(f.enumStringValue() == "Compass" && f.enumOrValueString() == "Compass" &&
           f.valueIndex("Compass") == 1 && f.enumStrings() == f.property("rawEnumStrings").toStringList() &&
           f.metaData()->bitmaskStrings().first() == "Compass");
    app.enhanced = false;
    emit app.languageChanged(QLocale::Chinese);
    assert(fence.selectedBitmaskStrings() == QStringList{"Circle"});
    check(1, "Compass");
    assert(box->property("result").toString() == "Battery|Battery|Compass|Compass|Compass|Compass");
    app.enhanced = true;
    emit app.languageChanged(QLocale::Chinese);
    check(1, "Compass (罗盘)");
    f.setFirmwareParameter(false);
    check(1, "Compass");
    f.setFirmwareParameter(true);
    check(1, "Compass (罗盘)");
    f.setEnumInfo({"Compass", "Other"}, {2, 1});
    check(0, "Compass (罗盘)");
    assert(!writes && !values && !raw);
    f._containerSetRawValue(1);
    check(1, "Other");
    f._containerSetRawValue(7);
    check(2, "Unknown: 7");
    f._containerSetRawValue(1);
    check(1, "Other");
    assert(!writes);
    QMetaObject::invokeMethod(box.data(), "selectFirst");
    check(0, "Compass (罗盘)");
    assert(writes == 1 && f.rawValue().toInt() == 2);
    f.setEnumStringValue("Other");
    check(1, "Other");
    f.setEnumStringValue("Compass (罗盘)");
    check(0, "Compass (罗盘)");
    assert(f.valueIndex("Compass (罗盘)") == -1);
    f.setEnumInfo({"Compass", "Other"}, {2, 1});
    QMetaObject::invokeMethod(box.data(), "custom");
    check(0, "Own");
    assert(writes == 3);

    // Duplicate display text cannot be used to pick an arbitrary index.
    f.setEnumInfo({"Compass", "Compass"}, {1, 2});
    f.setEnumStringValue("Compass (罗盘)");
    assert(writes == 3 && f.rawValue().toInt() == 2);
    f.setEnumInfo({"Compass (罗盘)", "Compass"}, {1, 2});
    f.setEnumStringValue("Compass (罗盘)");
    assert(writes == 4 && f.rawValue().toInt() == 1);
}
