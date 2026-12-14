"""Offline layout regression using Qt Quick Controls and the editor's actual rows."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class ParameterLayout(unittest.TestCase):
    def test_long_choices(self):
        controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
        source = (controls / "ParameterEditorDialog.qml").read_text(encoding="utf-8")
        start = source.index("    ColumnLayout {")
        end = source.index("QGCLabel {", source.index("bitmaskRepeater", start))
        rows = source[start:end].replace("QGCLabel", "Label").replace("QGCButton", "Button")
        rows = rows.replace("QGCCheckBox", "CheckBox").replace("QGCTextField {", """TextField {
                property string unitsLabel
                property bool showUnits""")
        rows = rows.replace("QGCComboBox {", """ComboBox {
                property var displayLabels
                contentItem: Label { text: fact.enumStrings[0] }""")
        rows = rows.replace("ScreenTools.", "metrics.")
        qml = """
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtTest
Item {
    id: mainWindow
    width: 944
    height: 566
    property var metrics: ({defaultFontPixelWidth: 10, defaultFontPixelHeight: 22, isiOS: false})
    property var globals: ({defaultTextHeight: 22})
    property var qgcPal: ({warningText:"red", buttonHighlightText:"white", buttonText:"black",
                          buttonHighlight:"blue", button:"white"})
    property string sample: "长双语参数说明 (Long bilingual parameter label) ".repeat(7)
    property var fact: ({enumStrings:[sample], rawEnumStrings:["Raw"], enumValues:[1], enumIndex:0,
                         bitmaskStrings:[sample, sample], bitmaskValues:[1,2], units:"", value:0})
    property bool _showCombo: true
    property bool _allowDefaultReset: true
    property bool validate: false
    property bool setFocus: false
    property int _editFieldWidth: 200
    CheckBox { id: manualEntry; visible: false }
    ROWS
    }
    TestCase {
        name: "ParameterLayout"
        when: windowShown
        function test_bounds() {
            waitForRendering(factCombo)
            const column = bitmaskColumn.parent
            const first = bitmaskRepeater.itemAt(0)
            const second = bitmaskRepeater.itemAt(1)
            verify(first.width <= column.width)
            verify(first.contentItem.lineCount > 1)
            verify(second.y >= first.y + first.height)
            verify(factCombo.contentItem.lineCount > 1)
            verify(factCombo.parent.width <= column.width)
            factCombo.popup.open()
            tryVerify(() => factCombo.popup.contentItem.currentItem !== null)
            const option = factCombo.popup.contentItem.currentItem
            verify(option.width <= column.width)
            verify(option.contentItem.lineCount > 1)
            compare(factCombo.textAt(0), "Raw")
            factCombo.popup.close()
        }
    }
}
""".replace("ROWS", rows)
        with tempfile.TemporaryDirectory() as tmp:
            test = Path(tmp) / "tst_layout.qml"
            test.write_text(qml, encoding="utf-8")
            subprocess.run(["qmltestrunner", "-input", str(test)], check=True, timeout=30,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))


if __name__ == "__main__":
    unittest.main()
