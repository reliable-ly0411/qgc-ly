"""Qt 5.15 styled combo with raw keys and translated labels, without vehicle services."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


class ComboLayout(unittest.TestCase):
    def test_layout(self):
        controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            fixture = Path(directory) / "fixture"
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
            for name in ("QGCLabel.qml", "QGCComboBox.qml"):
                s = (controls / name).read_text(encoding="utf-8")
                s = re.sub(r"(?m)^import QGroundControl.*$", "", s)
                s = re.sub(r"QGCPalette \{[^}]*\}", "qgcPal" if name == "QGCComboBox.qml" else "", s)
                s = s.replace("ScreenTools.", "metrics.")
                s = s.replace("QGCColoredImage {", "Rectangle { property string source")
                s = 'import "fixture"\n' + s
                (tmp / name).write_text(s, encoding="utf-8")
            (tmp / "main.cpp").write_text(CPP)
            (tmp / "main.qml").write_text(QML, encoding="utf-8")
            flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt5Quick", "Qt5Test"],
                                            text=True).split()
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", "main.cpp", *flags,
                            "-o", "probe"], cwd=tmp, check=True)
            result = subprocess.run([tmp / "probe"], cwd=tmp, timeout=8, text=True, stderr=subprocess.PIPE,
                                    env=dict(os.environ, HOME=directory, XDG_CACHE_HOME=directory,
                                             QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))
            self.assertNotIn("Binding loop", result.stderr)
            self.assertNotIn("Error:", result.stderr)
            print(result.stderr.strip())
            self.assertEqual(result.returncode, 0, result.stderr)


CPP = """
#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QTest>
#include <QTimer>
int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QQmlApplicationEngine engine;
    engine.load(QStringLiteral("main.qml"));
    if (engine.rootObjects().isEmpty()) return 2;
    auto window = qobject_cast<QWindow *>(engine.rootObjects().first());
    QTimer::singleShot(100, [window] { QTest::mouseMove(window, QPoint(380, 36)); });
    return app.exec();
}
"""

QML = """
import "fixture"
import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
Window {
    id: root
    visible: true
    width: 540; height: 420
    property var metrics: ({defaultFontPointSize:12, defaultFontPixelWidth:10, implicitComboBoxWidth:100,
        implicitComboBoxHeight:40, comboBoxPadding:6, isMobile:false, normalFontFamily:"Sans"})
    property var qgcPal: ({window:"white", button:"white", buttonHighlight:"blue",
                           buttonHighlightText:"white", buttonText:"black", text:"black"})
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
    property int writes: 0
    QGCComboBox {
        id: box
        x: parent.width - width - 2; y: 16; width: 185
        model: ["Off", "Yaw293Pitch68Roll180", "Unknown"]
        displayLabels: enhanced ? ["Off (关闭)", "Yaw293Pitch68Roll180 (偏航 293°，俯仰 68°，横滚 180°)", "Unknown"] : model
        currentIndex: 1
        onActivated: root.writes++
    }

    QGCComboBox {
        id: autoBox
        x: 6; y: 90
        model: box.model
        displayLabels: box.displayLabels
        currentIndex: 1
    }
    QGCComboBox {
        id: custom
        width: 140
        y: 160
        model: box.model
        displayLabels: box.displayLabels
        delegate: ItemDelegate { width: custom.width }
    }
    Timer {
        interval: 100; running: true; repeat: true
        property int step: 0
        property real preferred
        onTriggered: {
            if (++step < 8) return
            const label = box.contentItem.children[0]
            if (box.currentText !== "Yaw293Pitch68Roll180" || writes || box.currentIndex !== 1)
                return Qt.exit(1)
            if (step === 8) {
                console.log("right", box.width, box.popup.width, box.implicitWidth)
                if (!label.ToolTip.visible || label.ToolTip.text !== box.displayLabels[1])
                    return Qt.exit(3)
                if (box.popup.width <= box.width) return Qt.exit(4)
                if (autoBox.contentItem.children[0].truncated || autoBox.width > root.width ||
                    custom.popup.width !== custom.width) return Qt.exit(10)
                const selected = vehicle.contentItem.children[0]
                if (selected.truncated || selected.lineCount < 2 || selected.paintedWidth > vehicle.availableWidth + 1 ||
                    selected.paintedHeight > vehicle.availableHeight + 1 || selected.text !== vehicle.model[1])
                    return Qt.exit(13)
                if (channels.popup.width <= channels.width || channels.currentText !== "通道 12" ||
                    channels.displayLabels[1] !== "Channel 12 (通道 12)" || channels.model.get(channels.currentIndex).value !== 12)
                    return Qt.exit(12)
                if (translated.popup.width <= translated.width || scan.popup.width <= scan.width)
                    return Qt.exit(11)
                preferred = box.implicitWidth
                box.currentIndex = 0
                if (box.implicitWidth !== preferred) return Qt.exit(5)
                box.currentIndex = 1
                box.popup.open()
            } else if (step === 9 || step === 11) {
                const item = box.popup.contentItem.currentItem
                const pos = item.mapToItem(root.contentItem, 0, 0)
                if (pos.x < 0 || pos.x + item.width > root.width + 1 || pos.y < 0 ||
                    pos.y + item.height > root.height + 1) return Qt.exit(6)
                const text = item.contentItem
                console.log("item", pos.x, item.width, item.height, text.lineCount)
                if (text.text !== box.displayLabels[1] || text.paintedWidth > text.width + 1 ||
                    text.paintedHeight > text.height + 1 || (step === 11 && text.lineCount < 2))
                    return Qt.exit(7)
                box.popup.close()
                if (step === 9) {
                    box.x = 2
                    box.font.pointSize = 16
                } else {
                    translated.currentIndex = 1
                    translated.popup.open()
                }
            } else if (step === 10) {
                if (box.popup.width < root.width - 12) return Qt.exit(8)
                box.popup.open()
            } else if (step === 12 || step === 13) {
                const target = step === 12 ? translated : scan
                const selected = target.popup.contentItem.currentItem.contentItem
                if (selected.text !== target.currentText || selected.paintedWidth > selected.width + 1)
                    return Qt.exit(13)
                target.popup.close()
                if (step === 12) scan.popup.open()
                else root.enhanced = false
            } else {
                if (scan.popup.width !== scan.width || translated.popup.width !== translated.width)
                    return Qt.exit(12)
                Qt.exit(box.popup.width === box.width && label.text === box.currentText ? 0 : 9)
            }
        }
    }
}
"""

if __name__ == "__main__":
    unittest.main()
