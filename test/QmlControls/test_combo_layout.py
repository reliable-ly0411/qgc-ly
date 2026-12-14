"""Run with Qt 6 qmltestrunner on PATH. Exercise the styled popup without a vehicle."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


class ComboLayout(unittest.TestCase):
    def test_popup(self):
        controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("QGCComboBox.qml", "QGCLabel.qml"):
                source = (controls / name).read_text(encoding="utf-8")
                source = re.sub(r"(?m)^import QGroundControl.*$", "", source)
                source = re.sub(r"QGCPalette \{[^}]*\}", "", source)
                source = source.replace("ScreenTools.", "metrics.").replace("QGCPalette.Light", "0")
                source = source.replace("QGCColoredImage {", "Rectangle { property string source")
                (Path(tmp) / name).write_text(source, encoding="utf-8")
            test = Path(tmp) / "tst_combo.qml"
            test.write_text(QML, encoding="utf-8")
            subprocess.run(["qmltestrunner", "-input", str(test)], check=True, timeout=30,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                                    QT_QUICK_CONTROLS_STYLE="Basic"))


QML = """
import QtQuick
import QtQuick.Controls
import QtTest

Item {
    id: root
    width: 540
    height: 420
    property var metrics: ({defaultFontPixelWidth: 10, defaultFontPointSize: 12,
                            normalFontFamily: "Sans", comboBoxPadding: 6, buttonBorderRadius: 2})
    property var qgcPal: ({globalTheme: 0, buttonHighlightText: "white", buttonText: "black",
                           buttonHighlight: "blue", button: "white", window: "white",
                           text: "black", buttonBorder: "black"})
    property bool enhanced: true
    QGCComboBox {
        id: box
        width: 185
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 12
        model: Array.from({ length: 34 }, (_, i) => "Entry " + i)
        currentIndex: 29
        displayLabels: model.map((s, i) => i === 29 && root.enhanced
                                 ? "偏航 293°，俯仰 68°，横滚 180° (Yaw293Pitch68Roll180)" : s)
    }
    TestCase {
        name: "ComboLayout"
        when: windowShown
        SignalSpy { id: activated; target: box; signalName: "activated" }
        function checkPopup() {
            box.popup.open()
            tryCompare(box.popup, "opened", true)
            const list = box.popup.contentItem
            tryVerify(() => list.currentItem !== null)
            waitForRendering(list)
            const item = list.currentItem
            const pos = item.mapToItem(root, 0, 0)
            verify(pos.x >= 0 && pos.x + item.width <= root.width + 1)
            verify(pos.y >= 0 && pos.y + item.height <= root.height + 1)
            verify(item.contentItem.paintedWidth <= item.contentItem.width + 1)
            verify(item.contentItem.paintedHeight <= item.contentItem.height + 1)
            compare(item.contentItem.text, box.displayLabels[29])
            compare(box.currentText, "Entry 29")
            compare(box.currentIndex, 29)
            verify(box.contentItem.paintedWidth <= box.availableWidth + 1)
            box.popup.close()
            tryCompare(box.popup, "visible", false)
        }
        function test_default() {
            box.sizeToContents = false
            checkPopup()
            root.enhanced = false
            checkPopup()
            root.enhanced = true
            compare(activated.count, 0)
        }
        function test_hover() {
            mouseMove(box, 20, box.height / 2)
            tryVerify(() => box.contentItem.ToolTip.visible, 1200)
            compare(box.contentItem.ToolTip.text, box.displayLabels[29])
            mouseMove(root, 1, 1)
        }
        function test_sized() {
            box.sizeToContents = true
            tryVerify(() => box.popup.width > box.width)
            box.font.pointSize = 16
            tryVerify(() => box.popup.width >= root.width - 12)
            checkPopup()
            box.sizeToContents = false
            compare(box.popup.width, box.width)
            compare(activated.count, 0)
        }
        function test_wrapOverride() {
            box.contentItem.wrapMode = Text.Wrap
            tryVerify(() => box.contentItem.lineCount > 1)
            verify(!box.contentItem.truncated)
            verify(box.contentItem.paintedHeight <= box.height)
        }
        function cleanup() { box.popup.close() }
    }
}
"""

if __name__ == "__main__":
    unittest.main()
