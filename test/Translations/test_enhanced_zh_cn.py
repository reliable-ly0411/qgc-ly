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
            ("FileDialog", "Filter"), ("PlanView", "Save Plan"),
            ("PlanView", "Create complex pattern:"),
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

    def test_plan_files(self):
        translations = catalog("source")
        self.assertIn("(*.%1)", translations["PlanMasterController", "Plan Files (*.%1)"])
        # JsonHelper reports plan validation errors through QObject::tr.
        missing = translations["QObject", "The following required keys are missing: %1"]
        self.assertIn("%1", missing)
        self.assertRegex(missing, "字段|键")
        self.assertNotIn("密钥", missing)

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

    def test_mission_label_meanings(self):
        # Resolve the text actually used by each command, including enum value order.
        translations = catalog("json")
        path = ROOT / "src/MissionManager/MavCmdInfoCommon.json"
        commands = {item["id"]: item for item in json.loads(path.read_text(encoding="utf-8"))["mavCmdInfo"]}

        def label(source):
            return translations[path.name, source]

        for command, expected in [(18, "盘旋（圈数）"), (19, "盘旋（时间）"), (191, "复飞"),
                                  (400, "解锁/上锁"), (410, "获取返航点")]:
            with self.subTest(command=command):
                self.assertEqual(label(commands[command]["friendlyName"]), expected)
        self.assertEqual(label(commands[18]["param1"]["label"]), "盘旋圈数")
        self.assertEqual(label(commands[81]["param4"]["label"]), "目标航向")
        self.assertIn("水平", label(commands[222]["param4"]["label"]))

        for command, field, expected in [
            (206, "param3", {"0": "No Trigger (不触发)", "1": "Once Immediately (立即触发一次)"}),
            (210, "param1", {"0": "Normal (正常飞行)", "1": "Inverted (倒飞)"}),
            (4501, "param2", {"0": "False (否)", "1": "True (是)"}),
        ]:
            with self.subTest(command=command, field=field):
                param = commands[command][field]
                values = param["enumValues"].split(",")
                labels = label(param["enumStrings"]).split(",")
                self.assertEqual(len(labels), len(values))
                self.assertEqual(dict(zip(values, labels)), expected)

    def test_missing_parameter_setting(self):
        path = ROOT / "src/Settings/App.SettingsGroup.json"
        settings = json.loads(path.read_text(encoding="utf-8"))["QGC.MetaData.Facts"]
        warning = next(f for f in settings if f["name"] == "showMissingParameterDialog")
        self.assertIn("缺少参数", catalog("json")[path.name, warning["shortDesc"]])


if __name__ == "__main__":
    unittest.main()
