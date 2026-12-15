"""Run the actual 4.4.5 safety summary offscreen with independent synthetic Facts."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FenceSummary(unittest.TestCase):
    def test_types(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            env = dict(os.environ, HOME=directory, XDG_RUNTIME_DIR=directory,
                       QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")

            def query(key):
                return subprocess.check_output(["qmake", "-query", key], text=True, env=env).strip()

            def run(*args):
                subprocess.run(args, cwd=tmp, env=env, check=True, timeout=30)

            self.assertTrue(query("QT_VERSION").startswith("5.15."))
            for path in ("AutoPilotPlugins/APM/APMSafetyComponentSummary.qml",
                         "QmlControls/VehicleSummaryRow.qml", "QmlControls/QGCLabel.qml"):
                source = re.sub(r"(?m)^import QGroundControl.*$", "", (ROOT / "src" / path).read_text())
                source = source.replace("ScreenTools.defaultFontPointSize", "12")
                source = source.replace("ScreenTools.isMobile", "false")
                (tmp / Path(path).name).write_text(source.replace("ScreenTools.normalFontFamily", '"Sans"'))
            (tmp / "QGCPalette.qml").write_text('import QtQuick 2.15\nQtObject {property bool colorGroupEnabled; property color text:"black"}')
            (tmp / "Fact.qml").write_text("""
import Test 1.0
BitmaskMetadata { property int value: 1; property int rawValue: value }
""")
            (tmp / "FactPanelController.qml").write_text("""
import QtQuick 2.15
QtObject {
    property QtObject vehicle: QtObject { property bool multiRotor: true; property bool fixedWing: false }
    function getParameterFact(id, key, report) {
        if (key === "FENCE_TYPE" && !fixture.missing) return fenceType
        if (key === "FENCE_ENABLE") return fenceEnable
        return null
    }
    function parameterExists(id, key) { return getParameterFact(id, key) !== null }
}
""")
            (tmp / "Probe.qml").write_text(PROBE)
            (tmp / "check.cpp").write_text(RUNNER)
            run("lrelease", "-silent", "-nounfinished", ROOT / "translations/qgc_source_enhanced_zh_CN.ts",
                "-qm", "enhanced.qm")
            inc = Path(query("QT_INSTALL_HEADERS"))
            run("moc", "check.cpp", "-o", "check.moc")
            run("c++", "-std=c++17", "-fPIC", "-I" + str(inc), "check.cpp",
                "-L" + query("QT_INSTALL_LIBS"), "-lQt5Qml", "-lQt5Gui", "-lQt5Core", "-o", "check")
            run("./check")


PROBE = """
import QtQuick 2.15
Item {
    id: fixture
    width: 700; height: 700
    property bool missing: false
    Fact { id: fenceType }
    Fact { id: fenceEnable }
    APMSafetyComponentSummary { id: summary }
    function test() {
        const rows = summary.children[0].children
        let ok = true
        function check(mask, expected) {
            fenceType.value = mask
            const actual = rows[10].children[1].text
            if (actual !== expected || !rows[10].visible || rows[11].visible !== (fenceEnable.value !== 0)) {
                console.error("mask", mask, "expected", expected, "actual", actual)
                ok = false
            }
        }
        check(0, "已禁用")
        check(1, "高度")
        check(2, "圆形围栏")
        check(3, "高度限制、圆形围栏")
        for (const mask of [4, 7, 8, 15, 16, 19, -1]) check(mask, String(mask))
        // Copter 3.5-4.0 and 4.1-4.2 expose different sets of bitmask entries.
        fenceType.bitmaskValues = [1, 2, 4]
        fenceType.bitmaskStrings = ["Altitude", "Circle", "Polygon"]
        check(4, "Polygon")
        check(7, "Altitude, Circle, Polygon")
        check(15, "15")
        fenceType.bitmaskValues = [1, 2, 4, 8]
        fenceType.bitmaskStrings = ["Max altitude", "Circle", "Polygon", "Min altitude"]
        check(15, "Max altitude, Circle, Polygon, Min altitude")
        check(8, "Min altitude")
        check(1, "高度")
        check(2, "圆形围栏")
        check(3, "高度限制、圆形围栏")
        check(20, "20")
        fenceType.bitmaskValues = [8, 4]
        fenceType.bitmaskStrings = ["最低高度", "多边形"]
        check(12, "最低高度, 多边形")
        fenceType.bitmaskStrings = ["最低高度"]
        check(8, "8")
        fenceType.bitmaskStrings = ["最低高度", "  "]
        check(12, "12")
        fenceType.bitmaskValues = [4, 4]
        fenceType.bitmaskStrings = ["A", "B"]
        check(4, "4")
        fenceType.bitmaskValues = [4, 12]
        check(12, "12")
        fenceType.bitmaskValues = [4.5, 8]
        check(12, "12")
        fenceType.bitmaskValues = [4, 8]
        check(12, "A, B")
        fenceEnable.value = 0
        check(4, "已禁用")
        fenceEnable.value = 1
        missing = true
        check(4, "")
        missing = false
        check(4, "A")
        check(2, "圆形围栏")
        return ok
    }
}
"""

RUNNER = """
#include <QtGui/QGuiApplication>
#include <QtCore/QTranslator>
#include <QtQml/QQmlApplicationEngine>
// Mirror the Fact property types so Qt 5 handles the same list conversions and notifications.
class BitmaskMetadata : public QObject {
    Q_OBJECT
    Q_PROPERTY(QStringList bitmaskStrings MEMBER labels NOTIFY labelsChanged)
    Q_PROPERTY(QVariantList bitmaskValues MEMBER masks NOTIFY masksChanged)
    QStringList labels;
    QVariantList masks;
signals:
    void labelsChanged();
    void masksChanged();
};
#include "check.moc"
int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    qmlRegisterType<BitmaskMetadata>("Test", 1, 0, "BitmaskMetadata");
    QTranslator catalog;
    if (!catalog.load("enhanced.qm") || !app.installTranslator(&catalog)) return 1;
    QQmlApplicationEngine engine(QStringLiteral("Probe.qml"));
    if (engine.rootObjects().isEmpty()) return 2;
    QVariant ok;
    QMetaObject::invokeMethod(engine.rootObjects().first(), "test", Q_RETURN_ARG(QVariant, ok));
    return ok.toBool() ? 0 : 3;
}
"""

if __name__ == "__main__":
    unittest.main()
