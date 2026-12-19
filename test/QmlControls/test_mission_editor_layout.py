"""Qt 6 offscreen geometry check for compact mission cards. Requires qmltestrunner on PATH."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
CONTROLS = ROOT / "src/QmlControls"


def isolate(source):
    source = re.sub(r"(?m)^import QGroundControl.*$", "", source)
    source = re.sub(r"QGCPalette \{[^}]*\}", "", source)
    return source.replace("ScreenTools.", "metrics.").replace("QGCPalette.Light", "0")


class MissionEditorLayout(unittest.TestCase):
    def test_card(self):
        editor = (CONTROLS / "MissionItemEditor.qml").read_text()
        simple = (CONTROLS / "SimpleItemEditor.qml").read_text()
        header = editor[editor.rindex("    Row", 0, editor.index("id:                 topRowLayout")):editor.index("    Component {\n        id: hamburgerMenu")]
        header += editor[editor.index("    QGCColoredImage {\n        id:                     hamburger"):editor.index("    /*\n    QGCLabel")]
        header = re.sub(r"            Component \{\s+id: commandDialog.*?\n            \}", "", header, flags=re.S)
        header = re.sub(r"(?<!\.)\b(_margin|_currentItem|_readyForSave|_hamburgerSize|_waypointsOnlyMode|_outerTextColor)\b", r"_root.\1", header)
        rows = simple[simple.rindex("            ColumnLayout {", 0, simple.index("model: missionItem.comboboxFacts")):
                      simple.index("            CameraSection {")]
        rows = rows.replace("QGCCheckBox", "CheckBox").replace("object.", "modelData.").replace("fact:               object", "fact: modelData")
        rows = rows.replace(".count", ".length").replace("_margin", "fields._margin")
        size = next(line for line in editor.splitlines() if "property real  _hamburgerSize:" in line)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("QGCLabel", "QGCTextField", "QGCComboBox", "FactTextField", "FactComboBox"):
                path = CONTROLS if name.startswith("QGC") else ROOT / "src/FactSystem/FactControls"
                source = isolate((path / (name + ".qml")).read_text())
                source = source.replace("property Fact fact: Fact { }", "property var fact: null")
                source = source.replace("property Fact fact:", "property var fact:")
                (folder / (name + ".qml")).write_text(source)
            for name, stub in {"QGCMouseArea": "MouseArea {property Item fillItem}",
                               "QGCColoredImage": 'Image {property color color; onSourceChanged: source=""}',
                               "ParameterEditorDialog": "Item {property string title; property var fact} "}.items():
                (folder / (name + ".qml")).write_text("import QtQuick\n" + stub)
            font = (ROOT / "resources/fonts/OpenSans-Regular.ttf").as_uri()
            test = folder / "tst_card.qml"
            test.write_text(isolate(QML.replace("FONTFILE", font).replace("HEADER", size + "\n" + header).replace("ROWS", rows)))
            subprocess.run(["qmltestrunner", "-input", str(test)], check=True, timeout=30,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                                    QT_QUICK_CONTROLS_STYLE="Basic", HOME=tmp, XDG_RUNTIME_DIR=tmp))


QML = """
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtTest
Item {
    id: view
    width: 944; height: 566
    FontLoader { id: face; source: "FONTFILE" }
    Text { id: measure; text: "X"; font.family: face.name; font.pointSize: view.points; visible: false }
    property int points: 12
    property int fw: Math.round(measure.contentWidth / 2) * 2
    property int fh: Math.round(measure.contentHeight / 2) * 2
    property var metrics: ({defaultFontPixelWidth: fw, defaultFontPixelHeight: fh,
        defaultFontPointSize: points, smallFontPointSize: points * 0.75, normalFontFamily: face.name,
        comboBoxPadding: fw, buttonBorderRadius: fw / 2, implicitComboBoxHeight: Math.round(fh * 1.6),
        implicitTextFieldHeight: Math.round(fh * 1.6), implicitTextFieldWidth: fw * 13, isiOS: false, isMobile: false})
    property var qgcPal: ({text: "black", warningText: "red", textFieldText: "black", textField: "white",
        buttonBorder: "gray", buttonText: "black", button: "white", buttonHighlightText: "white",
        buttonHighlight: "blue", window: "white", globalTheme: 0})
    QtObject {
        id: choice
        readonly property string name: "退出盘旋的航向"
        property int enumIndex: 3
        readonly property var enumValues: [0, 1, 2, 3]
        readonly property var rawEnumStrings: enumStrings
        readonly property var enumStrings: ["禁用 (Disable)", "启用 (Enable)", "启用并重置 (Enable+reset)", "启用并仅重置路线 (Enable+reset route only)"]
        readonly property int value: enumValues[enumIndex]
    }
    property var missionItem: ({
        sequenceNumber: 2, commandName: "将兴趣点指向下一航点", isCurrentItem: current, isSimpleItem: true,
        isTakeoffItem: false, speedSection: {available:false, specifyFlightSpeed:false, flightSpeed:null},
        textFieldFacts: [{name:"超时", units:"secs", valueString:"0", readOnly:false},
                         {name:"最小高度", units:"m", valueString:"25.00", readOnly:false},
                         {name:"最大高度", units:"m", valueString:"100.00", readOnly:false},
                         {name:"水平移动距离上限", units:"m", valueString:"25.00", readOnly:false}],
        nanFacts: [], comboboxFacts: [choice]})
    property bool current: true
    Item {
        id: _root
        width: Math.min(view.width / 3, fw * 30)
        property real _margin: fw / 2
        property bool _currentItem: view.current
        property bool _waypointsOnlyMode: false
        property bool _readyForSave: true
        property color _outerTextColor: "black"
        HEADER
        Column {
            id: fields
            anchors.top: topRowLayout.bottom
            width: _root.width - 4 - fh
            property real _margin: fh / 2
            ROWS
        }
    }
    TestCase {
        when: windowShown
        name: "MissionCard"
        function test_layout_data() {
            return [[944,10],[944,12],[944,16],[720,16]].map(a => ({tag:a.join("-"),w:a[0],pt:a[1]}))
        }
        function test_layout(data) {
            view.width = data.w
            view.points = data.pt
            _root._readyForSave = true
            view.current = true
            wait(80)
            const combo = fields.children[0].children[0].children[1]
            const grid = fields.children[1]
            const label = grid.children.find(c => c.text === "水平移动距离上限")
            const field = grid.children.find(c => c.fact && c.fact.name === label.text)
            const remaining = hamburger.x - commandPicker.x - commandPicker.width
            console.log("header gap",remaining,"field",field.width-field.leftPadding-field.rightPadding,field.contentWidth,
                        "combo",combo.width,fields.width,combo.contentItem.truncated)
            const caption = fields.children[0].children[0].children[0]
            compare(caption.text, "退出盘旋的航向")
            verify(caption.paintedWidth <= fields.width + 1)
            const selected = combo.contentItem
            compare(combo.currentIndex, 3)
            compare(selected.text, "启用并仅重置路线 (Enable+reset route only)")
            verify(!selected.truncated, "collapsed selection is elided")
            verify(selected.paintedWidth <= selected.width + 1)
            verify(selected.paintedHeight <= selected.height + 1)
            verify(combo.mapToItem(fields, 0, combo.height).y <= grid.y + 1)
            const longHeight = combo.height
            console.log("selected", selected.width, selected.paintedWidth, selected.lineCount, longHeight)
            if (data.w === 720) verify(selected.lineCount > 1)
            verify(combo.width <= fields.width + 1)
            combo.popup.open()
            tryCompare(combo.popup,"opened",true)
            const list = combo.popup.contentItem
            tryVerify(() => list.currentItem !== null)
            const item = list.currentItem
            const pos = item.mapToItem(view, 0, 0)
            verify(pos.x >= 0 && pos.x + item.width <= view.width + 1)
            verify(pos.y >= 0 && pos.y + item.height <= view.height + 1)
            compare(item.contentItem.text,combo.contentItem.text)
            verify(item.contentItem.paintedWidth <= item.contentItem.width + 1)
            verify(item.contentItem.paintedHeight <= item.contentItem.height + 1)
            combo.popup.close()
            tryCompare(combo.popup, "visible", false)
            compare(combo.currentIndex, 3)
            compare(choice.value, 3)
            choice.enumIndex = 0
            wait(40)
            compare(combo.currentIndex, 0)
            compare(selected.text, "禁用 (Disable)")
            compare(selected.lineCount, 1)
            verify(!selected.truncated)
            if (data.w === 720) verify(combo.height < longHeight)
            choice.enumIndex = 3
            wait(40)
            compare(combo.currentIndex, 3)
            compare(combo.height, longHeight)
            verify(!selected.truncated)
            verify(remaining >= -1, "title overlaps menu")
            for (const f of grid.children.filter(c => c.visible && c.fact)) {
                verify(f.width - f.leftPadding - f.rightPadding >= f.contentWidth - 1, "value clipped: " + f.text)
                verify(f.x + f.width <= fields.width + 1)
            }
            verify(label.x + label.width <= field.x)
            verify(label.paintedWidth <= label.width + 1 && label.paintedHeight <= label.height + 1)
            const title = innerLayout.children[0]
            for (const ready of [true, false]) {
                _root._readyForSave = ready
                wait(40)
                verify(commandPicker.x + commandPicker.width <= hamburger.x + 1)
                verify(title.paintedWidth <= title.width + 1)
                verify(title.paintedHeight <= commandPicker.height + 1)
                verify(topRowLayout.height >= commandPicker.height)
            }
            view.current = false
            wait(40)
            verify(commandLabel.paintedWidth <= commandLabel.width + 1)
            verify(commandLabel.paintedHeight <= commandLabel.height + 1)
            verify(commandLabel.x + commandLabel.width <= _root.width + 1)
        }
    }
}
"""
if __name__ == "__main__":
    unittest.main()
