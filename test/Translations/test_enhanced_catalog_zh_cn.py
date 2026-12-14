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


if __name__ == "__main__":
    unittest.main()
