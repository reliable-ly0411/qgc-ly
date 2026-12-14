"""Offline checks for PID display strings. Run with Qt 5 lupdate on PATH."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
PX4 = ROOT / "src/AutoPilotPlugins/PX4"
APM = ROOT / "src/AutoPilotPlugins/APM/APMTuningComponentCopter.qml"
PID = ROOT / "src/QmlControls/PIDTuning.qml"


def messages(path):
    for context in ET.parse(path).findall("context"):
        for msg in context.findall("message"):
            tr = msg.find("translation")
            yield (context.findtext("name"), msg.findtext("source")), (
                tr.text if tr is not None and not tr.get("type") else None
            )


class PIDTranslations(unittest.TestCase):
    def test_enhanced_catalog(self):
        catalog = dict(messages(ROOT / "translations/qgc_source_enhanced_zh_CN.ts"))
        files = [PID, APM, *sorted(PX4.glob("PX4TuningComponent*.qml"))]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "pid.ts"
            subprocess.run(["lupdate", *files, "-ts", output], check=True)
            extracted = dict(messages(output))
        for key in extracted:
            self.assertTrue(catalog.get(key), key)
            source = key[1]
            if "href=" in source:
                self.assertEqual(re.findall('href="([^"]+)"', source),
                                 re.findall('href="([^"]+)"', catalog[key]))
            if source == "Yaw":
                self.assertEqual(catalog[key], "偏航")
        for context, source, label in [
            ("PIDTuning", "Response", "响应"), ("PIDTuning", "Setpoint", "设定值"),
            ("APMTuningComponentCopter", "Rate", "角速度"),
            ("PX4TuningComponentPlaneAll", "Rate Controller", "角速度控制器"),
            ("PX4TuningComponentPlaneAll", "Attitude Controller", "姿态控制器"),
            ("PX4TuningComponentCopterRate", "Disabled", "禁用"),
        ]:
            self.assertIn((context, source), extracted)
            self.assertEqual(catalog[context, source], label)
        for page in files:
            self.assertNotRegex(page.read_text(), r'(?:name|title):\s*"(Response|Setpoint|Rate|Attitude|Position|Velocity)"')

    def test_airmode_labels(self):
        xml = ROOT / "src/FirmwarePlugin/PX4/PX4ParameterFactMetaData.xml"
        values = ET.parse(xml).findall(".//parameter[@name='MC_AIRMODE']/values/value")
        page = (PX4 / "PX4TuningComponentCopterRate.qml").read_text()
        combo = page.split("FactComboBox {", 1)[1].split("QGCLabel {", 1)[0]
        self.assertTrue(values)
        for value in values:
            self.assertIn(f'case "{value.text}": return qsTr("{value.text}")', combo)
        self.assertIn("default: return label", combo)
        self.assertRegex(combo, r"indexModel:\s*false")
        self.assertNotRegex(combo, r"\b(model:|onActivated:)")


if __name__ == "__main__":
    unittest.main()
