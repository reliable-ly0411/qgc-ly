"""Offline checks for the enhanced Chinese flight mode tables, without a vehicle."""
import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
VEHICLE = (SRC / "Vehicle/Vehicle.cc").read_text()
CATALOG = ET.parse(ROOT / "translations/qgc_source_enhanced_zh_CN.ts")


def translations(context):
    return {(msg.findtext("source"), msg.findtext("comment")): msg.findtext("translation")
            for msg in CATALOG.findall(f"./context[name='{context}']/message")}


class FlightModeDisplayTest(unittest.TestCase):
    def test_apm_modes(self):
        labels = translations("APMFlightModeDisplay")
        for family in ("Copter", "Plane", "Rover", "Sub"):
            plugin = SRC / f"FirmwarePlugin/APM/Ardu{family}FirmwarePlugin"
            names = dict(re.findall(r'(\w+)\s*=\s*tr\("([^"]+)"\)', plugin.with_suffix(".h").read_text()))
            modes = re.findall(r'{\s*(APM' + family + r'Mode::\w+)\s*,\s*(\w+)', plugin.with_suffix(".cc").read_text())
            self.assertTrue(modes)
            for mode, key in modes:
                with self.subTest(mode=mode):
                    row = next(line for line in VEHICLE.splitlines()
                               if "APMFlightModeDisplay" in line and re.search(mode + r"\b", line))
                    name = names[key]
                    self.assertIn(f'"{name}"', row)
                    comment = "Ardu" + family if name == "Loiter" else None
                    if comment:
                        self.assertIn(f'"{comment}"', row)
                    self.assertRegex(labels[name, comment], "[一-龥]")

    def test_px4_modes(self):
        plugin = (SRC / "FirmwarePlugin/PX4/PX4FirmwarePlugin.cc").read_text()
        names = dict(re.findall(r'(\w+FlightModeName) = tr\("([^"]+)"\)', plugin))
        labels = translations("PX4FlightModeDisplay")
        self.assertEqual(set(names.values()), {name for name, _ in labels})
        for mode, key in re.findall(r'{ (PX4CustomMode::\w+),\s+(\w+FlightModeName)', plugin):
            name = names[key]
            self.assertRegex(VEHICLE, mode + r',\s+QT_TRANSLATE_NOOP\("PX4FlightModeDisplay", "' + name + '"')
            self.assertNotIn(name, labels[name, None])
            self.assertRegex(labels[name, None], "[一-龥]")

    def test_shared_speech(self):
        manifest = (SRC / "Utilities/Audio/xiaoxiao/manifest.json").read_text()
        speech = translations("FlightModeSpeech")
        for family in ("Sub", "Rover"):
            phrases = re.findall(r'APM' + family + r'Mode::\w+, "[^"]+", \{QT_TRANSLATE_NOOP\("FlightModeSpeech", "([^"]+)"', VEHICLE)
            self.assertEqual(5, len(phrases))
            for phrase in phrases:
                self.assertIn(json.dumps(speech[phrase, None], ensure_ascii=False), manifest)


if __name__ == "__main__":
    unittest.main()
