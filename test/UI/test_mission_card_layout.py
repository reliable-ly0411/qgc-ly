"""Offline Qt 5.15 mission card layout. Requires qmake, C++ and Qt Quick."""
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest


RUNNER = """
#include <QGuiApplication>
#include <QQmlEngine>
#include <QQuickView>
int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QQuickView view;
    QObject::connect(view.engine(), &QQmlEngine::exit, &app, &QCoreApplication::exit);
    view.setSource(QUrl::fromLocalFile(argv[1]));
    if (view.status() != QQuickView::Ready) return 2;
    view.show();
    return app.exec();
}
"""

QML = """
import QtQuick 2.12
import QtQuick.Layouts 1.11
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
        implicitTextFieldHeight: Math.round(fh * 1.6), implicitTextFieldWidth: fw * 13, implicitComboBoxWidth: fw*5, isWindows:true,checkBoxIndicatorSize:fh + 1, isiOS: false, isMobile: false})
    property var qgcPal: ({text: "black", warningText: "red", textFieldText: "black", textField: "white",
        buttonBorder: "gray", buttonText: "black", button: "white", buttonHighlightText: "white",
        buttonHighlight: "blue", window: "white", globalTheme: 0})
    // Combine independent labels from the enhanced catalog to stress all rows in one card.
    property var missionItem: ({
        sequenceNumber: 2, commandName: "将兴趣点指向下一航点", isCurrentItem: current, isSimpleItem: true,
        isTakeoffItem: false, speedSection: {available:false, specifyFlightSpeed:false, flightSpeed:null},
        textFieldFacts: [{name:"超时", units:"secs", valueString:"0", readOnly:false},
                         {name:"最小高度", units:"m", valueString:"25.00", readOnly:false},
                         {name:"最大高度", units:"m", valueString:"100.00", readOnly:false},
                         {name:"水平移动距离上限", units:"m", valueString:"25.00", readOnly:false}],
        nanFacts: [], comboboxFacts: [{name:"退出盘旋的航向", enumIndex:3, enumValues:[0,1,2,3],
            rawEnumStrings:["Disable (禁用)","Enable (启用)","Enable+reset (启用并重置)","Enable+reset route only (启用并仅重置路线)"], enumStrings:["Disable (禁用)","Enable (启用)","Enable+reset (启用并重置)","Enable+reset route only (启用并仅重置路线)"]}]})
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
    Text { id: sample; visible: false; font.family: face.name; font.pointSize: points; text: "25.00" }
    Timer {
        interval: 160; running: true; repeat: true
        property int phase: 0
        property int failures: 0
        onTriggered: {
            const field = fields.field
            const combo = fields.combo
            if (phase % 2 === 0) {
                field.forceActiveFocus()
                ++phase
                return
            }
            const label = combo.contentItem.text === undefined ? combo.contentItem.children[0] : combo.contentItem
            const gap = hamburger.x - commandPicker.mapToItem(_root, commandPicker.width, 0).x
            const room = field.width - field._helpLayoutWidth
            const siblings = field.parent.children
            for (let i = 0; i < siblings.length; ++i) {
                const item = siblings[i]
                if (item.text === field.fact.name &&
                    (item.paintedWidth > field.x || item.paintedHeight > item.height + 1))
                    ++failures
            }
            console.log(view.width, points, "menu gap", gap, "field", field.width, room, sample.contentWidth,
                        "combo", combo.width, label.truncated, fields.width)
            if (!field.activeFocus || gap < 0 || room < sample.contentWidth || label.truncated || label.paintedHeight > combo.height ||
                    label.text !== combo.currentText || label.paintedWidth > combo.availableWidth + 1 ||
                    combo.width > fields.width + 1 || field.x + field.width > fields.width + 1 ||
                    field.text !== sample.text || combo.currentIndex !== 3)
                ++failures
            if (++phase === 6) Qt.exit(failures ? 1 : 0)
            else if (phase === 2) view.points = 16
            else view.width = 720
        }
    }
}
"""


class MissionCardLayout(unittest.TestCase):
    def test_card(self):
        root = Path(__file__).resolve().parents[2]
        plan = root / "src/PlanView"
        card = (plan / "MissionItemEditor.qml").read_text()
        simple = (plan / "SimpleItemEditor.qml").read_text()
        header = card[card.rindex("    Row {", 0, card.index("id:                 topRowLayout")):
                      card.index("        QGCMouseArea {", card.index("id:                     hamburger"))] + "}"
        header = header[:header.index("            Component {")] + "        }" + header[header.index("        QGCLabel {\n            id:                     commandLabel"):]
        header = re.sub(r"(?<!\.)\b(_margin|_currentItem|_readyForSave|_hamburgerSize|_waypointsOnlyMode|_outerTextColor)\b", r"_root.\1", header)
        header = re.sub(r'source:\s+"[^"]+"', 'source: ""', header)
        size = next(line for line in card.splitlines() if "property real  _hamburgerSize:" in line)
        rows = simple[simple.rindex("            ColumnLayout {", 0, simple.index("model: missionItem.comboboxFacts")):
                      simple.index("            CameraSection {")]
        rows = rows.replace("_margin", "fields._margin").replace(".count", ".length").replace("object.", "modelData.").replace("fact:               object", "fact: modelData")
        rows = rows.replace("FactTextField {", "FactTextField { Component.onCompleted: if (fact && fact.name === '水平移动距离上限') fields.field = this")
        rows = rows.replace("FactComboBox {", "FactComboBox { Component.onCompleted: fields.combo = this")
        qml = QML.replace("HEADER", size + "\n" + header).replace("ROWS", "property var field; property var combo\n" + rows)
        qml = qml.replace("FONTFILE", (root / "resources/fonts/OpenSans-Regular.ttf").as_uri())
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            for name in ("QGCLabel", "QGCTextField", "QGCCheckBox", "QGCComboBox", "FactTextField", "FactComboBox"):
                path = root / ("src/QmlControls" if name.startswith("QGC") else "src/FactSystem/FactControls")
                source = (path / (name + ".qml")).read_text()
                source = re.sub(r'source:\s+"[^"]+"', 'source: ""', source)
                source = re.sub(r"(?m)^import QGroundControl.*$", "", source)
                source = re.sub(r"QGCPalette \{[^}]*\}", "qgcPal" if "_qgcPal:" in source else "", source)
                source = re.sub(r"property Fact +fact: .*", "property var fact: null", source)
                (tmp / (name + ".qml")).write_text(source.replace("ScreenTools.", "metrics."))
            for name, stub in {"QGCMouseArea": "MouseArea {property Item fillItem}",
                               "QGCColoredImage": "Image {property color color}",
                               "ParameterEditorDialog": "Item {property string title; property var fact; property bool validate; property string validateValue}"}.items():
                (tmp / (name + ".qml")).write_text("import QtQuick 2.12\n" + stub)
            env = dict(os.environ, HOME=directory, XDG_CONFIG_HOME=directory, XDG_CACHE_HOME=directory,
                       XDG_RUNTIME_DIR=directory, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")

            def query(name):
                return subprocess.check_output(["qmake", "-query", name], env=env, text=True).strip()

            self.assertTrue(query("QT_VERSION").startswith("5.15."))
            include = Path(query("QT_INSTALL_HEADERS"))
            (tmp / "probe.cpp").write_text(RUNNER)
            (tmp / "dialog.qml").write_text(qml.replace("ScreenTools.", "metrics."))
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", f"-I{include}",
                            *(f"-I{include / module}" for module in ("QtCore", "QtGui", "QtQml", "QtQuick")),
                            "probe.cpp", "-L" + query("QT_INSTALL_LIBS"), "-lQt5Quick", "-lQt5Qml",
                            "-lQt5Gui", "-lQt5Core", "-o", "probe"], check=True, cwd=tmp, env=env)
            subprocess.run([tmp / "probe", tmp / "dialog.qml"], check=True, cwd=tmp, env=env, timeout=10)


if __name__ == "__main__":
    unittest.main()
