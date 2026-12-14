"""Run the message TextArea under Qt's private offscreen clipboard with QT_ROOT set."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

qt = Path(os.environ["QT_ROOT"])
controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    source = (controls / "VehicleMessageList.qml").read_text()
    source = re.sub(r"^import QGroundControl.*", "", source, flags=re.M)
    source = source.replace("ScreenTools.", "metrics.").replace("QGroundControl.globalPalette", "qgcPal")
    (folder / "VehicleMessageList.qml").write_text(source)
    for name, body in {
        "FactPanelController": "QtObject {}",
        "ParameterEditorDialog": "Item { property string title; property var fact; property bool destroyOnClose }",
        "QGCColoredImage": 'Image { property color color; onSourceChanged: source = "" }',
        "QGCMouseArea": "MouseArea { property Item fillItem; anchors.fill: fillItem }",
    }.items():
        (folder / (name + ".qml")).write_text("import QtQuick\n" + body)

    (folder / "tst_copy.qml").write_text(r"""
import QtQuick
import QtTest
Item {
    id: mainWindow
    width: 600; height: 400
    property var _activeVehicle: history
    function closeIndicatorDrawer() { }
    QtObject {
        id: metrics
        property int defaultFontPixelWidth: 8
        property int defaultFontPixelHeight: 20
        property real defaultFontPointSize: 11
    }
    QtObject {
        id: qgcPal
        property color text: "black"
        property color warningText: "red"
        property color button: "gray"
        property color buttonText: "white"
        signal paletteChanged()
    }
    QtObject {
        id: history
        property string saved: ""
        readonly property string formattedMessages: saved
        signal newFormattedMessage(string formattedMessage)
        function resetAllMessages() {}
        function clearMessages() { saved = "" }
    }
    VehicleMessageList { id: messages; width: 400 }
    TextEdit { id: pasted; y: 250; textFormat: TextEdit.PlainText }
    TestCase {
        name: "VehicleMessageCopy"
        when: windowShown
        function test_copy() {
            const prefix = "[12:01] Info: "
            const original = "A   & <B>\n  next\tline"
            const html = '<font style="<#N>">' + prefix + 'A   &amp; &lt;B&gt;<br/>  next\tline<br/>【译】附注</font><br/>'
            history.newFormattedMessage(html)
            // Update the history without emitting a second new-message signal.
            history.saved = html
            for (let i = 0; i < 2; ++i) {
                messages.select(prefix.length, prefix.length + original.length)
                messages.copy()
                pasted.clear()
                pasted.paste()
                compare(pasted.text, original)
                qgcPal.paletteChanged()
            }
            mouseClick(messages, messages.width - 12, 12)
            compare(history.saved, "")
            verify(messages.noMessages)
            qgcPal.paletteChanged()
            verify(messages.noMessages)
        }
    }
}
""")
    subprocess.run([qt / "bin/qmltestrunner", "-platform", "offscreen", "-input", folder],
                   env={"LANG": "C.UTF-8", "HOME": tmp, "TMPDIR": tmp, "QT_QPA_PLATFORM": "offscreen",
                        "QT_QUICK_BACKEND": "software", "LD_LIBRARY_PATH": f"{qt}/lib:{qt}"},
                   check=True)
