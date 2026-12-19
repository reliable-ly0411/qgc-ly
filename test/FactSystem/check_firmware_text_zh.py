"""Check the bundled 4.4.5 firmware strings offline. Requires Qt 5.15 on PATH.

Set APM_XML_ROOT to the pinned ArduPilot-Parameter-Repository if it is outside
this checkout. AP groups and categories count final metadata records per file
and scope. Other fields count XML occurrences, not active vehicle parameters.
"""

from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "src/FirmwarePlugin"
CATALOG = ROOT / "translations/firmware/zh_CN"
FILES = {"group": "Groups", "airframe": "Airframes", "option": "Options", "description": "Descriptions"}


def ap_groups(document):
    """Match APMParameterMetaData's per-file maps and per-block singleton correction."""
    scopes = defaultdict(dict)
    for section in document:
        scope = "libraries"
        for block in section.findall("parameters"):
            block_name = block.attrib["name"]
            if re.search(r"ArduCopter|ArduPlane|APMrover2|Rover|ArduSub|AntennaTracker", block_name):
                scope = block_name
            elif section.tag != "libraries":
                continue
            params = scopes[scope]
            members = defaultdict(list)
            for p in block.findall("param"):
                name = p.attrib["name"].rsplit(":", 1)[-1]
                group = re.sub(r"[0-9]+$", "", name.partition("_")[0])
                # A duplicate updates the group but does not add another member.
                if name not in params:
                    members[group].append(name)
                category = p.get("user") or params.get(name, ("Other", None))[0]
                params[name] = category, group
            for names in members.values():
                if len(names) == 1:
                    name = names[0]
                    params[name] = params[name][0], "Misc"
    for params in scopes.values():
        for name, (category, group) in params.items():
            yield name, category, group


def check_ap_groups():
    fixture = ET.fromstring("""
    <paramfile>
      <vehicles>
        <parameters name="ArduPlane">
          <param name="ArduPlane:SERVO10_MIN"/><param name="ArduPlane:SERVO11_MAX"/>
          <param name="PTCH2SRV_P" user="Advanced"/><param name="PTCH2SRV_I"/>
        </parameters>
        <parameters name="Unsupported"><param name="IGNORED"/></parameters>
      </vehicles>
      <libraries>
        <parameters name="one"><param name="SERVO10_MIN" user="Standard"/></parameters>
        <parameters name="two"><param name="SERVO10_MIN" user=""/><param name="SERVO12_MIN"/></parameters>
      </libraries>
    </paramfile>""")
    assert list(ap_groups(fixture)) == [
        ("SERVO10_MIN", "Other", "SERVO"), ("SERVO11_MAX", "Other", "SERVO"),
        ("PTCH2SRV_P", "Advanced", "PTCH2SRV"), ("PTCH2SRV_I", "Other", "PTCH2SRV"),
        ("SERVO10_MIN", "Standard", "SERVO"), ("SERVO12_MIN", "Other", "Misc"),
    ]


def fields():
    """Yield field, lookup function, original text, example parameter name."""
    ap = PLUGIN / "APM"
    repo = Path(os.getenv("APM_XML_ROOT", ap / "ArduPilot-Parameter-Repository"))
    entries = ET.parse(ap / "APMResources.qrc").findall("qresource[@prefix='/FirmwarePlugin/APM']/file")
    files = [entry for entry in entries if entry.text.endswith("/apm.pdef.xml")]
    assert files, "No APM parameter resources"
    for entry in files:
        path = repo / Path(entry.text).relative_to("ArduPilot-Parameter-Repository")
        doc = ET.parse(path)
        for name, category, group in ap_groups(doc.getroot()):
            yield "AP.category", "group", category, name
            yield "AP.group", "group", group, name
        for block in doc.iter("parameters"):
            for p in block.findall("param"):
                name = p.get("name")
                for attr in ("humanName", "documentation"):
                    yield "AP." + attr, "description", p.get(attr), name
                for v in p.iter("value"):
                    yield "AP.enum", "option", v.text, name
                for mask in p.findall("field[@name='Bitmask']"):
                    bits = [pair.split(":") for pair in (mask.text or "").split(",")]
                    if all(len(pair) == 2 for pair in bits):
                        for _, label in bits:
                            yield "AP.bit", "option", label, name

    px = ET.parse(PLUGIN / "PX4/PX4ParameterFactMetaData.xml")
    assert (px.findtext("parameter_version_major"), px.findtext("parameter_version_minor")) == ("1", "15")
    for g in px.iter("group"):
        if g.get("name") == "MODAL IO":
            assert all(p.findtext("short_desc", "").startswith("UART ESC ") for p in g.findall("parameter"))
        yield "PX4.group", "group", g.get("name"), ""
    for p in px.iter("parameter"):
        name = p.get("name")
        yield "PX4.category", "group", p.get("category") or "Standard", name
        for tag in ("short_desc", "long_desc", "value", "bit"):
            for v in p.iter(tag):
                if tag == "bit" and int(v.get("index")) >= 31:
                    continue
                if tag.endswith("_desc"):
                    yield "PX4." + tag, "description", (v.text or "").replace("\n", " "), name
                else:
                    yield "PX4." + tag, "option", v.text, name

    frames = ET.parse(ROOT / "src/AutoPilotPlugins/PX4/AirframeFactMetaData.xml")
    assert (frames.findtext("airframe_version_major"), frames.findtext("airframe_version_minor")) == ("1", "1")
    for tag in ("airframe_group", "airframe"):
        for frame in frames.iter(tag):
            yield "PX4." + tag, "airframe", frame.get("name"), frame.get("id", "")


def unique_fields(pairs):
    result = dict(pairs)
    assert len(result) == len(pairs), "Duplicate lookup key"
    for source, label in pairs:
        assert source and label == label.strip() and re.search(r"[\u4e00-\u9fff]", label), source
    return result


def lookup(keys):
    def query(name):
        return subprocess.check_output(["qmake", "-query", name], text=True).strip()

    assert query("QT_VERSION").startswith("5.15.")
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        # Keep the real resource aliases without compiling unrelated app assets.
        resource = ET.parse(ROOT / "qgcresources.qrc").find("qresource[@prefix='/firmware/zh_CN']")
        assert resource is not None and len(resource) == len(FILES)
        for item in resource:
            item.text = str(ROOT / item.text)
        qrc = ET.Element("RCC")
        qrc.append(resource)
        ET.ElementTree(qrc).write(tmp / "catalog.qrc")
        subprocess.run(["rcc", "--binary", "catalog.qrc", "-o", "catalog.rcc"], cwd=tmp, check=True)
        fact = ROOT / "src/FactSystem"
        subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", "-I", query("QT_INSTALL_HEADERS"),
                        "-I", fact, fact / "FirmwareTextZH.cc", "-x", "c++", "-", "-L", query("QT_INSTALL_LIBS"),
                        "-lQt5Core", "-o", "probe"], cwd=tmp, text=True, check=True, input=r"""
#include "FirmwareTextZH.h"
#include <QtCore/QCoreApplication>
#include <QtCore/QHash>
#include <QtCore/QJsonArray>
#include <QtCore/QJsonDocument>
#include <QtCore/QResource>
#include <iostream>
#include <iterator>

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    if (!QResource::registerResource("catalog.rcc")) return 1;
    using namespace FirmwareTextZH;
    const QString ap = QStringLiteral(":/FirmwarePlugin/APM/APMParameterFactMetaData.Plane.3.10.xml");
    if (!matchesArduPilot(ap, 3, 10, false) || matchesArduPilot(ap, 3, 1, false)
        || matchesArduPilot(ap, -1, -1, false) || !matchesArduPilot(ap, -1, -1, true)
        || matchesArduPilot("cache/Plane.3.10.xml", 3, 10, false)
        || matchesArduPilot({}, -1, -1, true) || !matchesPX4Metadata(1, 15)
        || matchesPX4Metadata(1, 16) || matchesPX4Metadata(2, 15)) return 2;
    const QHash<QString, QString(*)(const QString &)> methods {
        {"group", group}, {"description", description}, {"option", option}, {"airframe", airframe}
    };
    const std::string input(std::istreambuf_iterator<char>(std::cin), {});
    const auto rows = QJsonDocument::fromJson(QByteArray::fromStdString(input)).array();
    QJsonArray result;
    for (const auto &row : rows) {
        const auto pair = row.toArray();
        result.append(methods.value(pair.at(0).toString())(pair.at(1).toString()));
    }
    std::cout << QJsonDocument(result).toJson(QJsonDocument::Compact).constData();
}
""")
        output = subprocess.check_output([tmp / "probe"], cwd=tmp, text=True, input=json.dumps(keys))
        return json.loads(output)


def main():
    check_ap_groups()
    counts = defaultdict(Counter)
    battery_pins = {"A0", "A1", "A2", "A5", "A10", "A11", "A12", "A13"}
    for field, method, text, name in fields():
        if method == "option" and text in battery_pins:
            assert field == "AP.enum" and re.fullmatch(r"BATT2?_(VOLT|CURR)_PIN", name), (text, name)
        if text:
            counts[field][method, text] += 1
    keys = sorted({key for values in counts.values() for key in values})
    samples = {}
    for method, filename in FILES.items():
        data = json.loads((CATALOG / (filename + ".json")).read_text(encoding="utf-8"),
                          object_pairs_hook=unique_fields)
        samples.update({(method, text): label for text, label in data.items()})
    assert samples.keys() <= set(keys), samples.keys() - set(keys)
    # ATC and GND have different meanings across vehicle types.
    assert counts["AP.group"].keys() - samples.keys() == {("group", "ATC"), ("group", "GND")}
    assert counts["AP.category"].keys() <= samples.keys()
    assert sum(counts["AP.group"].values()) == sum(counts["AP.category"].values())
    for key in [("group", "Standard"), ("group", "Advanced"), ("group", "Battery Calibration"),
                ("description", "Flight Mode 1"), ("option", "GPS lock"), ("option", " ESC 10"),
                ("airframe", "Generic Flying Wing")]:
        assert key in samples, key
    assert samples["option", " Pixhawk ADC6"] == samples["option", "Pixhawk ADC6"] == "Pixhawk 模拟输入 ADC6"
    assert samples["description", "Cyphal"] == "Cyphal 总线"
    assert samples["group", "MODAL IO"] == "MODAL 串口电调"
    # Only the battery pin selectors use bare A-number labels in the pinned XML.
    for pin in battery_pins:
        assert samples["option", pin] == f"模拟引脚 {pin}"
    assert samples["option", "RateThrust"] == "推力输出"
    for option in ("H3_120", "H3_140", "H3_140 CCPM", "H4_45", "H4_90"):
        assert "倾斜盘" in samples["option", option]
    # The display helper keeps the original first. A displayed label must also fall back unchanged.
    for (method, raw), label in samples.items():
        if method == "option":
            assert not label.endswith((f"（{raw}）", f"({raw})")), raw
            assert ("option", f"{raw} ({label})") not in samples, raw
    drift = [(method, text + " vNEXT") for method, text in samples]
    drift += [("option", "H3_130"), ("option", "Omni3 (全向三轮车)"),
              ("group", "NAVL1"), ("group", "MSP "), ("group", "TRQD2"),
              ("option", "Pixhawk ADC6 "), ("option", "A3"), ("option", "CubeOrange"),
              ("option", "115200 8N1"), ("option", "PWM 100 Hz"), ("option", "EXT2"),
              ("option", "Motor 1 "), ("option", "115200"), ("airframe", "Crazyflie 2"),
              ("description", "Battery 1 current per volt (mA/V)")]
    assert samples.keys().isdisjoint(drift)
    queries = keys + drift
    results = lookup(queries)
    assert len(results) == len(queries)
    for key, actual in zip(queries, results):
        expected = key[1]
        if key in samples:
            expected = f"{key[1]} ({samples[key]})" if key[0] == "option" else f"{samples[key]} ({key[1]})"
        assert actual == expected, key
    print(f"Qt 5.15: {len(samples)}/{len(keys)} distinct field keys, {len(drift)} fallback checks")
    for field, values in sorted(counts.items()):
        hits = [k for k in values if k in samples]
        unit = "records" if field in ("AP.group", "AP.category") else "occurrences"
        print(f"{field}: {len(hits)}/{len(values)} distinct, "
              f"{sum(values[k] for k in hits)}/{sum(values.values())} {unit}")


if __name__ == "__main__":
    main()
