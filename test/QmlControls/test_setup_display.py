"""Offline setup checks. Put Qt 6 lupdate and qmltestrunner on PATH."""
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
        catalog = ET.parse(ROOT / "translations/qgc_source_enhanced_zh_CN.ts")
        labels = {(c.findtext("name"), m.findtext("source")): m.findtext("translation")
                  for c in catalog.findall("context") for m in c.findall("message")
                  if m.find("translation").get("type") != "unfinished"}
        for context in ("APMRadioComponentSummary", "PX4RadioComponentSummary",
                        "APMTuningComponentCopter", "RadioComponent"):
            self.assertEqual(labels[context, "Yaw"], "偏航")
        self.assertEqual(labels["GeoTagPage", "Select image directory"], "选择图像目录")
        self.assertEqual(labels["QGCCorePlugin", "MAVLink Console"], "MAVLink 控制台")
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
            for context in ET.parse(extracted).findall("context"):
                for message in context.findall("message"):
                    key = context.findtext("name"), message.findtext("source")
                    self.assertTrue(labels.get(key), key)
                    if "href=" in key[1]:
                        self.assertEqual(re.findall('href="([^"]+)"', key[1]),
                                         re.findall('href="([^"]+)"', labels[key]))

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
                for (const w of [320, 160, 100]) {
                    panel.width = w
                    for (const v of [0.001, 0.002, 0.135, 0.49999, 0.5]) {
                        slider.value = v
                        const label = currentValueLabel
                        compare(label.visible, v !== slider.from && v !== slider.to)
                        if (!label.visible) continue
                        verify(label.x >= 0 && label.x + label.width <= w)
                        for (const edge of [leftValueLabel, rightValueLabel]) {
                            verify(label.y >= edge.height || label.x >= edge.x + edge.width ||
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
