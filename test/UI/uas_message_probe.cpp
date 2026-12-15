// Built by check_uas_messages.py with no vehicle, settings store or link backend.
#include <QClipboard>
#include <QDebug>
#include <QQmlComponent>
#include <QQmlEngine>
#include <QGuiApplication>
#include <QJSEngine>
#include <QFile>
#include <QDir>
#include <QTextCursor>
#include <QTextDocument>
#include <QTranslator>

enum { MAV_SEVERITY_EMERGENCY, MAV_SEVERITY_ALERT, MAV_SEVERITY_CRITICAL, MAV_SEVERITY_ERROR,
       MAV_SEVERITY_WARNING, MAV_SEVERITY_NOTICE, MAV_SEVERITY_INFO, MAV_SEVERITY_DEBUG };

struct QGCApplication {
    bool enhanced = false;
    bool isEnhancedSimplifiedChinese() const { return enhanced; }
    void showCriticalVehicleMessage(const QString &) { qFatal("Unexpected toolbar alert"); }
};
static QGCApplication *qgcApp() { static QGCApplication app; return &app; }

struct Vehicle : QObject {
    Q_OBJECT
public:
    bool px4Firmware() const { return false; }
signals:
    void textMessageReceived(int, int, int, QString, QString);
};

struct MultiVehicleManager : QObject {
    Q_OBJECT
signals:
    void activeVehicleChanged(Vehicle *);
};

struct QGCToolbox {
    MultiVehicleManager manager;
    MultiVehicleManager *multiVehicleManager() { return &manager; }
};

struct QGCTool : QObject {
    QGCTool(QGCApplication *app, QGCToolbox *tools) : _app(app), _toolbox(tools) {}
    virtual void setToolbox(QGCToolbox *) {}
    QGCApplication *_app;
    QGCToolbox *_toolbox;
};

#include "probe.moc"
#include "UASMessageHandler.cc"
#include "handler.moc"

#define CHECK(expr) do { if (!(expr)) { qCritical() << __LINE__ << #expr; return 1; } } while (false)

int main(int argc, char **argv)
{
    QGuiApplication app(argc, argv);
    CHECK(QString(qVersion()).startsWith("5.15."));
    QTranslator standard, enhanced;
    CHECK(standard.load("zh_CN.qm") && enhanced.load("enhanced_zh_CN.qm"));
    QJSEngine js;
    QFile script("format.js");
    CHECK(script.open(QIODevice::ReadOnly));
    auto format = js.evaluate("var qgcPal={text:'black',warningText:'red'}, ScreenTools={defaultFontPointSize:12};"
                              "(" + QString::fromUtf8(script.readAll()) + ")");
    CHECK(format.isCallable());

    Vehicle vehicle;
    QGCToolbox tools;
    UASMessageHandler handler(qgcApp(), &tools);
    handler.setToolbox(&tools);
    emit tools.manager.activeVehicleChanged(&vehicle);
    auto add = [&](QString text, int severity = MAV_SEVERITY_INFO, int component = 1, QString detail = {}) {
        emit vehicle.textMessageReceived(1, component, severity, text.toHtmlEscaped(), detail);
        return handler.messages().last();
    };
    auto *info = add("EKF3 IMU0 is using GPS");
    auto *error = add("PreArm: RC not calibrated", MAV_SEVERITY_ERROR, 7,
                      "Detail\n<a href=\"param://RC1_MIN\">RC1_MIN</a>");
    const QString original = error->getFormatedText();
    const QString prefix = original.section(']', 0, 0) + ']';
    CHECK(QRegularExpression(R"(^<font style="<#E>">\[\d\d:\d\d:\d\d\.\d{3} COMP:7\]$)").match(prefix).hasMatch());
    CHECK(original.startsWith(prefix + " Error: PreArm: RC not calibrated<br/>"));
    CHECK(error->getComponentID() == 7 && error->getSeverity() == MAV_SEVERITY_ERROR);
    CHECK(error->getText() == "PreArm: RC not calibrated<br/><small><small>Detail<br/><a href=\"param://RC1_MIN\">RC1_MIN</a></small></small>");

    qgcApp()->enhanced = true;
    CHECK(app.installTranslator(&enhanced));
    const QString translated = error->getFormatedText();
    CHECK(translated.startsWith(prefix + " 错误： PreArm: RC not calibrated<br/>【译】解锁前检查：遥控器未校准<br/>"));
    CHECK(info->getFormatedText().contains("EKF3 IMU0 is using GPS<br/>【译】EKF3 IMU0 正在使用 GPS"));
    auto *warning = add("Preflight Fail: Gyro Sensor 2 missing", MAV_SEVERITY_WARNING);
    CHECK(warning->getFormatedText().contains(" 警告： Preflight Fail: Gyro Sensor 2 missing<br/>【译】飞行前检查失败：未检测到陀螺仪 2"));
    const QString unknown = "自定义  <b> & \"text\" &amp;\n  next  line";
    auto *raw = add(unknown);
    CHECK(!raw->getFormatedText().contains("【译】"));
    CHECK(!add("PreArm: RC not calibrated!")->getFormatedText().contains("【译】"));
    CHECK(!add("Preflight Fail: Gyro Sensor 02 missing")->getFormatedText().contains("【译】"));

    QTextDocument doc;
    auto html = format.call({translated + raw->getFormatedText()});
    CHECK(!html.isError());
    doc.setHtml(html.toString());
    CHECK(doc.toPlainText().contains(unknown));
    CHECK(doc.toPlainText().contains("【译】解锁前检查：遥控器未校准\nDetail\nRC1_MIN"));
    CHECK(doc.find("RC1_MIN").charFormat().anchorHref() == "param://RC1_MIN");

    qgcApp()->enhanced = false;
    app.removeTranslator(&enhanced);
    CHECK(app.installTranslator(&standard));
    CHECK(error->getFormatedText().startsWith(prefix + " 错误： PreArm: RC not calibrated<br/>"));
    CHECK(!error->getFormatedText().contains("【译】"));
    app.removeTranslator(&standard);
    CHECK(error->getFormatedText() == original);
    qgcApp()->enhanced = true;
    CHECK(app.installTranslator(&enhanced));
    CHECK(error->getFormatedText() == translated && !error->getText().contains("【译】"));
    CHECK(handler.getErrorCount() == 1 && handler.getWarningCount() == 1 && handler.getNormalCount() == 4);
    handler.clearMessages();
    CHECK(handler.messages().isEmpty());
    // Exercise actual rich text copying, including the HTML prepared for the popup.
    CHECK(app.platformName() == "offscreen");
    QQmlEngine engine;
    QQmlComponent component(&engine, QUrl::fromLocalFile(QDir::current().absoluteFilePath("CopyProbe.qml")));
    if (component.isError()) qWarning() << component.errors();
    QScopedPointer<QObject> editor(component.create());
    CHECK(editor);
    auto *mixed = add("first\r\n  second\n\nthird  & <x>", MAV_SEVERITY_INFO, 1,
                      "detail\r\n<a href=\"param://TEST\">TEST</a>");
    const QString stored = mixed->getText();
    CHECK(stored.contains("first\r<br/>  second") && stored.contains("detail\r<br/>"));
    auto *last = add("last");
    const auto firstHtml = format.call({mixed->getFormatedText()}).toString();
    const auto lastHtml = format.call({last->getFormatedText()}).toString();
    auto copyHistory = [&]() {
        app.clipboard()->clear();
        QMetaObject::invokeMethod(editor.data(), "copyHistory");
        return app.clipboard()->text();
    };
    CHECK(editor->setProperty("text", firstHtml + lastHtml));
    const QString history = copyHistory();
    CHECK(editor->setProperty("text", QString()));
    for (const auto *message : {mixed, last}) {
        CHECK(QMetaObject::invokeMethod(editor.data(), "onNewFormattedMessage",
                                        Q_ARG(QVariant, message->getFormatedText())));
    }
    const QString live = copyHistory();
    if (live != history) qWarning() << "history" << history << "live" << live;
    CHECK(history.contains("first\n  second\n\nthird  & <x>\ndetail\nTEST\n["));
    CHECK(history.endsWith("last\n"));
    CHECK(live == history);
    CHECK(mixed->getText() == stored);
    handler.clearMessages();
    qInfo() << qVersion() << "UAS message regression passed";
}
