"""Offline checks for the 4.4.5 enhanced catalogs. Help text is data only."""

import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]


def catalog(kind):
    ts = ROOT / f"translations/qgc_{kind}_enhanced_zh_CN.ts"
    return {(ctx.findtext("name"), msg.findtext("source")): tr.text
            for ctx in ET.parse(ts).findall("context") for msg in ctx.findall("message")
            for tr in msg.findall("translation") if tr.text and not tr.get("type")}


class EnhancedCatalog(unittest.TestCase):
    def test_radio_and_gripper_labels(self):
        labels = catalog("source")
        for path, source, expected in [
            ("AutoPilotPlugins/Common/RadioComponent", "Yaw", "偏航"),
            ("FlightDisplay/GuidedActionGripper", "Gripper", "夹爪"),
            ("FlightDisplay/GripperMenu", "Select one action", "选择操作"),
            ("FlightDisplay/GripperMenu", "Grab", "抓取"),
            ("FlightDisplay/GripperMenu", "Release", "释放"),
            ("FlightDisplay/GuidedActionsController", "Gripper Function", "夹爪功能"),
            ("FlightDisplay/GuidedActionsController", "Grab or Release the cargo", "抓取或释放货物"),
        ]:
            with self.subTest(path=path, source=source):
                qml = ROOT / "src" / (path + ".qml")
                self.assertIn(f'qsTr("{source}")', qml.read_text())
                self.assertEqual(labels[qml.stem, source], expected)

    def test_serial_help(self):
        entries = [(s, t) for (ctx, s), t in catalog("source").items()
                   if ctx == "QGCApplication" and "dialout" in s]
        self.assertEqual(len(entries), 2)
        for source, text in entries:
            with self.subTest(source=source):
                self.assertEqual(re.findall(r"<[^>]+>|%\d+", text), re.findall(r"<[^>]+>|%\d+", source))
                self.assertEqual(text[text.index("<pre>"):], source[source.index("<pre>"):])
                self.assertIn("Ubuntu", text)
                self.assertIn("串口", text)

    def test_json_keys(self):
        labels = catalog("source")
        for ctx, source in [
            ("QObject", "The following required keys are missing: %1"),
            ("QObject", "Incorrect value type - key:type:expected %1:%2:%3"),
            ("QObject", "Incorrect file type key expected:%1 actual:%2"),
            ("FirmwareImage", "Firmware file has invalid key: %1"),
        ]:
            with self.subTest(source=source):
                text = labels[ctx, source]
                self.assertIn("字段", text)
                self.assertNotIn("密钥", text)
                self.assertEqual(re.findall(r"%\d+", text), re.findall(r"%\d+", source))

    def test_metadata(self):
        labels = catalog("json")
        for name in ("Settings/RTK.SettingsGroup.json", "MissionManager/VTOLLandingPattern.FactMetaData.json"):
            path = ROOT / "src" / name
            facts = json.loads(path.read_text(encoding="utf-8"))["QGC.MetaData.Facts"]
            self.assertTrue(facts)
            for fact in facts:
                text = labels[path.name, fact["shortDesc"]]
                self.assertRegex(text, r"[\u4e00-\u9fff]")
                if fact["name"] == "surveyInAccuracyLimit":
                    self.assertIn("U-blox", text)
                    self.assertIn("测定精度", text)

    def test_vehicle_class_catalog(self):
        labels = catalog("source")
        source = (ROOT / "src/comm/QGCMAVLink.cc").read_text(encoding="utf-8")
        names = re.findall(r'QT_TRANSLATE_NOOP\("Vehicle Class", "([^"]+)"\)', source)
        self.assertEqual(len(names), 8)
        for name in names:
            self.assertRegex(labels["Vehicle Class", name], r"[\u4e00-\u9fff]")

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
            (206, "param3", {"0": "不触发 (No Trigger)", "1": "立即触发一次 (Once Immediately)"}),
            (210, "param1", {"0": "正常飞行 (Normal)", "1": "倒飞 (Inverted)"}),
            (4501, "param2", {"0": "否 (False)", "1": "是 (True)"}),
        ]:
            with self.subTest(command=command, field=field):
                param = commands[command][field]
                values = param["enumValues"].split(",")
                labels = label(param["enumStrings"]).split(",")
                self.assertEqual(len(labels), len(values))
                self.assertEqual(dict(zip(values, labels)), expected)

    def test_settings_metadata(self):
        labels = catalog("json")
        folder = ROOT / "src/Settings"
        app = folder / "App.SettingsGroup.json"
        settings = json.loads(app.read_text(encoding="utf-8"))["QGC.MetaData.Facts"]
        warning = next(f for f in settings if f["name"] == "showMissingParameterDialog")
        self.assertIn("缺少参数", labels[app.name, warning["shortDesc"]])
        for name in ("GimbalController.SettingsGroup.json", "RemoteID.SettingsGroup.json"):
            group = json.loads((folder / name).read_text(encoding="utf-8"))
            for fact in group["QGC.MetaData.Facts"]:
                if "enumStrings" not in fact:
                    continue
                with self.subTest(file=name, fact=fact["name"]):
                    text = labels[name, fact["enumStrings"]]
                    self.assertEqual(len(text.split(",")), len(fact["enumValues"].split(",")))
                    if fact["enumStrings"] != "CAA":
                        self.assertRegex(text, r"[\u4e00-\u9fff]")


if __name__ == "__main__":
    unittest.main()
