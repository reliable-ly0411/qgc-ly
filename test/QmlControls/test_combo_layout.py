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
            fixture = Path(tmp) / "fixture"
            fixture.mkdir()
            (fixture / "qmldir").write_text("singleton QGroundControl 1.0 QGroundControl.qml\n")
            (fixture / "QGroundControl.qml").write_text("""
pragma Singleton
import QtQuick 2.15
QtObject {
    property int language: 10000
    property var settingsManager: ({appSettings: {qLocaleLanguage: {rawValue: language}}})
}
""")
            for name in ("QGCComboBox.qml", "QGCLabel.qml"):
                source = (controls / name).read_text(encoding="utf-8")
                source = re.sub(r"(?m)^import QGroundControl.*$", "", source)
                source = re.sub(r"QGCPalette \{[^}]*\}", "", source)
                source = source.replace("ScreenTools.", "metrics.").replace("QGCPalette.Light", "0")
                source = source.replace("QGCColoredImage {", "Rectangle { property string source")
                source = 'import "fixture"\n' + source
                (Path(tmp) / name).write_text(source, encoding="utf-8")
            test = Path(tmp) / "tst_combo.qml"
            test.write_text(QML, encoding="utf-8")
            subprocess.run(["qmltestrunner", "-input", str(test)], check=True, timeout=30,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                                    QT_QUICK_CONTROLS_STYLE="Basic"))


QML = """
import "fixture"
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
    onEnhancedChanged: QGroundControl.language = enhanced ? 10000 : 25
    // Fixed-width plan panels must allow all of the selected vehicle name to be read.
    QGCComboBox {
        id: vehicle
        width: 128
        visible: false
        model: ["VTOL (垂直起降)", "Mavlink Generic (通用 MAVLink)"]
        currentIndex: 1
        displayLabels: model
        wrapSelection: _bilingual
    }
    QGCComboBox {
        id: channels
        width: 90
        visible: false
        textRole: "text"
        model: ListModel {
            ListElement { text: "禁用"; value: 0 }
            ListElement { text: "通道 12"; value: 12 }
        }
        displayLabels: bilingualOptions(row => row.value === 0 ? "Disabled" : "Channel " + row.value)
        currentIndex: 1
    }
    QGCComboBox {
        id: translated
        y: 210
        width: 128
        model: ["短", "Enable+reset route (only) (启用并仅重置路线)"]
        displayLabels: model
    }
    QGCComboBox {
        id: scan
        y: 270
        width: 128
        model: ["Start Scan From Bottom (从底部开始扫描)", "Start Scan From Top (从顶部开始扫描)"]
    }
    QGCComboBox {
        id: box
        width: 185
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 12
        model: Array.from({ length: 34 }, (_, i) => i === 29 ? "Yaw293Pitch68Roll180" : "Entry " + i)
        currentIndex: 29
        displayLabels: model.map((s, i) => i === 29 && root.enhanced
                                 ? "Yaw293Pitch68Roll180 (偏航 293°，俯仰 68°，横滚 180°)" : s)
    }

    QGCComboBox {
        id: autoBox
        x: 6; y: 90
        model: box.model
        displayLabels: box.displayLabels
        currentIndex: 29
    }
    QGCComboBox {
        id: custom
        width: 140
        y: 160
        model: box.model
        displayLabels: box.displayLabels
        delegate: ItemDelegate { width: custom.width }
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
            console.log("item", pos.x, item.width, item.height, item.contentItem.lineCount)
            verify(pos.x >= 0 && pos.x + item.width <= root.width + 1)
            verify(pos.y >= 0 && pos.y + item.height <= root.height + 1)
            verify(item.contentItem.paintedWidth <= item.contentItem.width + 1)
            verify(item.contentItem.paintedHeight <= item.contentItem.height + 1)
            if (box.font.pointSize === 16 && root.enhanced)
                verify(item.contentItem.lineCount > 1)
            compare(item.contentItem.text, box.displayLabels[29])
            compare(box.currentText, "Yaw293Pitch68Roll180")
            compare(box.currentIndex, 29)
            verify(box.contentItem.paintedWidth <= box.availableWidth + 1)
            box.popup.close()
            tryCompare(box.popup, "visible", false)
        }
        function test_default() {
            box.sizeToContents = false
            tryVerify(() => box.popup.width > box.width)
            verify(!autoBox.contentItem.truncated)
            verify(autoBox.width <= root.width)
            compare(custom.popup.width, custom.width)
            console.log("right", box.width, box.popup.width, box.implicitWidth)
            const selected = vehicle.contentItem
            verify(!selected.truncated && selected.lineCount > 1)
            compare(vehicle.baselineOffset, selected.y + selected.baselineOffset)
            compare(autoBox.baselineOffset, autoBox.contentItem.y + autoBox.contentItem.baselineOffset)
            verify(selected.paintedWidth <= vehicle.availableWidth + 1)
            verify(selected.paintedHeight <= vehicle.availableHeight + 1)
            compare(selected.text, vehicle.model[1])
            verify(channels.popup.width > channels.width)
            compare(channels.displayLabels[1], "Channel 12 (通道 12)")
            compare(channels.currentText, "通道 12")
            compare(channels.model.get(channels.currentIndex).value, 12)
            verify(scan.popup.width > scan.width)
            verify(translated.popup.width > translated.width)
            translated.currentIndex = 1
            for (const target of [translated, scan]) {
                target.popup.open()
                tryCompare(target.popup, "opened", true)
                const list = target.popup.contentItem
                waitForRendering(list)
                const selected = list.currentItem.contentItem
                compare(selected.text, target.currentText)
                verify(selected.paintedWidth <= selected.width + 1)
                target.popup.close()
                tryCompare(target.popup, "visible", false)
            }
            const preferred = box.implicitWidth
            box.currentIndex = 0
            compare(box.implicitWidth, preferred)
            box.currentIndex = 29
            checkPopup()
            box.anchors.right = undefined
            box.x = 2
            checkPopup()
            root.enhanced = false
            tryCompare(box.popup, "width", box.width)
            compare(scan.popup.width, scan.width)
            compare(translated.popup.width, translated.width)
            checkPopup()
            root.enhanced = true
            box.anchors.right = root.right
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
            tryVerify(() => box.popup.width > box.width)
            root.enhanced = false
            tryCompare(box.popup, "width", box.width)
            root.enhanced = true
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
