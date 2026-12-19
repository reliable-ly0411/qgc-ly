"""Offline Qt 5.15 parameter dialog layout. Requires qmake, C++ and Qt Quick."""
import os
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

DIALOG = """
import QtQuick 2.3
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
Item {
    id: mainWindow
    width: 944
    height: 566
    property int labelSize: 16
    property var metrics: ({defaultFontPixelWidth: Math.round(labelSize * 0.6),
                            defaultFontPixelHeight: 22, checkBoxIndicatorSize: 24, isiOS: false})
    property var globals: ({defaultTextHeight: 22})
    property var qgcPal: ({warningText:"red", buttonHighlightText:"white", buttonText:"black",
                           buttonHighlight:"blue", button:"white"})
    property bool _allowDefaultReset: true
    property bool _showCombo: false
    property bool validate: false
    property bool setFocus: false
    property bool showRCToParam: false
    QtObject {
        id: fact
        signal rawValueChanged()
        readonly property string name: "TEST_MASK_OPTION"
        readonly property int componentId: 1
        readonly property string units: ""
        readonly property bool typeIsString: false
        readonly property int value: 3
        readonly property string valueString: "3"
        readonly property var rawEnumStrings: []
        readonly property var enumStrings: []
        readonly property var bitmaskValues: [1, 2]
        readonly property var bitmaskStrings: ["Barometer (气压计)", "Hardware safety switch (硬件安全开关)"]
        readonly property string shortDescription: "短说明"
        readonly property string longDescription: "长说明 (Long description) ".repeat(8)
        readonly property bool minIsDefaultForType: false
        readonly property bool maxIsDefaultForType: false
        readonly property string minString: "-2000000000"
        readonly property string maxString: "2000000000"
        readonly property string defaultValueString: "1023"
        readonly property bool vehicleRebootRequired: true
        readonly property bool qgcRebootRequired: true
    }
    ROWS
    Timer {
        interval: 80
        repeat: true
        running: true
        property int step: 0
        property int failures: 0
        onTriggered: {
            var column = bitmaskColumn.parent
            var range = minValueDisplay.parent
            console.log(mainWindow.width, labelSize, column.width, range.width)
            function check(parentItem) {
                for (var i = 0; i < parentItem.children.length; ++i) {
                    var item = parentItem.children[i]
                    if (item.visible && (item.x + item.width > parentItem.width + 1 ||
                                         item.y + item.height > parentItem.height + 1)) {
                        console.log("overflow", item.text, item.width, item.height)
                        ++failures
                    }
                }
            }
            check(column)
            check(range)
            check(valueField.parent)
            if (longDescriptionLabel.lineCount < 2 || valueField.text !== "3")
                ++failures
            if (++step === 4)
                Qt.exit(failures ? 1 : 0)
            mainWindow.width = step < 2 ? 944 : 360
            labelSize = step % 2 ? 24 : 16
        }
    }
}
"""


class ParameterLayout(unittest.TestCase):
    def test_layout(self):
        controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
        source = (controls / "ParameterEditorDialog.qml").read_text()
        rows = source[source.index("    ColumnLayout {"):source.index("    } // Column")] + "}"
        rows = rows.replace("ScreenTools.", "metrics.").replace("QGCCheckBox", "CheckBox")
        rows = rows.replace("QGCLabel {", "Text { font.pixelSize: mainWindow.labelSize;")
        rows = rows.replace("QGCButton {", "Button { font.pixelSize: mainWindow.labelSize;")
        rows = rows.replace("QGCTextField {", """TextField {
            property string unitsLabel
            property bool showUnits""")
        rows = rows.replace("QGCComboBox {", """ComboBox {
            property var displayLabels
            function _itemLabel(index, label) { return label }""")
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            env = dict(os.environ, HOME=directory, XDG_CONFIG_HOME=directory, XDG_CACHE_HOME=directory,
                       XDG_RUNTIME_DIR=directory, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")

            def query(name):
                return subprocess.check_output(["qmake", "-query", name], env=env, text=True).strip()

            self.assertTrue(query("QT_VERSION").startswith("5.15."))
            include = Path(query("QT_INSTALL_HEADERS"))
            (tmp / "probe.cpp").write_text(RUNNER)
            (tmp / "dialog.qml").write_text(DIALOG.replace("ROWS", rows))
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", f"-I{include}",
                            *(f"-I{include / module}" for module in ("QtCore", "QtGui", "QtQml", "QtQuick")),
                            "probe.cpp", "-L" + query("QT_INSTALL_LIBS"), "-lQt5Quick", "-lQt5Qml",
                            "-lQt5Gui", "-lQt5Core", "-o", "probe"], check=True, cwd=tmp, env=env)
            subprocess.run([tmp / "probe", tmp / "dialog.qml"], check=True, cwd=tmp, env=env, timeout=10)


if __name__ == "__main__":
    unittest.main()
