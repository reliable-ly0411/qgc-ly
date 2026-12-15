"""Exercise the Plan statistics at a narrow viewport with Qt 6 tools on PATH."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PlanStatistics(unittest.TestCase):
    def test_visible_values(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            controls = ROOT / "src/QmlControls"
            # Retain both production layouts and inject an offline controller.
            for name in ("PlanToolBarIndicators.qml", "PlanViewToolBar.qml"):
                source = (controls / name).read_text()
                source = re.sub(r"^import QGroundControl.*$", "", source, flags=re.M)
                source = source.replace("ScreenTools.", "metrics.").replace("QGroundControl.", "mock.")
                (tmp / name).write_text(source)
            for name, base in {
                "QGCLabel": "Text { }",
                "QGCPalette": "QtObject { property color window: 'gray'; property color toolbarBackground: 'black'; property color colorGreen: 'green'; property int globalTheme: 0 }",
                "QGCButton": "Button { property bool primary }",
                "QGCMouseArea": "MouseArea { }",
                "QGCFlickable": "Flickable { clip: true }",
            }.items():
                (tmp / (name + ".qml")).write_text("import QtQuick\nimport QtQuick.Controls\n" + base)
            test = tmp / "tst_plan.qml"
            test.write_text("""
import QtQuick
import QtTest
Item {
    id: root
    width: 600; height: 55
    QtObject {
        id: metrics
        property int defaultFontPixelWidth: 7
        property real defaultFontPointSize: 10
        property real smallFontPointSize: 7
        property real largeFontPointSize: 14
        property bool isMobile: false
        property int toolbarHeight: 55
    }
    QtObject {
        id: mock
        property QtObject multiVehicleManager: QtObject { property var activeVehicle: null }
        property bool utmspSupported: false
        property QtObject unitsConversion: QtObject {
            property string appSettingsHorizontalDistanceUnitsString: "m"
            property string appSettingsVerticalDistanceUnitsString: "m"
            function metersToAppSettingsVerticalDistanceUnits(v) { return v }
            function metersToAppSettingsHorizontalDistanceUnits(v) { return v }
        }
    }
    PlanViewToolBar {
        id: bar
        planMasterController: QtObject {
            property bool offline: true
            property bool dirty: false
            property bool syncInProgress: false
            property QtObject missionController: QtObject {
                property real progressPct: 0
                property bool dirty: false
                property int batteryChangePoint: -1
                property int batteriesRequired: -1
                property var visualItems: []
                property var currentPlanViewItem: ({distance: 0, altDifference: 0, azimuth: 0, command: 0,
                                                    specifiesCoordinate: true, missionVehicleYaw: NaN})
                property real missionPlannedDistance: 0
                property real missionTime: 0
                property real missionMaxTelemetry: 0
            }
        }
    }
    TestCase {
        name: "PlanStatistics"
        when: windowShown
        function test_widths() {
            const flick = bar.children.find(c => c instanceof Flickable)
            verify(!!flick)
            for (const w of [1100, 600, 320, 600, 1100]) {
                root.width = w
                wait(35)
                console.log(w, flick.width, flick.contentWidth)
                if (w >= 600) {
                    verify(flick.contentWidth <= flick.width, "Values must fit the initial view")
                    compare(flick.contentX, 0)
                } else {
                    verify(flick.contentWidth > flick.width)
                    flick.contentX = flick.contentWidth - flick.width
                    verify(flick.contentX > 0)
                }
            }
        }
    }
}
""")
            for lang in ("en", "zh_CN", "enhanced_zh_CN"):
                with self.subTest(lang=lang):
                    command = ["qmltestrunner", "-input", test]
                    if lang != "en":
                        qm = tmp / "source.qm"
                        ts = ROOT / "translations" / ("qgc_source_" + lang + ".ts")
                        subprocess.run(["lrelease", "-silent", "-nounfinished", ts, "-qm", qm], check=True)
                        command += ["-translation", qm]
                    subprocess.run(command, check=True, env=dict(os.environ, QT_QPA_PLATFORM="offscreen",
                                   QT_QUICK_BACKEND="software", QT_QUICK_CONTROLS_STYLE="Basic"))


if __name__ == "__main__":
    unittest.main()
