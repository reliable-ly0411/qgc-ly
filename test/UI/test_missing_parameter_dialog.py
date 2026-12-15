"""Qt 5.15 offline dialog regression. Requires qmake, a C++ compiler and Qt Quick."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


SRC = Path(__file__).resolve().parents[2] / "src"
SETTING = "showMissingParameterDialog"


def prepare(tmp, window):
    # Use the actual handlers and dialog. Replace QGC visuals and expose the
    # label and checkbox through the same creation context as MainRootWindow.
    start = window.index("property var _activeMissingParameterDialog:")
    end = window.index("\n    }", window.index("function _showMessageDialog(", start)) + len("\n    }")
    dialog = window[start:end]
    # Include the recovery switch and its actual FactCheckBox write handler.
    general = (SRC / "ui/preferences/GeneralSettings.qml").read_text()
    [switch] = [block for block in re.findall(r"FactCheckBox\s*\{[^{}]*\}", general) if SETTING in block]
    checkbox = (SRC / "FactSystem/FactControls/FactCheckBox.qml").read_text()
    [clicked] = re.findall(r"^\s*onClicked:.*$", checkbox, re.M)
    (tmp / "FactCheckBox.qml").write_text("""
import QtQuick 2.15
Item {
    property var fact
    property string text
    property bool checked: fact.value
    property int checkedValue: 1
    property int uncheckedValue: 0
    signal clicked()
""" + clicked + "\n}")
    dialog += "\n" + switch.replace("{", "{ id: recovery;", 1)
    dialog = dialog.replace("QGroundControl.settingsManager.appSettings", "settings")
    dialog = dialog.replace("ScreenTools.", "metrics.")
    dialog = dialog.replace("StandardButton.Ok", "1").replace("StandardButton.Cancel", "2")
    (tmp / "MainRootWindow.qml").write_text("""
import QtQuick 2.15
import QtQuick.Layouts 1.15
Item {
    id: mainWindow
    width: 944; height: 566
    property var metrics: ({isMobile: false, defaultFontPixelWidth: 12, checkBoxIndicatorSize: 33})
    property var current
    property var box
    property var label
    property int openedCount: 0
    property string ordinary
    function showMessageDialog(title, text) { ordinary = text }
    QtObject { id: settings; property var showMissingParameterDialog: preference }
""" + dialog + "\n}\n")
    (tmp / "QGCPopupDialog.qml").write_text("""
import QtQuick 2.15
Item {
    visible: false
    property real _maxContentWidth: mainWindow.width - 64
    property real _contentMargin: 16
    property string title
    property var buttons
    property bool opened: visible
    signal accepted()
    signal aboutToHide()
    function setupDialogButtons(buttons) {}
    function open() { visible = true; mainWindow.current = this; mainWindow.openedCount++ }
    function close() { aboutToHide(); visible = false }
    function confirm() { accepted(); close() }
}
""")
    (tmp / "QGCLabel.qml").write_text(
        "import QtQuick 2.15\nText { Component.onCompleted: if (textFormat === Text.PlainText) mainWindow.label = this }")
    (tmp / "QGCCheckBox.qml").write_text(
        "import QtQuick 2.15\nItem { property bool checked: false; property string text; "
        "Component.onCompleted: mainWindow.box = this }")


class MissingParameterDialogTest(unittest.TestCase):
    def test_contract(self):
        metadata = json.loads((SRC / "Settings/App.SettingsGroup.json").read_text())
        [fact] = [f for f in metadata["QGC.MetaData.Facts"] if f["name"] == SETTING]
        self.assertEqual(fact["type"], "bool")
        self.assertIs(fact["default"], True)
        general = (SRC / "ui/preferences/GeneralSettings.qml").read_text()
        self.assertIn("Show missing firmware parameter warnings", general)
        self.assertRegex(general, r"fact:\s*QGroundControl\.settingsManager\.appSettings\.showMissingParameterDialog\b")
        self.assertIn("DEFINE_SETTINGFACT(showMissingParameterDialog)", (SRC / "Settings/AppSettings.h").read_text())
        self.assertIn("DECLARE_SETTINGSFACT(AppSettings, showMissingParameterDialog)",
                      (SRC / "Settings/AppSettings.cc").read_text())
        app = (SRC / "QGCApplication.cc").read_text()
        self.assertEqual(app.count('"_showMissingParameterDialog"'), 1)
        ordinary = app.split("void QGCApplication::showAppMessage(", 1)[1].split("\n}", 1)[0]
        self.assertIn('"_showMessageDialog"', ordinary)
        self.assertNotIn(SETTING, ordinary)
        window = (SRC / "ui/MainRootWindow.qml").read_text()
        self.assertIn("Don't show this warning again", window)
        self.assertRegex(window, r'qsTranslate\(\s*"QGCApplication",\s*"Parameters are missing from firmware\.')

    def test_preference(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            env = dict(os.environ, HOME=directory, XDG_CONFIG_HOME=directory, XDG_CACHE_HOME=directory,
                       XDG_RUNTIME_DIR=directory, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")

            def query(name):
                return subprocess.check_output(["qmake", "-query", name], env=env, text=True).strip()

            self.assertTrue(query("QT_VERSION").startswith("5.15."))
            include = Path(query("QT_INSTALL_HEADERS"))
            app = (SRC / "QGCApplication.cc").read_text()
            start = app.index("void QGCApplication::reportMissingParameter(")
            end = app.index("\n}", app.index("void QGCApplication::_missingParamsDisplay(", start))
            (tmp / "batch.inc").write_text(app[start:end + 2])
            prepare(tmp, (SRC / "ui/MainRootWindow.qml").read_text())
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", f"-I{include}", f"-I{tmp}",
                            *(f"-I{include / module}" for module in ("QtCore", "QtGui", "QtQml")),
                            Path(__file__).with_name("missing_parameter_probe.cpp").resolve(),
                            "-L" + query("QT_INSTALL_LIBS"), "-lQt5Qml", "-lQt5Gui", "-lQt5Core",
                            "-o", tmp / "probe"], check=True, cwd=tmp, env=env)
            for phase in ("default", "muted", "restored"):
                subprocess.run([tmp / "probe", phase], check=True, cwd=tmp, env=env, timeout=15)


if __name__ == "__main__":
    unittest.main()
