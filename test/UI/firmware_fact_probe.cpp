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

QString FirmwareTextZH::option(const QString &s) { return s == "Compass" ? "罗盘 (Compass)" : s; }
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
    assert(fence.selectedBitmaskStrings() == QStringList{"圆形围栏 (Circle)"});
    assert(fence.bitmaskStrings().last() == "VendorBit");
    assert(fence.metaData()->bitmaskStrings().first() == "Circle");
    assert(fence.rawValue().toInt() == 2 && fenceWrites == 0);
    f.setFirmwareParameter(true);
    check(1, "罗盘 (Compass)");
    assert(box->property("result").toString() ==
           "电池 (Battery)|电池 (Battery)|罗盘 (Compass)|罗盘 (Compass)|罗盘 (Compass)|罗盘 (Compass)");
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
    check(1, "罗盘 (Compass)");
    f.setFirmwareParameter(false);
    check(1, "Compass");
    f.setFirmwareParameter(true);
    check(1, "罗盘 (Compass)");
    f.setEnumInfo({"Compass", "Other"}, {2, 1});
    check(0, "罗盘 (Compass)");
    assert(!writes && !values && !raw);
    f._containerSetRawValue(1);
    check(1, "Other");
    f._containerSetRawValue(7);
    check(2, "Unknown: 7");
    f._containerSetRawValue(1);
    check(1, "Other");
    assert(!writes);
    QMetaObject::invokeMethod(box.data(), "selectFirst");
    check(0, "罗盘 (Compass)");
    assert(writes == 1 && f.rawValue().toInt() == 2);
    f.setEnumStringValue("Other");
    check(1, "Other");
    f.setEnumStringValue("罗盘 (Compass)");
    check(0, "罗盘 (Compass)");
    assert(f.valueIndex("罗盘 (Compass)") == -1);
    f.setEnumInfo({"Compass", "Other"}, {2, 1});
    QMetaObject::invokeMethod(box.data(), "custom");
    check(0, "Own");
    assert(writes == 3);

    // Duplicate display text cannot be used to pick an arbitrary index.
    f.setEnumInfo({"Compass", "Compass"}, {1, 2});
    f.setEnumStringValue("罗盘 (Compass)");
    assert(writes == 3 && f.rawValue().toInt() == 2);
    f.setEnumInfo({"罗盘 (Compass)", "Compass"}, {1, 2});
    f.setEnumStringValue("罗盘 (Compass)");
    assert(writes == 4 && f.rawValue().toInt() == 1);
}
