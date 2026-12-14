"""Exercise the Vehicle display method against a frozen plugin key, without a link."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
QT = Path(os.environ["QT_ROOT"])
source = (ROOT / "src/Vehicle/Vehicle.cc").read_text()
method = source[source.index("QString Vehicle::flightModeDisplayLabel"):
                source.index("QString Vehicle::localizedAPMFlightModeName")]

fixture = """
#include <QCoreApplication>
#include <QTranslator>
#include <cassert>
#include "px4_custom_mode.h"
constexpr int MAV_MODE_FLAG_CUSTOM_MODE_ENABLED = 1;
struct Plugin {
    QString key, original;
    QString flightMode(int, uint32_t id) const { return id == PX4CustomMode::MANUAL ? key : QString(); }
    QString builtInFlightModeName(uint32_t id) const { return id == PX4CustomMode::MANUAL ? original : QString(); }
};
struct Vehicle {
    Plugin *_firmwarePlugin;
    bool enhanced;
    bool px4Firmware() const { return true; }
    bool isEnhancedSimplifiedChinese() const { return enhanced; }
    const Vehicle *qgcApp() const { return this; }
    QString flightModeDisplayLabel(const QString &, const QString &, bool) const;
    QString localizedAPMFlightModeName(const QString &name) const { return name; }
};
""" + method + """
int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    QTranslator translator;
    assert(translator.load(argv[1]));
    app.installTranslator(&translator);
    const auto builtin = QCoreApplication::translate("PX4FirmwarePlugin", "Manual");
    Plugin plugin{builtin, builtin};
    Vehicle vehicle{&plugin, true};
    auto label = [&]() { return vehicle.flightModeDisplayLabel(plugin.key, "%1 (%2)", false); };
    assert(label() == "手动 (Manual)");
    app.removeTranslator(&translator);
    vehicle.enhanced = false;
    assert(label() == "Manual" && plugin.key == builtin);
    app.installTranslator(&translator);
    vehicle.enhanced = true;
    assert(label() == "手动 (Manual)");
    plugin.key = "Manual";
    assert(label() == "手动 (Manual)");
    plugin.key = "Custom";
    assert(label() == "Custom");
}
"""

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        (path / "check.cpp").write_text(fixture)
        subprocess.run([QT / "bin/lrelease", ROOT / "translations/qgc_source_enhanced_zh_CN.ts",
                        "-qm", path / "zh.qm"], check=True)
        subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", f"-I{QT}/include", f"-I{QT}/include/QtCore",
                        f"-I{ROOT}/src/FirmwarePlugin/PX4", path / "check.cpp", f"-L{QT}/lib",
                        "-lQt6Core", "-o", path / "check"], check=True)
        subprocess.run([path / "check", path / "zh.qm"], check=True)
