"""Offline setup checks. Put Qt 6 lupdate, lrelease and qmltestrunner on PATH."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"


class SetupDisplay(unittest.TestCase):
    def test_catalog(self):
        source_ts = ROOT / "translations/qgc_source_enhanced_zh_CN.ts"
        catalog = ET.parse(source_ts)
        labels = {(c.findtext("name"), m.findtext("source")): m.findtext("translation")
                  for c in catalog.findall("context") for m in c.findall("message")
                  if m.find("translation").get("type") != "unfinished"}
        for context in ("APMRadioComponentSummary", "PX4RadioComponentSummary",
                        "APMTuningComponentCopter", "RadioComponent", "JoystickConfigGeneral",
                        "PX4TuningComponentCopterRate", "PX4TuningComponentCopterAttitude",
                        "PX4TuningComponentPlaneRate"):
            self.assertEqual(labels[context, "Yaw"], "偏航")
        self.assertEqual(labels["GeoTagPage", "Select image directory"], "选择图像目录")
        self.assertEqual(labels["QGCCorePlugin", "MAVLink Console"], "MAVLink 控制台")
        self.assertEqual(labels["QGCCorePlugin", "MAVLink Inspector"], "MAVLink 检测")
        self.assertEqual(labels["PIDTuning", "Response"], "响应")
        self.assertEqual(labels["PIDTuning", "Setpoint"], "设定值")
        self.assertEqual(labels["APMSensorsComponent", "None"], "无旋转")
        for text in labels.values():
            self.assertNotIn("电机电机", text or "")
            self.assertNotIn("返回返航", text or "")

        pages = ("APMSensorsComponent APMSubMotorComponent APMTuningComponentCopter "
                 "SetupView GripperMenu AirLinkSettings PowerComponentSummary "
                 "RallyPointEditorHeader ESP8266ComponentSummary JoystickConfig").split()
        files = [next(SRC.rglob(page + ".qml")) for page in pages]
        files.extend((SRC / "AutoPilotPlugins/PX4").glob("PX4TuningComponent*.qml"))
        with tempfile.TemporaryDirectory() as directory:
            extracted = Path(directory) / "setup.ts"
            subprocess.run(["lupdate", *files, "-ts", extracted], check=True)
            keys = set()
            legend_pages = {}
            for context in ET.parse(extracted).findall("context"):
                for message in context.findall("message"):
                    key = context.findtext("name"), message.findtext("source")
                    keys.add(key)
                    if key[0] == "PIDTuning" and key[1] in ("Response", "Setpoint"):
                        legend_pages[key[1]] = {Path(loc.get("filename")).stem for loc in message.findall("location")}
                    self.assertTrue(labels.get(key), key)
                    if "href=" in key[1]:
                        self.assertEqual(re.findall('href="([^"]+)"', key[1]),
                                         re.findall('href="([^"]+)"', labels[key]))

            # A hard-coded caption disappears from lupdate even if its old TS entry remains.
            required = {
                "APMSensorsComponent": ("Simple Accelerometer Calibration", "CompassMot", "None"),
                "PowerComponentSummary": ("Battery Source", "N/A"),
                "APMSubMotorComponent": ("Auto-Detect Directions",),
                "APMTuningComponentCopter": ("Rate", "Yaw"),
                "PIDTuning": ("Response", "Setpoint"),
                "PX4TuningComponentCopterRate": ("Rate", "Disabled"),
                "PX4TuningComponentCopterAttitude": ("Attitude",),
                "PX4TuningComponentCopterPosition": ("Position",),
                "PX4TuningComponentCopterVelocity": ("Velocity",),
                "PX4TuningComponentPlaneAttitude": ("Attitude",),
                "PX4TuningComponentPlaneRate": ("Rate",),
                "GripperMenu": ("Select one action",),
                "AirLinkSettings": ("Forgot Your AirLink Password?",),
                "ESP8266ComponentSummary": ("WiFi AP SSID", "WiFi AP Password"),
                "JoystickConfig": ("Joystick", "Button Assigment"),
                "RallyPointEditorHeader": ("Rally Points",
                                           "Rally Points provide alternate landing points when performing a Return to Launch (RTL)."),
                "SetupView": ("Click Firmware on the left to upgrade your vehicle.",),
            }
            for context, sources in required.items():
                for source in sources:
                    self.assertIn((context, source), keys, (context, source))
                    self.assertNotEqual(labels[context, source], source)
            for page in required:
                if "TuningComponent" in page:
                    for legend in ("Response", "Setpoint"):
                        self.assertIn(page, legend_pages[legend], (page, legend))
            rate = "PX4TuningComponentCopterRate"
            for prefix in ("Airmode (disable during tuning)", "Thrust curve"):
                self.assertTrue(any(c == rate and s.startswith(prefix) for c, s in keys), prefix)
            # These legacy strings are in commented QML. Check the resource, not UI visibility.
            extra = {
                ("JoystickConfig", "Joystick Setup is used to configure and calibrate joysticks."),
                ("ESP8266ComponentSummary", "WiFi STA SSID"),
                ("ESP8266ComponentSummary", "WiFi STA Password"),
                ("RallyPointEditorHeader", "Click in the map to add new rally points."),
                ("RallyPointEditorHeader", "This vehicle does not support Rally Points."),
            }
            extra.update(("QGCCorePlugin", name) for name in ("MAVLink Inspector", "MAVLink Console", "GeoTag Images"))
            extra.update((context, "Yaw") for context in ("APMRadioComponentSummary", "PX4RadioComponentSummary",
                                                         "RadioComponent", "JoystickConfigGeneral"))
            extra.update({("MainWindow", "Analyze Tools"), ("GeoTagPage", "Select image directory")})
            for key in extra:
                self.assertNotEqual(labels[key], key[1], key)
            qm = Path(directory) / "setup.qm"
            subprocess.run(["lrelease", "-silent", "-nounfinished", source_ts, "-qm", qm], check=True)
            test = Path(directory) / "tst_catalog.qml"
            rows = [(c, s, labels[c, s]) for c, s in sorted(keys | extra)]
            test.write_text("""
import QtTest
TestCase {
    name: "SetupCatalog"
    function test_compiled() {
        for (const [context, source, expected] of ROWS)
            compare(qsTranslate(context, source), expected, context + ": " + source)
    }
}
""".replace("ROWS", json.dumps(rows)))
            subprocess.run(["qmltestrunner", "-input", test, "-translation", qm], check=True, timeout=20,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))

    def test_fence_summary(self):
        # Isolate the type row's live binding, without loading a controller or firmware data.
        page = (SRC / "AutoPilotPlugins/APM/APMSafetyComponentSummary.qml").read_text()
        start = page.index("valueText:", page.index('qsTr("GeoFence:")'))
        binding = page[start:page.index("visible:", start)]
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "tst_fence.qml"
            test.write_text("""
import QtQuick
import QtTest
TestCase {
    name: "FenceSummary"
    property var _copterFenceEnable: ({value: 1})
    property QtObject _copterFenceType: QtObject {
        property int rawValue: 3
        readonly property int value: rawValue
        property var bitmaskValues: [4, 1]
        property var bitmaskStrings: ["Polygon", "Altitude"]
    }
    property string BINDING
    function test_labels() {
        compare(valueText, "Altitude,Circle")
        const fact = _copterFenceType
        fact.rawValue = 5
        compare(valueText, "Polygon, Altitude")
        fact.bitmaskStrings = ["多边形", "最高高度"]
        compare(valueText, "多边形, 最高高度")
        fact.rawValue = 13
        compare(valueText, "13") // Missing bit must not produce a partial list.
        fact.rawValue = 5
        fact.bitmaskStrings = ["Polygon", " "]
        compare(valueText, "5")
        fact.bitmaskValues = [4, 1, 4]
        fact.bitmaskStrings = ["A", "B", "C"]
        compare(valueText, "5")
        fact.bitmaskStrings = ["Polygon"]
        compare(valueText, "5")
        fact.bitmaskValues = [5]
        compare(valueText, "5") // Composite metadata entry is not a single bit.
        fact.rawValue = 0
        compare(valueText, "Disabled")
        fact.rawValue = 1
        compare(valueText, "Altitude")
        _copterFenceEnable = {value: 0}
        compare(valueText, "Disabled")
        _copterFenceType = null
        compare(valueText, "")
    }
}
""".replace("BINDING", binding))
            subprocess.run(["qmltestrunner", "-input", test], check=True, timeout=15,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))

    def test_position_mode_options(self):
        # Exercise both real header layouts with current and legacy PX4 enum names.
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            (tmp / "QGCLabel.qml").write_text("import QtQuick\nText {}")
            (tmp / "FactComboBox.qml").write_text("""import QtQuick
Item {
    property var fact
    property bool indexModel
    property bool sizeToContents
}
""")
            for page in ("Position", "Velocity"):
                source = (SRC / f"AutoPilotPlugins/PX4/PX4TuningComponentCopter{page}.qml").read_text()
                header = source[source.index("GridLayout {"):source.index("PIDTuning {")]
                (tmp / f"tst_{page}.qml").write_text("""
import QtQuick
import QtQuick.Layouts
import QtTest
Item {
    property var _mcPosMode: options
    QtObject {
        id: options
        property list<string> rawEnumStrings: ["Direct velocity", "Acceleration based"]
    }
    HEADER
    TestCase {
        name: "PAGE"
        when: windowShown
        function test_options() {
            const label = grid.children[0]
            compare(label.text, "Position control mode:")
            verify(grid.children[1].sizeToContents)
            options.rawEnumStrings = ["Simple"]
            verify(label.text.includes("simple"))
            options.rawEnumStrings = ["Simple variant"]
            compare(label.text, "Position control mode:")
            _mcPosMode = null
            verify(!label.visible)
        }
    }
}
""".replace("HEADER", header.replace("GridLayout {", "GridLayout { id: grid")).replace("PAGE", page))
            subprocess.run(["qmltestrunner", "-input", tmp], check=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QSG_RHI_BACKEND="software"))

    def test_geotag_scroll(self):
        # Load the actual form and button layouts without a controller or filesystem dialogs.
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            modules = tmp / "QGroundControl"
            for name in ["", "Controllers", "Controls", "Palette", "ScreenTools"]:
                folder = modules / name
                folder.mkdir(exist_ok=True)
                uri = "QGroundControl" + ("." + name if name else "")
                (folder / "qmldir").write_text(f"module {uri}\nPlaceholder 1.0 Placeholder.qml\n")
                (folder / "Placeholder.qml").write_text("import QtQuick\nQtObject {}")
            (modules / "ScreenTools/qmldir").write_text(
                "module QGroundControl.ScreenTools\nsingleton ScreenTools 1.0 ScreenTools.qml\n")
            (modules / "ScreenTools/ScreenTools.qml").write_text("""
pragma Singleton
import QtQuick
QtObject {
    property int defaultFontPixelWidth: 10
    property int defaultFontPixelHeight: 22
    property int defaultFontPointSize: 12
    property int mediumFontPointSize: 15
    property int largeFontPointSize: 18
    property string normalFontFamily: "Open Sans"
    property int implicitButtonHeight: 35
    property int implicitButtonWidth: 50
    property int buttonBorderRadius: 5
    property bool isShortScreen: false
    property bool isMobile: false
}
""")
            (tmp / "QGCPalette.qml").write_text("""
import QtQuick
QtObject {
    enum Theme { Light, Dark }
    property int globalTheme: 1
    property bool colorGroupEnabled
    property color text: "white"
    property color button: "gray"
    property color buttonText: "white"
    property color buttonHighlight: "blue"
    property color buttonBorder: "white"
}
""")
            (tmp / "QGCColoredImage.qml").write_text('import QtQuick\nItem { property color color; property url source; property size sourceSize; property int fillMode }')
            (tmp / "QGCFileDialog.qml").write_text("""
import QtQuick
QtObject {
    property string title
    property var nameFilters
    property string defaultSuffix
    property bool selectFolder
    signal acceptedForLoad(string file)
}
""")
            for name in ("AnalyzePage", "QGCButton", "QGCLabel"):
                filename = name + ".qml"
                (tmp / filename).write_bytes((SRC / "QmlControls" / filename).read_bytes())
            (tmp / "GeoTagPage.qml").write_bytes((SRC / "AnalyzeView/GeoTagPage.qml").read_bytes())
            test = tmp / "tst_geo.qml"
            test.write_text("""
import QtQuick
import QtQuick.Controls
import QtTest
Item {
    width: 944
    height: 566
    QGCPalette { id: qgcPal }
    property var geoController: ({progress: 0, errorMessage: "", logFile: "",
                                  imageDirectory: "", saveDirectory: "", inProgress: false})
    Item {
        x: 186; y: 66; width: 758; height: 410
        GeoTagPage { id: page; pageName: "地理标记图像" }
    }
    TestCase {
        name: "GeoTagLayout"
        when: windowShown
        function find(item, predicate) {
            if (predicate(item)) return item
            for (const child of item.children) {
                const match = find(child, predicate)
                if (match) return match
            }
            return null
        }
        function test_reachButtons() {
            const view = find(page, c => c instanceof ScrollView)
            verify(view !== null)
            const flick = view.contentItem
            tryVerify(() => flick.contentHeight > flick.height)
            for (const caption of ["选择图像目录", "（可选）选择保存目录", "开始标记"]) {
                const button = find(page, c => c instanceof Button && c.text === caption)
                verify(button !== null)
                flick.contentY = Math.min(flick.contentHeight - flick.height,
                                          button.mapToItem(flick.contentItem, 0, 0).y)
                verify(button.mapToItem(flick, 0, 0).y >= -0.5)
                verify(button.mapToItem(flick, 0, button.height).y <= flick.height + 0.5)
            }
        }
    }
}
""")
            qm = tmp / "source.qm"
            subprocess.run(["lrelease", "-nounfinished", ROOT / "translations/qgc_source_enhanced_zh_CN.ts",
                            "-qm", qm], check=True)
            subprocess.run(["qmltestrunner", "-input", test, "-import", tmp, "-translation", qm], check=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                                    QT_QUICK_CONTROLS_STYLE="Basic"))

    def test_slider_and_heading(self):
        # Exercise the actual bindings without loading a parameter controller.
        panel = (SRC / "QmlControls/FactSliderPanel.qml").read_text()
        start = panel.rindex("Item {", 0, panel.index("id: leftValueLabel"))
        end = panel.index("QGCLabel {", panel.index("id: rightValueLabel"))
        labels = panel[start:end].replace("QGCLabel {", "Label {")
        toolbar = (SRC / "QmlControls/PlanToolBarIndicators.qml").read_text()
        heading = next(line for line in toolbar.splitlines() if "string _headingText:" in line)
        qml = """
import QtQuick
import QtQuick.Controls
import QtTest
Item {
    width: 944
    height: 566
    property real _margins: 18
    property real _heading: NaN
    property real _azimuth: 90
    HEADING
    Slider {
        id: slider
        from: 0.001
        to: 0.5
        property var _fact: slider
    }
    Item {
        id: panel
        y: 60
        height: 100
        LABELS
        TestCase {
            name: "SetupDisplay"
            when: windowShown
            function test_layout() {
                compare(_headingText, "-.-")
                _azimuth = NaN
                _heading = 65.3
                compare(_headingText, "65")
                for (const w of [320, 160, 100, leftValueLabel.width + rightValueLabel.width - 1]) {
                    panel.width = w
                    for (const v of [0.001, 0.002, 0.135, 0.49999, 0.5]) {
                        slider.value = v
                        const label = currentValueLabel
                        compare(label.visible, v !== slider.from && v !== slider.to)
                        verify(rightValueLabel.x >= leftValueLabel.width || rightValueLabel.y >= leftValueLabel.height)
                        verify(rightValueLabel.y + rightValueLabel.height <= rightValueLabel.parent.height)
                        if (!label.visible) continue
                        verify(label.x >= 0 && label.x + label.width <= w)
                        for (const edge of [leftValueLabel, rightValueLabel]) {
                            verify(label.y >= edge.y + edge.height || label.x >= edge.x + edge.width ||
                                   label.x + label.width <= edge.x)
                        }
                    }
                }
            }
        }
    }
}
""".replace("LABELS", labels).replace("HEADING", heading)
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "tst_setup.qml"
            test.write_text(qml)
            subprocess.run(["qmltestrunner", "-input", test], check=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QSG_RHI_BACKEND="software"))


if __name__ == "__main__":
    unittest.main()
