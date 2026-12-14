"""Check the enhanced Chinese command labels against the actual JSON lookup keys."""
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
COMMON = ROOT / "src/MissionManager/MavCmdInfoCommon.json"


class CommandTranslationsTest(unittest.TestCase):
    def test_command_text(self):
        commands = {row["id"]: row for row in json.loads(COMMON.read_text())["mavCmdInfo"]}
        catalog = ET.parse(ROOT / "translations/qgc_json_enhanced_zh_CN.ts")
        messages = catalog.findall(f"./context[name='{COMMON.name}']/message")
        expected = {
            92: ("MAV_CMD_NAV_GUIDED_ENABLE", "启用引导", "启用/禁用引导模式。"),
            179: ("MAV_CMD_DO_SET_HOME", "设置返航点", "将返航点设为当前位置或指定位置。"),
            181: ("MAV_CMD_DO_SET_RELAY", "设置继电器", "设置继电器的开关状态。"),
            182: ("MAV_CMD_DO_REPEAT_RELAY", "循环切换继电器", "按指定次数和周期循环切换继电器的开关状态。"),
            183: ("MAV_CMD_DO_SET_SERVO", "设置舵机", "设置舵机为指定的 PWM 值。"),
            184: ("MAV_CMD_DO_REPEAT_SERVO", "循环切换舵机", "按指定次数和周期循环切换舵机输出。"),
            212: ("MAV_CMD_DO_AUTOTUNE_ENABLE", "启用自动调参", "启用自动调参。"),
            222: ("MAV_CMD_DO_GUIDED_LIMITS", "引导限制", "设置外部控制限制"),
            410: ("MAV_CMD_GET_HOME_POSITION", "获取返航点", None),
        }
        self.assertNotEqual(commands[183]["description"], commands[184]["description"])
        for number, (raw, title, description) in expected.items():
            with self.subTest(command=number):
                command = commands[number]
                self.assertEqual(command["rawName"], raw)
                for field, text in (("friendlyName", title), ("description", description)):
                    if text is None:
                        continue
                    matches = [m.findtext("translation") for m in messages
                               if m.findtext("source") == command[field]
                               and m.find("translation").get("type") is None]
                    self.assertEqual(matches, [text], field)


if __name__ == "__main__":
    unittest.main()
