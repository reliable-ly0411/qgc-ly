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
        start = window.index("property var _activeMissingParameterDialog:")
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
    component QGCPopupDialog: Popup {
        property string title
        property int headerMinWidth: 100
        property int _contentMargin: 15
        signal accepted()
        property int buttons: Dialog.Ok
        function setupDialogButtons(buttons) {}
        onOpened: mainWindow.current = this
        function confirm() { accepted(); close() }
    }
    component QGCLabel: Label { objectName: "body" }
    component QGCCheckBox: CheckBox { objectName: "checkbox" }

    %DIALOG%

    TestCase {
        name: "MissingParameterDialog"
        when: windowShown
        function test_narrowWarning() {
            mainWindow.width = 375
            mainWindow._showMissingParameterDialog("QGroundControl", ["1:TEST"])
            tryVerify(() => current && current.opened)
            const box = findChild(current.contentItem, "checkbox")
            const body = findChild(current.contentItem, "body")
            current.headerMinWidth = 390
            box.font.pointSize = 18
            box.checked = true
            mainWindow._showMissingParameterDialog("QGroundControl", ["123:TEST_LONG_ID_101"])
            tryVerify(() => body.width > 0 && body.width <= 285 && box.width <= 285)
            compare(body.wrapMode, Text.Wrap)
            compare(box.contentItem.wrapMode, Text.Wrap)
            verify(box.checked)
            current.close()
            tryCompare(mainWindow, "_activeMissingParameterDialog", null)
            verify(settings.showMissingParameterDialog.rawValue)
            mainWindow.width = 944
        }
        function test_suppression() {
            const fact = settings.showMissingParameterDialog
            mainWindow._showMissingParameterDialog("QGC", ["1:TEST"])
            tryVerify(() => current && current.opened)
            const first = current
            verify(first.message.endsWith("1:TEST"))
            first.confirm()
            verify(fact.rawValue)

            mainWindow._showMissingParameterDialog("QGC", ["1:TEST2"])
            tryVerify(() => current !== first && current.opened)
            const pending = current
            const box = findChild(pending.contentItem, "checkbox")
            box.checked = true
            mainWindow._showMessageDialog("QGC", "unrelated warning")
            mainWindow._showMissingParameterDialog("QGC", ["1:TEST2", "2:TEST2"])
            compare(current, pending)
            compare(current.parameterNames, ["1:TEST2", "2:TEST2"])
            verify(current.message.endsWith("1:TEST2, 2:TEST2"))
            compare(otherMessage, "unrelated warning")
            verify(box.checked)
            verify(fact.rawValue)
            pending.close()
            tryCompare(mainWindow, "_activeMissingParameterDialog", null)
            verify(fact.rawValue)

            mainWindow._showMissingParameterDialog("QGC", ["1:TEST3"])
            tryVerify(() => current !== pending && current.opened)
            const nextBox = findChild(current.contentItem, "checkbox")
            verify(!nextBox.checked)
            nextBox.checked = true
            mainWindow._showMissingParameterDialog("QGC", ["1:TEST4"])
            verify(nextBox.checked)
            current.confirm()
            verify(!fact.rawValue)
            current = null
            mainWindow._showMissingParameterDialog("QGC", ["1:TEST5"])
            compare(current, null)
            mainWindow._showMessageDialog("QGC", "another warning")
            compare(otherMessage, "another warning")
            fact.rawValue = true
            mainWindow._showMissingParameterDialog("QGC", ["1:TEST6"])
            tryVerify(() => current && current.opened)
            verify(current.message.endsWith("1:TEST6"))
            verify(!findChild(current.contentItem, "checkbox").checked)
            current.close()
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
