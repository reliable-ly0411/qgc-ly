"""Qt 5 offscreen mode selection regression. Put the matching qmake on PATH."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[2] / "src"


class ModeSelection(unittest.TestCase):
    def test_reported_key(self):
        sub = (SRC / "ui/toolbar/ModeIndicator.qml").read_text()
        sub = re.sub(r"(?m)^import QGroundControl.*$", "", sub)
        sub = sub.replace("QGroundControl.multiVehicleManager.activeVehicle", "vehicle")
        sub = sub.replace("ScreenTools.mediumFontPointSize", "12")
        # Stand in for the setter: the reported mode does not change until acknowledged.
        sub = sub.replace("_activeVehicle.flightMode =", "vehicle.requested =")
        menu = (SRC / "ui/toolbar/FlightModeMenuIndicator.qml").read_text()
        button = menu[re.search(r"id:\s+modeButton\b", menu).end():]
        state = next(line for line in button.splitlines() if line.strip().startswith("_showHighlight:"))
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            env = dict(os.environ, HOME=directory, XDG_RUNTIME_DIR=directory,
                       QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")
            (tmp / "ModeIndicator.qml").write_text(sub)
            (tmp / "QGCComboBox.qml").write_text("""
import QtQuick 2.15
import QtQuick.Controls 2.15
ComboBox {
    property string alternateText
    property var displayLabels
    property bool sizeToContents
    function _calcPopupWidth() {}
}
""")
            (tmp / "root.qml").write_text(QML.replace("BINDING", state))
            (tmp / "probe.cpp").write_text(CPP)

            def query(key):
                return subprocess.check_output(["qmake", "-query", key], env=env, text=True).strip()

            self.assertTrue(query("QT_VERSION").startswith("5."))
            subprocess.run(["c++", "-std=c++17", "-fPIC", "-I" + query("QT_INSTALL_HEADERS"),
                            "probe.cpp", "-L" + query("QT_INSTALL_LIBS"), "-lQt5Qml", "-lQt5Gui", "-lQt5Core",
                            "-o", "probe"], cwd=tmp, env=env, check=True)
            subprocess.run(["./probe"], cwd=tmp, env=env, check=True, timeout=10)


QML = """
import QtQuick 2.15
import QtQuick.Controls 2.15
Item {
    id: control
    property bool editMode: false
    property var activeVehicle: vehicle
    QtObject {
        id: vehicle
        property var flightModes: ["Manual", "Depth Hold"]
        property string flightMode: "Depth Hold"
        property string requested: ""
        function localizedAPMFlightModeName(key) { return "定深" }
        function flightModeDisplayLabel(key, format, compact) { return format.arg("定深").arg(key) }
    }
    ModeIndicator { id: menu }
    Button {
        id: button
        property string modelData: "Depth Hold"
        property bool BINDING
    }
    function check() {
        if (menu.currentIndex !== 1 || !button._showHighlight || vehicle.requested !== "") return false
        menu.currentIndex = 0
        menu.activated(0)
        if (vehicle.requested !== "Manual" || menu.currentIndex !== 1 || !button._showHighlight) return false
        vehicle.flightMode = "Manual"
        if (menu.currentIndex !== 0 || button._showHighlight) return false
        vehicle.flightModes = ["Depth Hold", "Manual"]
        if (menu.currentIndex !== 1) return false
        vehicle.flightMode = "Unknown"
        return menu.currentIndex === -1 && !button._showHighlight && vehicle.requested === "Manual"
    }
}
"""

CPP = """
#include <QtGui/QGuiApplication>
#include <QtQml/QQmlApplicationEngine>
int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QQmlApplicationEngine engine(QStringLiteral("root.qml"));
    if (engine.rootObjects().isEmpty()) return 1;
    QVariant ok;
    QMetaObject::invokeMethod(engine.rootObjects().first(), "check", Q_RETURN_ARG(QVariant, ok));
    return ok.toBool() ? 0 : 2;
}
"""

if __name__ == "__main__":
    unittest.main()
