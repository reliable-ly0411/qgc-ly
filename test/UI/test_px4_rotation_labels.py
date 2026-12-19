"""Qt 5 PX4 orientation labels, using the bundled metadata without a vehicle."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]


class RotationLabels(unittest.TestCase):
    def test_labels(self):
        page = (ROOT / "src/AutoPilotPlugins/PX4/SensorsSetup.qml").read_text()
        self.assertEqual(len(re.findall(r"model:\s*rotations\s+displayLabels:\s*_root.rotationLabels", page)), 3)
        fields = page[page.index("readonly property var rotations:"):page.index("property Fact cal_mag0_id:")]
        keys = json.loads(fields[fields.index("["):fields.index("]") + 1])
        xml = ET.parse(ROOT / "src/FirmwarePlugin/PX4/PX4ParameterFactMetaData.xml")
        rows = xml.findall(".//parameter[@name='SENS_BOARD_ROT']/values/value")
        options = ROOT / "translations/firmware/zh_CN/Options.json"
        catalog = json.loads(options.read_text())
        self.assertEqual(sorted(int(row.get("code")) for row in rows), list(range(len(keys))))
        expected = []
        for row in sorted(rows, key=lambda v: int(v.get("code"))):
            key = "ROTATION_" + ("NONE" if row.text == "No rotation" else "_".join(re.findall("[A-Z0-9]+", row.text.upper())))
            self.assertEqual(keys[int(row.get("code"))], key)
            expected.append(f"{catalog[row.text]} ({key})")
        qml = fields.replace("QGroundControl.settingsManager.appSettings.qLocaleLanguage.rawValue", "language")
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            (tmp / "main.qml").write_text("""
import QtQuick 2.15
import QtQuick.Controls 2.15
ComboBox {
    property int language: 10000
    property int activations: 0
    onActivated: activations++
    model: rotations
    currentIndex: 38
""" + qml + "\n}")
            (tmp / "main.cpp").write_text(CPP)
            (tmp / "options.qrc").write_text('<RCC><qresource prefix="/firmware/zh_CN">'
                                             f'<file alias="Options.json">{options}</file></qresource></RCC>')
            subprocess.run(["rcc", "options.qrc", "-o", "options.cpp"], cwd=tmp, check=True)
            flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt5Quick"], text=True).split()
            fact = ROOT / "src/FactSystem"
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", "-I", fact, "main.cpp",
                            "options.cpp", fact / "FirmwareTextZH.cc", *flags, "-o", "probe"], cwd=tmp, check=True)
            # The QML must match numeric values, never row positions.
            data = [[int(v.get("code")), v.text] for v in reversed(rows)]
            result = subprocess.run([tmp / "probe"], input=json.dumps(data), cwd=tmp, timeout=10, text=True,
                                    capture_output=True, check=True, env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
            self.assertNotIn("Error:", result.stderr)
            self.assertNotIn("Binding loop", result.stderr)
            translated, ordinary, restored, invalid, missing = json.loads(result.stdout)
            self.assertEqual(translated, expected)
            self.assertEqual(ordinary, [])
            self.assertEqual(restored, expected)
            self.assertEqual(invalid, keys[:4] + expected[4:])
            self.assertEqual(missing, [])


CPP = r"""
#include "FirmwareTextZH.h"
#include <QGuiApplication>
#include <QJsonArray>
#include <QJsonDocument>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQmlComponent>
#include <QTextStream>
int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QQmlEngine engine;
    QVariantList values;
    QStringList raw, labels;
    for (auto item : QJsonDocument::fromJson(QTextStream(stdin).readAll().toUtf8()).array()) {
        values.append(item.toArray().at(0).toInt());
        raw.append(item.toArray().at(1).toString());
        labels.append(FirmwareTextZH::option(raw.last()));
    }
    auto setFact = [&]() {
        engine.rootContext()->setContextProperty("sens_board_rot", QVariantMap{
            {"enumValues", values}, {"rawEnumStrings", raw}, {"enumStrings", labels}});
    };
    setFact();
    QQmlComponent component(&engine, QUrl::fromLocalFile("main.qml"));
    QScopedPointer<QObject> root(component.create());
    if (!root) { qWarning() << component.errors(); return 1; }
    QJsonArray results;
    bool stable = true;
    auto sample = [&]() {
        if (root->property("currentIndex").toInt() != 38 || root->property("activations").toInt() != 0 ||
            root->property("currentText").toString() != "ROTATION_ROLL_90_PITCH_68_YAW_293")
            stable = false;
        results.append(QJsonValue::fromVariant(root->property("rotationLabels").value<QJSValue>().toVariant()));
    };
    sample();
    root->setProperty("language", 31);
    sample();
    root->setProperty("language", 10000);
    sample();
    values[values.indexOf(0)] = 99; // absent
    values.append(1); // duplicate
    raw[values.indexOf(2)] = "Yaw 135°"; // wrong angle
    labels[values.indexOf(2)] = FirmwareTextZH::option("Yaw 135°");
    labels[values.indexOf(3)] = raw.at(values.indexOf(3)); // untranslated
    setFact();
    sample();
    engine.rootContext()->setContextProperty("sens_board_rot", QVariant());
    sample();
    QTextStream(stdout) << QJsonDocument(results).toJson();
    return stable ? 0 : 2;
}
"""

if __name__ == "__main__":
    unittest.main()
