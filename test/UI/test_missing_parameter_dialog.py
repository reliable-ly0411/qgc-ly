"""Run with Qt's qmltestrunner on PATH. No QGC build or vehicle required."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class MissingParameterDialogTest(unittest.TestCase):
    def test_preference(self):
        src = Path(__file__).resolve().parents[2] / "src"
        metadata = json.loads((src / "Settings/App.SettingsGroup.json").read_text())
        fact = next(f for f in metadata["QGC.MetaData.Facts"] if f["name"] == "showMissingParameterDialog")
        self.assertEqual(fact["type"], "bool")
        self.assertIs(fact["default"], True)

        # Exercise the actual handler and component with lightweight QGC control stand-ins.
        window = (src / "UI/MainWindow.qml").read_text()
        start = window.index("function _showMissingParameterDialog(")
        end = window.index("}", window.index("function _showMessageDialog(", start)) + 1
        dialog = window[start:end].replace("QGroundControl.settingsManager.appSettings", "settings")
        dialog = dialog.replace("ScreenTools.isMobile", "false")
        general = (src / "UI/AppSettings/GeneralSettings.qml").read_text()
        self.assertRegex(general, r"fact:\s*_appSettings\.showMissingParameterDialog\b")
        harness = """
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtTest

Item {
    id: mainWindow
    width: 944
    height: 566
    property var current: null
    property string otherMessage
    function showMessageDialog(title, text) { otherMessage = text }
    QtObject {
        id: settings
        property QtObject showMissingParameterDialog: QtObject { property bool rawValue: true }
    }
    component QGCPopupDialog: Item {
        property string title
        property int headerMinWidth: 100
        signal accepted()
        function open() { mainWindow.current = this }
    }
    component QGCLabel: Label {}
    component QGCCheckBox: CheckBox { objectName: "checkbox" }

    %DIALOG%

    TestCase {
        name: "MissingParameterDialog"
        function test_suppression() {
            const fact = settings.showMissingParameterDialog
            mainWindow._showMissingParameterDialog("QGC", "1:TEST")
            compare(current.message, "1:TEST")
            current.accepted()
            verify(fact.rawValue)
            mainWindow._showMissingParameterDialog("QGC", "1:TEST2")
            findChild(current, "checkbox").checked = true
            verify(fact.rawValue)
            current.accepted()
            verify(!fact.rawValue)
            current = null
            mainWindow._showMissingParameterDialog("QGC", "1:TEST3")
            compare(current, null)
            mainWindow._showMessageDialog("QGC", "unrelated warning")
            compare(otherMessage, "unrelated warning")
            fact.rawValue = true
            mainWindow._showMissingParameterDialog("QGC", "1:TEST4")
            compare(current.message, "1:TEST4")
            verify(!findChild(current, "checkbox").checked)
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as temp:
            test = Path(temp) / "tst_missing.qml"
            test.write_text(harness.replace("%DIALOG%", dialog))
            subprocess.run(["qmltestrunner", "-input", str(test)], check=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))


if __name__ == "__main__":
    unittest.main()
