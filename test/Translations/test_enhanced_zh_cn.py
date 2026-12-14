"""Offline regression checks for the enhanced Chinese settings and planning catalogs."""

import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]


def catalog(kind):
    ts = ET.parse(ROOT / f"translations/qgc_{kind}_enhanced_zh_CN.ts")
    return {(ctx.findtext("name"), msg.findtext("source")): msg.findtext("translation")
            for ctx in ts.findall("context") for msg in ctx.findall("message")
            if not msg.find("translation").get("type")}


class EnhancedChineseTest(unittest.TestCase):
    def test_settings_and_planning(self):
        translations = catalog("source")
        for context, source in [
            ("AppSettings", "System"), ("FileDialog", "File name"),
            ("OfflineMapInfo", "Default Tile Set"), ("OfflineMapInfo", " (%1 tiles)"),
            ("QGCMapEngineManager", "Tile Set %1"), ("MapLayerNames", "Hybrid"),
            ("MapLayerNames", "Custom"),
            ("PlanToolBarIndicators", "%1 days %2"), ("PlanView", "Pattern"),
            ("SurveyComplexItem", "Survey"), ("CorridorScanComplexItem", "Corridor Scan"),
            ("StructureScanComplexItem", "Structure Scan"),
        ]:
            text = translations[context, source]
            self.assertRegex(text, r"[\u4e00-\u9fff]")
            self.assertEqual(sorted(re.findall(r"%\d+", source)), sorted(re.findall(r"%\d+", text)))
        for name in ("Airship", "Fixed Wing", "Rover-Boat", "Sub", "Multi-Rotor", "VTOL", "Generic", "Unknown"):
            self.assertRegex(translations["Vehicle Class", name], r"[\u4e00-\u9fff]")

    def test_serial_prompt(self):
        [(source, text)] = [(s, t) for (c, s), t in catalog("source").items()
                            if c == "QGCApplication" and "sudo usermod" in s]
        self.assertEqual(re.findall(r"<[^>]+>", text), re.findall(r"<[^>]+>", source))
        self.assertEqual(text[text.index("<pre>"):], source[source.index("<pre>"):])

    def test_mission_metadata(self):
        translations = catalog("json")
        folder = ROOT / "src/MissionManager"
        vtol = "VTOLLandingPattern.FactMetaData.json"
        for fact in json.loads((folder / vtol).read_text(encoding="utf-8"))["QGC.MetaData.Facts"]:
            self.assertRegex(translations[vtol, fact["shortDesc"]], r"[\u4e00-\u9fff]")
        common = "MavCmdInfoCommon.json"
        commands = {cmd["id"]: cmd for cmd in json.loads((folder / common).read_text(encoding="utf-8"))["mavCmdInfo"]}
        self.assertIn("PWM", translations[common, commands[183]["description"]])
        self.assertIn("循环", translations[common, commands[184]["description"]])
        for command, expected in [(92, "引导"), (179, "返航点"), (184, "舵机"), (212, "自动调参"), (222, "引导")]:
            self.assertIn(expected, translations[common, commands[command]["friendlyName"]])
        self.assertIn("开关状态", translations[common, commands[181]["description"]])
        self.assertIn("U-blox", translations["RTK.SettingsGroup.json", "Survey in accuracy (U-blox only)"])


if __name__ == "__main__":
    unittest.main()
