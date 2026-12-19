"""Offline layout regression using Qt Quick Controls and the editor's actual rows."""

import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest


class ParameterLayout(unittest.TestCase):
    def test_long_choices(self):
        controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
        source = (controls / "ParameterEditorDialog.qml").read_text(encoding="utf-8")
        start = source.index("    ColumnLayout {")
        end = source.index("    } // Column", start)
        rows = source[start:end].replace("QGCLabel {", "TestLabel {").replace("QGCButton", "TestButton")
        rows = rows.replace("QGCCheckBox", "CheckBox").replace("QGCTextField {", """TextField {
                implicitWidth: metrics.defaultFontPixelWidth * 13
                property string unitsLabel
                property bool showUnits""")
        # This immutable fixture has no rawValueChanged signal.
        rows = rows.replace("target: fact\n", "target: null\n")
        rows = rows.replace("ScreenTools.", "metrics.")
        qml = """
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtTest
Item {
    id: mainWindow
    property var appStub: ({settingsManager:{appSettings:{qLocaleLanguage:{rawValue:10000}}}})
    component TestLabel: Label { font.pixelSize: mainWindow.labelSize }
    component TestButton: Button {
        font.pixelSize: mainWindow.labelSize
        leftPadding: metrics.defaultFontPixelWidth * 2
        rightPadding: leftPadding
    }
    width: 944
    height: 566
    property var metrics: ({defaultFontPixelWidth: Math.round(labelSize * 0.6), defaultFontPixelHeight: 22, isiOS: false,
                           defaultFontPointSize: 12, normalFontFamily: "Sans", comboBoxPadding: 6, buttonBorderRadius: 2})
    property var globals: ({defaultTextHeight: 22})
    property var qgcPal: ({warningText:"red", buttonHighlightText:"white", buttonText:"black",
                          buttonHighlight:"blue", button:"white", globalTheme:0, window:"white", text:"black", buttonBorder:"black"})
    property string sample: "长双语参数说明 (Long bilingual parameter label) ".repeat(7) + "(Raw)"
    property int labelSize: 16
    property bool showRCToParam: false
    property int mask: 3
    property var fact: Object.freeze({enumStrings:[sample], rawEnumStrings:["Raw"], enumValues:[1], enumIndex:0,
                         bitmaskStrings:[sample, sample], bitmaskValues:[1,2], units:"", value:mask,
                         minString:"-2147483648", maxString:"2147483647", defaultValueString:"-2147483648",
                         minIsDefaultForType:false, maxIsDefaultForType:false,
                         vehicleRebootRequired:true, qgcRebootRequired:true, componentId:1,
                         shortDescription:"短说明", longDescription:sample.repeat(3)})
    property bool _showCombo: true
    property bool _allowDefaultReset: true
    property bool validate: false
    property bool setFocus: false
    property int _editFieldWidth: 200

    ROWS
    }
    TestCase {
        name: "ParameterLayout"
        when: windowShown
        function test_bounds() {
            waitForPolish(factCombo.parent)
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
            verify(option.width <= mainWindow.width)
            verify(option.width > factCombo.width)
            compare(option.contentItem.text, sample)
            verify(option.contentItem.lineCount > 1)
            compare(factCombo.textAt(0), "Raw")
            factCombo.popup.close()
            _showCombo = false
            for (const viewport of [944, 360]) {
                mainWindow.width = viewport
                for (const size of [16, 24]) {
                    labelSize = size
                    waitForPolish(column)
                    verify(longDescriptionLabel.lineCount > 1)
                    const range = minValueDisplay.parent
                    verify(range.x + range.width <= column.width)
                    for (const item of range.children) {
                        verify(item.x + item.width <= range.width)
                        verify(item.y + item.height <= range.height)
                    }
                    for (const child of column.children) {
                        if (child.visible)
                            verify(child.x + child.width <= column.width, String(child))
                    }
                    verify(valueField.x + valueField.width <= column.width)
                    for (const control of valueField.parent.children) {
                        if (control.visible)
                            verify(control.x + control.width <= column.width)
                    }
                }
            }
            verify(first.checked && second.checked)
            mask = 2
            tryVerify(() => !bitmaskRepeater.itemAt(0).checked && bitmaskRepeater.itemAt(1).checked)
            compare(fact.value, 2)
        }
    }
}
""".replace("ROWS", rows)
        self.run_qml(qml)

    def test_search_reset(self):
        controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
        source = (controls / "ParameterEditor.qml").read_text(encoding="utf-8")
        table = source[source.index("    TableView {"):].rsplit("}", 1)[0]
        table = table.replace("QGCLabel", "Text").replace("QGCMouseArea", "MouseArea").replace("ScreenTools.", "metrics.")
        self.run_qml("""
import QtQuick
import QtQuick.Controls
import Qt.labs.qmlmodels
import QtTest
Item {
    id: mainWindow
    width: 360
    height: 566
    property bool _searchFilter: true
    Item { id: header }
    Item { id: groupScroll }
    property var metrics: ({defaultFontPixelWidth: 10, defaultFontPixelHeight: 22})
    property var qgcPal: ({text: "black"})
    property var controller: ({parameters: results})
    property string choice: ""
    property var fact: ({rawEnumStrings: choice ? ["Custom"] : [], enumStrings: choice ? [choice] : [],
                         bitmaskStrings: [], valueString: "6", units: "", enumStringValue: choice})
    TableModel {
        id: results
        TableModelColumn { display: "name" }
        TableModelColumn { display: "value" }
        TableModelColumn { display: "desc" }
        rows: [{name: "MASK_A", value: "6", desc: "长说明 (Description) ".repeat(30)}]
    }
    TABLE
    TestCase {
        name: "ParameterSearchLayout"
        when: windowShown
        function test_next_search() {
            tryCompare(tableView, "columns", 3)
            for (const viewport of [360, 944]) {
                mainWindow.width = viewport
                waitForPolish(tableView)
                mainWindow.choice = "自定义长枚举选项 (Custom" + "LongChoice".repeat(6) + ")"
                const cell = tableView.itemAtCell(Qt.point(1, 0))
                const label = cell.children[0]
                tryCompare(label, "text", mainWindow.choice)
                tryVerify(() => !label.truncated && label.lineCount > 1 && cell.height >= label.contentHeight)
                verify(cell.width <= tableView.width)
                mainWindow.choice = "Unknown: 98"
                tryCompare(label, "text", "Unknown: 98")
                tryCompare(label, "lineCount", 1)
                mainWindow.choice = ""
                tableView.contentX = 580
                tryCompare(tableView, "leftColumn", 2)
                results.rows = [{name: "MASK_" + viewport, value: "6", desc: "说明 (Details) ".repeat(40)}]
                tryCompare(tableView, "leftColumn", 0)
                compare(tableView.contentX, tableView.originX)
                results.rows = []
                tryCompare(tableView, "rows", 0)
                results.rows = [{name: "MASK_A", value: "6", desc: "长说明 (Description) ".repeat(30)}]
                tryCompare(tableView, "leftColumn", 0)
            }
        }
    }
}
""".replace("TABLE", table))

    def run_qml(self, qml):
        with tempfile.TemporaryDirectory() as tmp:
            if "QGCComboBox {" in qml:
                controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
                for name in ("QGCComboBox.qml", "QGCLabel.qml"):
                    source = (controls / name).read_text(encoding="utf-8")
                    source = re.sub(r"(?m)^import QGroundControl.*$", "", source)
                    source = re.sub(r"QGCPalette \{[^}]*\}", "", source)
                    source = source.replace("QGroundControl", "appStub")
                    source = source.replace("ScreenTools.", "metrics.").replace("QGCPalette.Light", "0")
                    source = source.replace("QGCColoredImage {", "Rectangle { property string source")
                    (Path(tmp) / name).write_text(source, encoding="utf-8")
            test = Path(tmp) / "tst_layout.qml"
            test.write_text(qml, encoding="utf-8")
            subprocess.run(["qmltestrunner", "-input", str(test)], check=True, timeout=30,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))


if __name__ == "__main__":
    unittest.main()
