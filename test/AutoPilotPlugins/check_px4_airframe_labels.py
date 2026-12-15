"""Exercise PX4 airframe display with isolated Qt settings, one loader lifetime per case."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[2]
px4 = root / "src/AutoPilotPlugins/PX4"
qt = Path(os.environ["QT_ROOT"])
fact = root / "src/FactSystem"


# Product names without descriptive words retain their exact spelling.
model_names = {
    "ThunderFly Auto-G2", "ThunderFly TF-G2", "UVify Draco-R", "Holybro S500",
    "NXP HoverGames", "Holybro X500 V2", "HolyBro QAV250", "Holybro Kopis 2",
    "UVify IFO", "COEX Clover 4", "Droneblocks DEXI 5", "Crazyflie 2.1",
    "Applied Aeronautics Albatross", "Axial SCX10 2 Trail Honcho",
}


def expected_rows():
    labels = json.loads((root / "translations/firmware/zh_CN/Airframes.json").read_text())
    groups = {}
    for group in ET.parse(px4 / "AirframeFactMetaData.xml").findall("airframe_group"):
        groups.setdefault(group.attrib["name"], []).extend(group.findall("airframe"))

    def display(name):
        return f"{labels[name]} ({name})"

    # The loader merges repeated groups in a QMap. Keep duplicate models with different IDs.
    for enhanced in (False, True, False):
        for name, frames in sorted(groups.items()):
            yield [name, display(name) if enhanced else name]
            for frame in frames:
                model = frame.attrib["name"]
                label = display(model) if enhanced and model not in model_names else model
                yield [frame.attrib["id"], model, label]


with tempfile.TemporaryDirectory() as directory:
    tmp = Path(directory)
    (tmp / "QGCApplication.h").write_text("""
#pragma once
struct Application {
    bool runningUnitTests() const { return qEnvironmentVariableIsSet("TEST_RESOURCE_ONLY"); }
    bool enhanced = true;
    bool isEnhancedSimplifiedChinese() const { return enhanced; }
};
inline Application *qgcApp() { static Application app; return &app; }
""")
    (tmp / "QGCLoggingCategory.h").write_text("#define QGC_LOGGING_CATEGORY Q_LOGGING_CATEGORY\n")
    (tmp / "AutoPilotPlugin.h").touch()
    subprocess.run([qt / "libexec/moc", px4 / "PX4AirframeLoader.h", "-o", tmp / "moc.cpp"], check=True)
    for qrc, output in [(root / "src/FirmwarePlugin/PX4/PX4Resources.qrc", "px4.rcc"),
                        (root / "translations/firmware/FirmwareTextZH.qrc", "labels.rcc")]:
        subprocess.run([qt / "libexec/rcc", "--binary", qrc, "-o", tmp / output], check=True)

    # Isolate the actual label method from vehicle setup and parameter writes.
    controller = (px4 / "AirframeComponentController.cc").read_text()
    start = controller.index("QString AirframeComponentController::airframeLabel(")
    label = controller[start:controller.index("\n}", start) + 2]
    subprocess.run(["c++", "-std=c++20", "-fPIC", "-I", tmp, "-I", px4, "-I", fact,
                    "-I", qt / "include", "-I", qt / "include/QtCore", "-L", qt / "lib",
                    px4 / "PX4AirframeLoader.cc", px4 / "AirframeComponentAirframes.cc",
                    fact / "FirmwareTextZH.cc", tmp / "moc.cpp", "-x", "c++", "-",
                    "-lQt6Qml", "-lQt6Core", "-o", tmp / "probe"], check=True, text=True, input=r"""
#include "PX4AirframeLoader.h"
#include "AirframeComponentAirframes.h"
#include "FirmwareTextZH.h"
#include "QGCApplication.h"
#include <QtCore/QCoreApplication>
#include <QtCore/QDir>
#include <QtCore/QFile>
#include <QtCore/QResource>
#include <QtCore/QSettings>
#include <QtCore/QTextStream>
#include <QtQml/QQmlEngine>
class AirframeComponentController : public QObject {
public:
    QString airframeLabel(const QString &) const;
};
""" + label + r"""
int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    app.setOrganizationName("Offline");
    app.setApplicationName("Airframes");
    QSettings::setDefaultFormat(QSettings::IniFormat);
    QSettings::setPath(QSettings::IniFormat, QSettings::UserScope, QDir::currentPath());
    if (!QResource::registerResource("px4.rcc") || !QResource::registerResource("labels.rcc")) return 1;
    const bool bundled = QByteArray(argv[1]) == "resource";
    const bool translate = QByteArray(argv[2]) == "yes";
    const QString key = "Airship";
    AirframeComponentController controller;
    if (controller.airframeLabel(key) != key) return 7;
    PX4AirframeLoader::loadAirframeMetaData();
    const auto *group = AirframeComponentAirframes::get().value(key);
    if (!group || group->name != key || group->rgAirframeInfo.isEmpty()) return 2;
    const auto *first = group->rgAirframeInfo.first();
    if (first->name != "Cloudship" || first->autostartId != (bundled ? 2507 : 9001)) return 3;
    if (!bundled && (group->rgAirframeInfo.size() != 2 ||
        group->rgAirframeInfo.last()->name != "New Model" || group->rgAirframeInfo.last()->autostartId != 42)) return 4;
    if (!bundled && !QFile::remove(PX4AirframeLoader::aiframeMetaDataFile())) return 8;
    PX4AirframeLoader::loadAirframeMetaData();
    if (AirframeComponentAirframes::get().value(key) != group) return 5;
    QTextStream rows(stdout);
    for (bool enhanced : {false, true, false}) {
        qgcApp()->enhanced = enhanced;
        if (bundled) {
            for (const auto *type : AirframeComponentAirframes::get()) {
                rows << type->name << '\t' << controller.airframeLabel(type->name) << '\n';
                for (const auto *frame : type->rgAirframeInfo) {
                    rows << frame->autostartId << '\t' << frame->name << '\t'
                         << controller.airframeLabel(frame->name) << '\n';
                }
            }
        }
        const bool show = translate && enhanced;
        if (controller.airframeLabel(key) != (show ? "飞艇 (Airship)" : key)
            || controller.airframeLabel(first->name) != (show ? "云飞艇 (Cloudship)" : "Cloudship")
            || controller.airframeLabel("New Model") != "New Model") {
            qWarning() << controller.airframeLabel(key) << controller.airframeLabel(first->name);
            return 6;
        }
    }
    AirframeComponentAirframes::clear();
}
""")
    cache = tmp / "Offline/PX4AirframeFactMetaData.xml"
    cache.parent.mkdir()
    good = "<airframe_version_major>1</airframe_version_major><airframe_version_minor>1</airframe_version_minor>"
    for case, version, translate in [
        ("symlink", good, False), ("schema", good, False), ("partial", good.split("<airframe_version_minor>")[0], False),
        ("truncated", good, False), ("new_minor", good.replace("minor>1", "minor>2"), False),
        ("old", good.replace("minor>1", "minor>0"), False),
        ("new", good.replace("major>1", "major>2"), False),
        ("missing", "", False), ("invalid", good.replace("minor>1", "minor>x"), False),
        ("duplicate", good + good, False), ("current", good, True),
        ("unit", "", True), ("bundled", None, True),
    ]:
        cache.unlink(missing_ok=True)
        if version is not None:
            schema = 2 if case == "schema" else 1
            if case == "symlink":
                cache.symlink_to(tmp / "other.xml")
            end = "" if case == "truncated" else "</airframes>"
            cache.write_text(f'<airframes><version>{schema}</version>{version}<airframe_group name="Airship" image="">'
                             '<airframe name="Cloudship" id="9001"/><airframe name="New Model" id="42"/>'
                             f'</airframe_group>{end}')
        env = dict(os.environ, XDG_CONFIG_HOME=directory, HOME=directory, QT_LOGGING_RULES="*.debug=false")
        env.pop("TEST_RESOURCE_ONLY", None)
        if case == "unit":
            env["TEST_RESOURCE_ONLY"] = "1"
        print(case, flush=True)
        result = subprocess.run([tmp / "probe", "resource" if case in ("unit", "bundled") else "cache",
                                 "yes" if translate else "no"], cwd=tmp, env=env, check=True,
                                stdout=subprocess.PIPE, encoding="utf-8")
        if case == "bundled":
            actual = [row.split("\t") for row in result.stdout.splitlines()]
            expected = list(expected_rows())
            assert len(actual) == len(expected), (len(actual), len(expected))
            for row, reference in zip(actual, expected):
                assert row == reference, (row, reference)
    print("PX4 airframe labels passed")
