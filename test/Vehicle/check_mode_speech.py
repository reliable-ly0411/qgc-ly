"""Exercise the actual mode speech dispatch with a recording sink, QtCore only."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
QT = Path(os.environ["QT_ROOT"])
source = (ROOT / "src/Vehicle/Vehicle.cc").read_text()


def section(start, end):
    return source[source.index(start):source.index(end, source.index(start))]


fixture = r"""
#include <QCoreApplication>
#include <QTranslator>
#include <QDebug>
#include <cassert>
#include "px4_custom_mode.h"
constexpr int MAV_MODE_FLAG_CUSTOM_MODE_ENABLED = 1;
struct Plugin {
    uint32_t id;
    QString key;
    QString builtInFlightModeName(uint32_t n) const { return id == n ? key : QString(); }
    QString flightMode(int, uint32_t n) const { return builtInFlightModeName(n); }
};
struct AudioOutput {
    QString text, fallback;
    QStringList parts;
    static AudioOutput *instance() { static AudioOutput sink; return &sink; }
    static QStringList integerSpeechParts(int n) { assert(n == 2); return {"二"}; }
    void say(QString t) { text = t; fallback.clear(); parts.clear(); }
    void sayLocalized(QString t, QString f, QStringList p) { text = t; fallback = f; parts = p; }
};
struct MultiVehicleManager {
    int size = 1;
    static MultiVehicleManager *instance() { static MultiVehicleManager m; return &m; }
    MultiVehicleManager *vehicles() { return this; }
    int count() const { return size; }
};
struct Vehicle {
    Q_DECLARE_TR_FUNCTIONS(Vehicle)
public:
    Plugin *_firmwarePlugin;
    Plugin *firmwarePlugin() { return _firmwarePlugin; }
    int type;
    uint32_t _custom_mode;
    int _base_mode = 1;
    bool enhanced = true;
    bool multiRotor() const { return type == 0; }
    bool fixedWing() const { return type == 1; }
    bool vtol() const { return false; }
    bool rover() const { return type == 2; }
    bool sub() const { return type == 3; }
    bool apmFirmware() const { return type < 4; }
    bool px4Firmware() const { return type == 4; }
    int id() const { return 2; }
    bool isEnhancedSimplifiedChinese() const { return enhanced; }
    const Vehicle *qgcApp() const { return this; }
    QString flightModeDisplayLabel(const QString &, const QString &, bool) const;
    QString localizedAPMFlightModeName(const QString &) const;
    bool _shouldSpeakVehicleId() const;
    QString _vehicleIdSpeech(bool localized = true);
    QStringList _vehicleIdSpeechParts(const QString &) const;
    void _say(const QString &, const QString & = {}, const QStringList & = {});
    void _handleFlightModeChanged(const QString &);
};
"""
cases = []
for i, family in enumerate(("Copter", "Plane", "Rover", "Sub")):
    plugin = ROOT / f"src/FirmwarePlugin/APM/Ardu{family}FirmwarePlugin"
    header = plugin.with_suffix(".h").read_text()
    fixture += re.search(r"struct APM" + family + r"Mode\b.*?\n};", header, re.S)[0] + "\n"
    names = dict(re.findall(r'(\w+)\s*=\s*tr\("([^"]+)"\)', header))
    for mode, key in re.findall(r'{\s*(APM' + family + r'Mode::\w+)\s*,\s*(\w+)', plugin.with_suffix(".cc").read_text()):
        cases.append(f'check({i}, {mode}, "{names[key]}", "Ardu{family}FirmwarePlugin");')
for mode, name in re.findall(r'(PX4CustomMode::\w+),\s+QT_TRANSLATE_NOOP\("PX4FlightModeDisplay", "([^"]+)"', source):
    cases.append(f'check(4, {mode}, "{name}", "PX4FirmwarePlugin");')

fixture += section("static const auto& px4ModeLabels", "bool Vehicle::setFlightModeCustom")
fixture += section("void Vehicle::_say(", "bool Vehicle::airship")
fixture += section("bool Vehicle::_shouldSpeakVehicleId", "    emit guidedModeChanged") + "}\n"
fixture += r"""
int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    QTranslator translator;
    for (int language = 0; language < 3; ++language) {
        if (language < 2) {
            assert(translator.load(argv[1 + language]));
            app.installTranslator(&translator);
        }
        int clips = 0, mixed = 0;
        auto check = [&](int type, uint32_t id, const char *name, const char *context) {
            QString key = QCoreApplication::translate(context, name);
            if (id == PX4CustomMode::AUTO_FOLLOW_TARGET) key = name;
            Plugin plugin{id, key};
            Vehicle v{&plugin, type, id};
            v.enhanced = language == 0;
            auto &sink = *AudioOutput::instance();
            for (int count : {1, 2}) {
                MultiVehicleManager::instance()->size = count;
                auto original = [&](QString raw) {
                    v._handleFlightModeChanged(raw);
                    assert(sink.text == Vehicle::tr("%1 %2 flight mode").arg(v._vehicleIdSpeech()).arg(raw).toLower());
                    assert(sink.fallback.isEmpty() && sink.parts.isEmpty());
                };
                original("Custom");
                original("自定义");
                original("");
                v._base_mode = 0;
                original(key);
                v._base_mode = 1;
                original(QString(name) + " X");
                v._custom_mode = UINT32_MAX;
                original(key);
                v._custom_mode = id;
                if (language != 0) { original(key); continue; }
                v._handleFlightModeChanged(key);
                const auto expected = QString("%1 %2 flight mode").arg(v._vehicleIdSpeech(false), name).toLower();
                const auto phrase = flightModeAnnouncement(v, id, key).localized;
                if (phrase.isEmpty()) {
                    if (sink.text != expected) {
                        if (mixed < 2 || (type == 4 && QString(name) == "Acro")) qWarning() << sink.text << expected;
                        ++mixed;
                    }
                    assert(sink.fallback.isEmpty() && sink.parts.isEmpty());
                    if (type == 4) {
                        v._handleFlightModeChanged(name);
                        assert(sink.text == expected);
                        plugin.key = "Frozen built-in";
                        v._handleFlightModeChanged(plugin.key);
                        assert(sink.text == expected);
                        plugin.key = key;
                    }
                } else {
                    ++clips;
                    assert(sink.text == (v._vehicleIdSpeech() + phrase).toLower());
                    assert(sink.fallback == expected && sink.parts == v._vehicleIdSpeechParts(phrase));
                }
            }
        };
""" + "\n".join(cases) + """
        qInfo() << language << clips << mixed;
        assert(clips == (language == 0 ? 86 : 0) && mixed == 0);
        app.removeTranslator(&translator);
    }
}
"""
assert len(cases) == 96
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    (path / "check.cpp").write_text(fixture)
    qms = []
    for language in ("enhanced_zh_CN", "zh_CN"):
        qms.append(path / (language + ".qm"))
        subprocess.run([QT / "bin/lrelease", "-silent", ROOT / f"translations/qgc_source_{language}.ts",
                        "-qm", qms[-1]], check=True)
    subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", f"-I{QT}/include", f"-I{QT}/include/QtCore",
                    f"-I{ROOT}/src/FirmwarePlugin/PX4", path / "check.cpp", f"-L{QT}/lib",
                    "-lQt6Core", "-o", path / "check"], check=True)
    subprocess.run([path / "check", *qms], check=True)
