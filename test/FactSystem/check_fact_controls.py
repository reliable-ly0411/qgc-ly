"""Offline Qt 6.8 Fact + Quick regression. Set QT_ROOT as for check_fact_display.py."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

from check_fact_display import build, SRC


def prepare(tmp):
    # Keep the actual models, handlers, delegates and popup. Substitute the app
    # shell, palette, metrics and unrelated controls with Qt Quick equivalents.
    for source in (SRC / "FactSystem/FactControls/FactComboBox.qml",
                   SRC / "QmlControls/QGCComboBox.qml", SRC / "QmlControls/ParameterEditorDialog.qml"):
        qml = re.sub(r"(?m)^import QGroundControl.*$", "", source.read_text())
        qml = qml.replace("import QtQuick\n", "import QtQuick\nimport Fixture 1.0\n")
        qml = re.sub(r"QGCPalette \{[^}]*\}", "", qml)
        qml = qml.replace("ScreenTools.", "metrics.").replace("QGCPalette.Light", "0")
        qml = qml.replace("QGCLabel", "Label").replace("QGCButton", "Button").replace("QGCCheckBox", "CheckBox")
        qml = qml.replace("QGCColoredImage {", "Rectangle { property string source")
        qml = qml.replace("QGCTextField {", "TextField { property string unitsLabel; property bool showUnits")
        qml = qml.replace("QGCPopupDialog {", """Dialog {
            property alias combo: factCombo
            property alias bits: bitmaskRepeater
            property bool preventClose: false""").replace("buttons:", "standardButtons:")
        qml = qml.replace("QGroundControl.corePlugin.showAdvancedUI", "false")
        qml = qml.replace("ParameterEditorController { id: controller; }", "")
        qml = qml.replace("RCToParamDialog {", "Item { property var tuningFact;").replace("tuningFact: fact", "")
        (tmp / source.name).write_text(qml)
    (tmp / "WindowFixture.qml").write_text("""
import QtQuick
import QtQuick.Controls
ApplicationWindow {
    id: mainWindow
    width: 944; height: 566; visible: true
    property var metrics: ({defaultFontPixelWidth: 10, defaultFontPixelHeight: 22, isiOS: false,
                            comboBoxPadding: 4, defaultFontPointSize: 12, normalFontFamily: "Sans Serif",
                            buttonBorderRadius: 2})
    property var globals: ({defaultTextHeight: 22})
    property var qgcPal: ({globalTheme: 0, warningText:"red", buttonHighlightText:"white",
                           buttonText:"black", buttonHighlight:"blue", button:"white",
                           window:"white", text:"black", buttonBorder:"black"})
    FactComboBox { id: direct; fact: choice; width: 250 }
    Component { id: editor; ParameterEditorDialog {} }
    property var dialog
    function edit(f) {
        dialog = editor.createObject(mainWindow, {fact:f})
        dialog.open()
        return true
    }
    function cancel() {
        dialog.reject()
        dialog.destroy()
        return true
    }
}
""")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        prepare(tmp)
        build(tmp, "fact_controls.cpp", gui=True)
        subprocess.run([tmp / "check", tmp / "WindowFixture.qml"], check=True, timeout=30,
                       env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))
