// Standalone Qt 5 probe for test_missing_parameter_dialog.py. No QGC or links.
#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQmlExpression>
#include <QQmlPropertyMap>
#include <QSettings>
#include <QDir>
#include <QTimer>

// Compile the actual batch functions without constructing the application.
struct QGCApplication {
    QObject *root = nullptr;
    QList<QPair<int, QString>> _missingParams;
    QTimer _missingParamsDelayedDisplayTimer;
    bool runningUnitTests() const { return false; }
    QObject *_rootQmlObject() const { return root; }
    QString applicationName() const { return "QGC"; }
    void reportMissingParameter(int componentId, const QString &name);
    void _missingParamsDisplay();
};
#include "batch.inc"

int main(int argc, char **argv)
{
    QGuiApplication app(argc, argv);
    const QString phase = argv[1];
    const QString key = "showMissingParameterDialog";
    QSettings ini("profile.ini", QSettings::IniFormat);
    QQmlPropertyMap fact;
    const bool initial = ini.value(key, true).toBool();
    fact.insert("rawValue", initial);
    fact.insert("value", initial);
    fact.insert("visible", true);
    int writes = 0;
    QObject::connect(&fact, &QQmlPropertyMap::valueChanged, [&](const QString &name, const QVariant &value) {
        if (name != "rawValue" && name != "value") qFatal("Unexpected setting");
        fact.insert(name == "value" ? "rawValue" : "value", value.toBool());
        ini.setValue(key, value.toBool());
        ++writes;
    });

    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty("preference", &fact);
    engine.load(QUrl::fromLocalFile(QDir::current().filePath("MainRootWindow.qml")));
    if (engine.rootObjects().isEmpty()) return 1;
    QObject *root = engine.rootObjects().first();
    auto check = [&](const QString &script) {
        QQmlExpression expr(qmlContext(root), root, script);
        if (!expr.evaluate().toBool() || expr.hasError())
            qFatal("%s failed: %s", qPrintable(script), qPrintable(expr.error().toString()));
    };
    QGCApplication batch;
    batch.reportMissingParameter(1, "TEST_A");
    batch.reportMissingParameter(1, "TEST_A");
    batch._missingParamsDisplay();
    if (batch._missingParams.size() != 1 || !batch._missingParamsDelayedDisplayTimer.isActive())
        qFatal("Early batch lost or duplicated");
    batch.root = root;
    batch._missingParamsDisplay();
    auto report = [&](const QString &name) {
        batch.reportMissingParameter(1, name);
        batch._missingParamsDisplay();
    };
    if (phase == "default") {
        check("preference.rawValue && openedCount === 1 && !box.checked");
        check("current.confirm(); preference.rawValue");
        report("TEST_B");
        check("box.checked = true; true");
        check("_showMessageDialog('QGC', 'normal'); ordinary === 'normal'");
        batch.reportMissingParameter(2, "TEST_B");
        report("TEST_B");
        check("openedCount === 2 && box.checked && label.text.endsWith('1:TEST_B, 2:TEST_B')");
        check("width = 375; current.title === '' && label.text.startsWith('QGC\\n')");
        check("box.parent.width + 2 * current._contentMargin <= current._maxContentWidth");
        check("width = 944; current.title === 'QGC' && box.checked && preference.rawValue");
        check("current.close(); preference.rawValue");
        report("TEST_C");
        check("openedCount === 3 && !box.checked && label.text.endsWith('1:TEST_C')");
        check("box.checked = true; preference.rawValue");
        if (writes) qFatal("Changed preference before confirmation");
        check("current.confirm(); !preference.rawValue");
        report("TEST_D");
        check("openedCount === 3");
    } else if (phase == "muted") {
        check("!preference.rawValue && openedCount === 0");
        check("_showMessageDialog('QGC', 'unrelated'); ordinary === 'unrelated'");
        check("recovery.visible && !recovery.checked");
        check("recovery.checked = true; recovery.clicked(); preference.rawValue");
        report("TEST_E");
        check("openedCount === 1 && label.text.endsWith('1:TEST_E') && !box.checked");
    } else {
        check("preference.rawValue && openedCount === 1 && !box.checked");
    }
    ini.sync();
    if (ini.status() != QSettings::NoError || writes != (phase == "restored" ? 0 : 1))
        qFatal("Unexpected preference writes");
    qInfo() << qVersion() << phase << initial << "writes" << writes;
}
