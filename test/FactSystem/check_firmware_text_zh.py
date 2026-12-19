"""Offline QtCore test and source-field coverage. Run with QT_ROOT and optionally APM_XML_ROOT."""
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import firmware_catalog
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
qt = Path(os.environ["QT_ROOT"])
ap = Path(os.getenv("APM_XML_ROOT", root / "src/FirmwarePlugin/APM/ArduPilot-Parameter-Repository"))
fields = defaultdict(list)
cases = set()


def record(family, field, method, source, required=False):
    if source:
        key = method, source
        fields[family, field].append(key)
        if required:
            cases.add(key)


def ap_groups(document):
    """Mirror APMParameterMetaData's per-file maps and per-block singleton correction."""
    maps = defaultdict(dict)
    for section in document:
        scope = "libraries"
        for block in section.findall("parameters"):
            block_name = block.attrib["name"]
            if re.search(r"ArduCopter|ArduPlane|APMrover2|Rover|ArduSub|AntennaTracker", block_name):
                scope = block_name
            elif section.tag != "libraries":
                continue
            params = maps[scope]
            members = defaultdict(list)
            for param in block.findall("param"):
                name = param.attrib["name"].split(":")[-1]
                group = re.sub(r"[0-9]+$", "", name.split("_")[0])
                # A duplicate updates its metadata but isn't counted as a new member.
                if name not in params:
                    members[group].append(name)
                category = param.get("user") or params.get(name, ("Other", None))[0]
                params[name] = category, group
            for names in members.values():
                if len(names) == 1:
                    name = names[0]
                    params[name] = params[name][0], "Misc"
    for params in maps.values():
        yield from params.values()


# Two scopes, two blocks in one library map, and a duplicate. The last
# occurrence retains the previous category but does not grow the new group.
fixture = ET.fromstring("""
<paramfile>
  <vehicles><parameters name="ArduPlane">
    <param name="ArduPlane:SERVO10_MIN"/><param name="ArduPlane:SERVO11_MAX"/>
    <param name="ArduPlane:PTCH2SRV_P"/>
  </parameters></vehicles>
  <libraries>
    <parameters name="one"><param name="SERVO10_MIN" user="Standard"/></parameters>
    <parameters name="two"><param name="SERVO10_MIN"/><param name="SERVO12_MIN"/></parameters>
  </libraries>
</paramfile>""")
assert list(ap_groups(fixture)) == [("Other", "SERVO"), ("Other", "SERVO"), ("Other", "Misc"),
                                    ("Standard", "SERVO"), ("Other", "Misc")]

resources = ET.parse(root / "src/FirmwarePlugin/APM/APMResources.qrc")
files = [ap / Path(f.text).relative_to("ArduPilot-Parameter-Repository")
         for f in resources.findall("qresource[@prefix='/FirmwarePlugin/APM']/file")
         if f.text.endswith("/apm.pdef.xml")]
assert files, "No AP XML resources"
battery_pins = {"A0", "A1", "A2", "A5", "A10", "A11", "A12", "A13"}
for file in files:
    document = ET.parse(file).getroot()
    for category, group in ap_groups(document):
        record("AP", "category", "group", category, True)
        # These prefixes cover different functions across vehicle types.
        record("AP", "group", "group", group, group not in {"ATC", "GND"})
    for p in document.iter("param"):
        name = p.get("name").split(":")[-1]
        example = file.parent.name == "Copter-4.6"
        for field in ("humanName", "documentation"):
            record("AP", field, "description", p.get(field), example and name in ("FLTMODE1", "ARMING_CHECK"))
        for v in p.iter("value"):
            if v.text in battery_pins:
                assert re.fullmatch(r"BATT2?_(VOLT|CURR)_PIN", name), (v.text, name)
            record("AP", "enum", "option", v.text, example and name == "FLTMODE1")
        for mask in p.findall("field[@name='Bitmask']"):
            for bit in (mask.text or "").split(","):
                record("AP", "bit", "option", bit.partition(":")[2], example and name == "ARMING_CHECK")

px = ET.parse(root / "src/FirmwarePlugin/PX4/PX4ParameterFactMetaData.xml")
assert (px.findtext("parameter_version_major"), px.findtext("parameter_version_minor")) == ("1", "15")
for group in px.iter("group"):
    record("PX4", "group", "group", group.get("name"), True)
for p in px.iter("parameter"):
    required = p.get("name") in ("BAT1_CAPACITY", "BAT1_SOURCE", "BAT1_N_CELLS")
    for field in ("short_desc", "long_desc", "value", "bit"):
        for v in p.iter(field):
            if v.text:
                desc = field.endswith("_desc")
                record("PX4", field, "description" if desc else "option",
                       v.text.replace("\n", " ") if desc else v.text, required or field == "bit")
frames = ET.parse(root / "src/AutoPilotPlugins/PX4/AirframeFactMetaData.xml")
for field in ("airframe_group", "airframe"):
    for frame in frames.iter(field):
        record("PX4", field, "airframe", frame.get("name"),
               field == "airframe_group" or frame.get("name").startswith("Generic "))

# Query the actual C++ lookup functions once per distinct input, including version drift.
keys = sorted({key for values in fields.values() for key in values} | cases)
# Check all shipped strings, including otherwise rare (older) firmware variants.
samples = {}
for method, name in (("option", "Options"), ("description", "Descriptions"),
                     ("group", "Groups"), ("airframe", "Airframes")):
    path = firmware_catalog.CATALOG / f"zh_CN/{name}.json"
    for source, label in json.loads(path.read_text(encoding="utf-8")).items():
        samples[method, source] = label
keys = sorted(set(keys) | samples.keys())
assert {("option", "GPS lock"), ("description", "Flight Mode 1"), ("option", "4S Battery"),
        ("airframe", "Generic Dodecarotor cox geometry")} <= cases
expected = {
    ("group", "SERVO"): "舵机输出",
    ("group", "PTCH2SRV"): "俯仰舵机控制",
    ("group", "WPNAV"): "航点导航",
    ("group", "BATTA"): "电池 A",
    ("group", "User"): "用户",
    ("group", "Advanced    "): "高级",
    ("group", "Septentrio"): "Septentrio 接收机",
    ("airframe", "Aion Robotics R1 UGV"): "Aion Robotics R1 无人地面车",
    ("description", "Horizontal position on screen"): "屏幕上的水平位置",
    ("description", "RC channel 18 dead zone"): "遥控通道 18 死区",
    ("description", "Battery 2 current per volt (A/V)"): "电池 2 每伏对应的电流（A/V）",
    ("description", "PCA9685 Output Channel 16 Maximum Value"): "PCA9685 输出通道 16 最大值",
    ("description", "Vertiq IO CVI 0 Output Function"): "Vertiq IO CVI 通道 0 输出功能",
    ("description", "Thrust coefficient of rotor 0"): "旋翼 0 推力系数",
    ("option", " ESC 32"): "电调 32",
    ("option", " Servo 32"): "舵机 32",
    ("option", "Pixhawk2_PM2"): "Pixhawk2 的 PM2 电源接口",
    ("option", "PX4IO ACC1"): "PX4IO 的 ACC1 引脚",
    ("option", "Pixhawk ADC6/Pixhawk2 ADC"): "Pixhawk 模拟输入 ADC6 / Pixhawk2 模拟输入 ADC",
    ("option", " Pixhawk ADC6"): "Pixhawk 模拟输入 ADC6",
    ("option", "GPS+GLONASS+SBAS"): "GPS 和 GLONASS（使用 SBAS 增强）",
    ("option", "PX4 AUX5"): "PX4 辅助引脚 5",
    ("option", "RPM2"): "转速传感器 2",
    ("option", "RCIN16Scaled"): "缩放后的遥控输入 16",
    ("option", "Module ID 62"): "模块编号 62",
    ("option", "Roll 90°, Pitch 68°, Yaw 293°"): "横滚 90°，俯仰 68°，偏航 293°",
    ("option", "Yaw 315°"): "偏航 315°",
    ("option", "Motor 12"): "电机 12",
    ("option", "Qloiter"): "垂直起降定点模式",
    ("option", "QHOVER"): "垂直起降悬停",
    ("description", "Glide slope minimum"): "采用下滑道的最小航点高度差",
    ("description", "Landing slope re-calc threshold"): "重新计算着陆下滑道的高度修正阈值",
    ("description", "Speed controller bandwidth"): "转速控制器带宽",
}
for pin in battery_pins:
    assert ("option", pin) in fields["AP", "enum"]
    expected["option", pin] = f"模拟引脚 {pin}"
assert samples["option", "RateThrust"] == "推力输出"
for option in ("H3_120", "H3_140", "H3_140 CCPM", "H4_45", "H4_90"):
    assert "倾斜盘" in samples["option", option]
# The display helper keeps the original first. A displayed label must also fall back unchanged.
for (method, raw), label in samples.items():
    if method == "option":
        assert not label.endswith((f"（{raw}）", f"({raw})")), raw
        assert ("option", f"{raw} ({label})") not in samples, raw
assert expected.keys() <= set(keys), expected.keys() - set(keys)
cases.update(expected)
for method, text in keys:
    if method == "description" and text.endswith(" PWM pulse width in microseconds. Typically 1000 is lower limit, 1500 is neutral and 2000 is upper limit."):
        cases.add((method, text))
# Every shipped key is an exact match. A newer or extended field must fall back to English.
changed = [(method, text + " vNEXT") for method, text in sorted(cases | samples.keys())]
changed.extend([
    ("option", "H3_130"), ("option", "A3"), ("option", "Omni3 (全向三轮车)"),
    ("group", "ATC"), ("group", "GND"), ("group", "SERVO10"), ("group", "SERVO "),
    ("group", "Advanced "), ("group", "Advanced   "), ("group", "BATTH"),
    ("option", " ESC 33"), ("option", " ESC 01"), ("option", "Motor 01"),
    ("option", "Module ID 63"), ("option", "Yaw 360°"), ("option", "Roll 90°, Pitch 68°, Yaw 294°"), ("option", "Motor 1 "),
    ("description", "RC channel 19 trim"), ("description", "RC channel 01 trim"),
    ("description", "Battery 1 current per volt (mA/V)"),
    ("description", "UAVCANv1 ESC 1 Disarmed Value"),
    ("description", "PCA9685 Output Channel 17 Minimum Value"),
    ("airframe", "Holybro S500"), ("airframe", "Crazyflie 2.1"),
    ("description", "Zenoh"), ("description", "SAVE_X"),
    ("description", "SAVE_Y"),
    ("option", "Pixhawk2_PM3"), ("option", "PX4IO ACC3"), ("option", "Pixhawk ADC6 "),
    ("option", "  Pixhawk ADC6"), ("option", "GPS+GLONASS"), ("option", "RPM3"),
    ("option", "CubeOrange"), ("option", "HMC5883"), ("option", "115200"),
])
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "lookup"
    subprocess.run(["c++", "-std=c++20", "-fPIC", "-I", root / "src/FactSystem",
                    "-I", qt / "include", "-L", qt / "lib", *firmware_catalog.sources(qt, tmp), "-x", "c++", "-", "-lQt6Core", "-o", exe],
                   text=True, check=True, input=r"""
#include "FirmwareTextZH.h"
#include <QtCore/QHash>
#include <QtCore/QJsonArray>
#include <QtCore/QJsonDocument>
#include <iostream>
#include <iterator>
int main() {
    using namespace FirmwareTextZH;
    const QString ap = QStringLiteral(":/FirmwarePlugin/APM/APMParameterFactMetaData.Plane.3.10.xml");
    if (!matchesArduPilot(ap, 3, 10, false) || matchesArduPilot(ap, 4, 10, false)
        || matchesArduPilot(ap, 3, 1, false) || matchesArduPilot(ap, -1, -1, false)
        || !matchesArduPilot(ap, -1, -1, true) || matchesArduPilot({}, -1, -1, true)
        || !matchesPX4Metadata(1, 15) || matchesPX4Metadata(1, 16) || matchesPX4Metadata(2, 15))
        return 2;
    const QHash<QString, QString(*)(const QString &)> lookup {
        {"group", group}, {"description", description}, {"option", option}, {"airframe", airframe}
    };
    const std::string input(std::istreambuf_iterator<char>(std::cin), {});
    QJsonArray out;
    for (const auto entry : QJsonDocument::fromJson(QByteArray::fromStdString(input)).array()) {
        const auto pair = entry.toArray();
        out.append(lookup.value(pair.at(0).toString())(pair.at(1).toString()));
    }
    std::cout << QJsonDocument(out).toJson(QJsonDocument::Compact).constData();
}
""")
    result = subprocess.check_output([exe], input=json.dumps(keys + changed), text=True)
translations = dict(zip(keys + changed, json.loads(result), strict=True))
for key, label in translations.items():
    if label != key[1]:
        if key[0] == "option":
            assert label.startswith(key[1] + " (") and label.endswith(")"), key
            chinese = label[len(key[1]) + 2:-1]
        else:
            assert label.endswith(" (" + key[1] + ")"), key
            chinese = label.removesuffix(" (" + key[1] + ")")
        assert any("一" <= c <= "鿿" for c in chinese), key
for table in (samples, expected):
    for key, label in table.items():
        display = f"{key[1]} ({label})" if key[0] == "option" else f"{label} ({key[1]})"
        assert translations[key] == display, key
missing = [key for key in sorted(cases) if translations[key] == key[1]]
assert not missing, missing
for key in cases:
    if "pulse width in microseconds" in key[1]:
        chinese = translations[key].split(" (")[0]
        assert all(value in chinese for value in ("微秒", "1000", "1500", "2000")), key
for key in changed:
    assert translations[key] == key[1], key
print(f"{len(files)} AP XML files, {len(cases)} required cases and {len(changed)} drift checks passed")
for (family, field), values in fields.items():
    distinct = set(values)
    print(f"{family} {field}: {sum(translations[k] != k[1] for k in values)}/{len(values)} occurrences, "
          f"{sum(translations[k] != k[1] for k in distinct)}/{len(distinct)} distinct")
