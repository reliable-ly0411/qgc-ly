"""Offline checks for translated QGC JSON enums. No Qt build required."""

import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]


def enum_pairs(node):
    if isinstance(node, dict):
        if "enumStrings" in node:
            yield node["enumStrings"], node["enumValues"]
        for child in node.values():
            yield from enum_pairs(child)
    elif isinstance(node, list):
        for child in node:
            yield from enum_pairs(child)


def metadata_enums():
    # Start with live JSON, not TS comments: stream rates use shared defines,
    # and one source string can occur with several different value lists.
    for path in (ROOT / "src").rglob("*.json"):
        raw = path.read_bytes()
        if b'"enumStrings"' not in raw:
            continue
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("fileType") not in ("FactMetaData", "MavCmdInfo"):
            continue
        defines = {"QGC.MetaData.Defines." + k: v for k, v in data.get("QGC.MetaData.Defines", {}).items()}
        for labels, values in enum_pairs(data):
            yield path.name, defines.get(labels, labels), defines.get(values, values)


def catalog(path):
    # Default lrelease includes nonempty unfinished translations.
    return {(ctx.findtext("name"), msg.findtext("source")): tr.text
            for ctx in ET.parse(path).findall("context") for msg in ctx.findall("message")
            for tr in msg.findall("translation")
            if tr.get("type") not in ("obsolete", "vanished") and tr.text}


class ChineseJsonEnums(unittest.TestCase):
    def split_items(self, text):
        # FactMetaData::splitTranslatedList accepts all three separators.
        # Keep empty fields here so a skipped field cannot mask an extra comma.
        items = [item.strip() for item in re.split("[,，、]", text)]
        self.assertNotIn("", items, text)
        return items

    def test_enhanced_dropdown_labels(self):
        # Editable metadata only. Telemetry, language names and device identifiers
        # are deliberately left intact. Pair each translation with its own key.
        labels = catalog(ROOT / "translations/qgc_json_enhanced_zh_CN.ts")
        for context, source, values, *active in metadata_enums():
            if (active and not active[0]) or context.endswith("Fact.json") or source.startswith("System,"):
                continue
            with self.subTest(context=context, source=source):
                translated = self.split_items(labels.get((context, source), source))
                self.assertEqual(len(translated), len(self.split_items(values)))
                for raw, display in zip(self.split_items(source), translated):
                    if re.search("[一-龥]", display):
                        prefix = f"{raw} ("
                        self.assertTrue(display.startswith(prefix) and display.endswith(")"), display)
                        self.assertEqual(display.count(prefix), 1, display)

        ui = catalog(ROOT / "translations/qgc_source_enhanced_zh_CN.ts")
        units = (ROOT / "src/Settings/UnitsSettings.cc").read_text(encoding="utf-8")
        for unit in re.findall(r'<< UnitsSettings::tr\("([^"]+)"\)', units):
            self.assertTrue(ui["UnitsSettings", unit].startswith(f"{unit} ("))
        self.assertEqual(ui["VideoSettings", "RTSP Video Stream"], "RTSP Video Stream (RTSP 视频流)")
        self.assertEqual(ui["StructureScanEditor", "Start Scan From Top"], "Start Scan From Top (从顶部开始扫描)")

    def test_enum_alignment(self):
        enums = list(metadata_enums())
        self.assertTrue(enums)
        for suffix in ("zh_CN", "enhanced_zh_CN"):
            translations = catalog(ROOT / f"translations/qgc_json_{suffix}.ts")
            for context, source, values in enums:
                with self.subTest(catalog=suffix, context=context, source=source):
                    expected = len(self.split_items(values))
                    self.assertEqual(len(self.split_items(source)), expected)
                    text = translations.get((context, source), source)
                    self.assertEqual(len(self.split_items(text)), expected, text)

            # Guard the two reported regressions against fallback and reordering.
            with self.subTest(catalog=suffix):
                enhanced = suffix == "enhanced_zh_CN"
                self.assertEqual(self.split_items(translations["APM-MavCmdInfoCommon.json", "Enable,Disable"]),
                                 ["Enable (启用)", "Disable (禁用)"] if enhanced else ["启用", "禁用"])
                firmware = ("FirmwareUpgrade.SettingsGroup.json", "Multi-Rotor,Helicopter,Plane,Rover,Sub")
                self.assertEqual(self.split_items(translations[firmware]),
                                 ["Multi-Rotor (多旋翼)", "Helicopter (直升机)", "Plane (固定翼)",
                                  "Rover (无人车)", "Sub (潜航器)"] if enhanced else
                                 ["多旋翼", "直升机", "固定翼", "无人车", "潜航器"])


if __name__ == "__main__":
    unittest.main()
