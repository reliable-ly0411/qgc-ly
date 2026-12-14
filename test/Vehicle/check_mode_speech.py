"""Silent Qt 5 regression for Vehicle speech dispatch. Requires Qt 5 tools and Qt5Core."""
from pathlib import Path
import os
import re
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
src = root / "src"
vehicle = (src / "Vehicle/Vehicle.cc").read_text()
fixture = r"""
#include <QtCore>
#include <cassert>
#include "px4_custom_mode.h"
static_assert(QT_VERSION_MAJOR == 5);
constexpr int MAV_MODE_FLAG_CUSTOM_MODE_ENABLED = 1;
struct AudioOutput {
    QString text, fallback;
    QStringList parts;
    static QStringList integerSpeechParts(int n) { assert(n == 2); return {"二"}; }
    void say(QString t) { text = t; fallback.clear(); parts.clear(); }
    void sayLocalized(QString t, QString f, QStringList p) { text = t; fallback = f; parts = p; }
};
struct Toolbox {
    AudioOutput sink;
    int size = 1;
    AudioOutput *audioOutput() { return &sink; }
    Toolbox *multiVehicleManager() { return this; }
    Toolbox *vehicles() { return this; }
    int count() const { return size; }
};
struct Vehicle {
    Q_DECLARE_TR_FUNCTIONS(Vehicle)
public:
    Toolbox *_toolbox;
    int family;
    uint32_t _custom_mode;
    bool enhanced;
    int _base_mode = 1;
    int id() const { return 2; }
    bool multiRotor() const { return family == 0; }
    bool fixedWing() const { return family == 1; }
    bool vtol() const { return false; }
    bool rover() const { return family == 2; }
    bool sub() const { return family == 3; }
    bool px4Firmware() const { return family == 4; }
    bool apmFirmware() const { return family < 4; }
    const Vehicle *qgcApp() const { return this; }
    bool isEnhancedSimplifiedChinese() const { return enhanced; }
    void _say(const QString &, const QString & = {}, const QStringList & = {});
    bool _shouldSpeakVehicleId() const;
    QString _vehicleIdSpeech(bool = true);
    QStringList _vehicleIdSpeechParts(const QString &) const;
    void _handleFlightModeChanged(const QString &);
};
"""

cases = []
for index, family in enumerate(("Copter", "Plane", "Rover", "Sub")):
    plugin = src / f"FirmwarePlugin/APM/Ardu{family}FirmwarePlugin"
    enum = re.search(r"enum Mode\s*\{.*?\};", plugin.with_suffix(".h").read_text(), re.S)[0]
    fixture += f"struct APM{family}Mode {{ {enum} }};\n"
    mapping = plugin.with_suffix(".cc").read_text().split("setEnumToStringMapping(")[1].split("});")[0]
    for mode, name in re.findall(r'{\s*(\w+),\s*"([^"]+)"', mapping):
        cases.append(f'check({index}, APM{family}Mode::{mode}, "{name}");')

px4 = (src / "FirmwarePlugin/PX4/PX4FirmwarePlugin.cc").read_text()
names = dict(re.findall(r'(_\w+FlightMode)\s*\(tr\("([^"]+)"\)', px4))
ids = re.findall(r'{ (PX4_CUSTOM_MAIN_MODE_\w+),\s+(\w+),', px4)
keys = re.findall(r'&(_\w+FlightMode),', px4.split("const QString* rgModeNames[] = {")[1].split("};")[0])
assert len(ids) == len(keys) == 18
for (main, sub), key in zip(ids, keys):
    cases.append(f'check(4, px4ModeKey({main}, {sub}), "{names[key]}");')
assert len(cases) == 90

fixture += vehicle[vehicle.index("void Vehicle::_say("):vehicle.index("bool Vehicle::airship")]
start = vehicle.index("bool Vehicle::_shouldSpeakVehicleId")
fixture += vehicle[start:vehicle.index("    emit guidedModeChanged", start)] + "}\n"
fixture += r"""
void resource(const QString &text, bool part) {
    const auto hash = QCryptographicHash::hash(text.normalized(QString::NormalizationForm_C).toUtf8(),
                                               QCryptographicHash::Sha256).toHex();
    QFile file(":/Speech/zh-CN-XiaoxiaoNeural/" + QString(part ? "parts/" : "") + hash + (part ? ".pcm" : ".wav"));
    assert(file.open(QIODevice::ReadOnly) && file.size() > 0);
}
int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    assert(QResource::registerResource(argv[1]));
    for (int lang = 0; lang < 3; ++lang) {
        QTranslator translator;
        if (lang < 2) {
            assert(translator.load(argv[lang+2]));
            app.installTranslator(&translator);
        }
        int recorded[5] = {};
        auto check = [&](int family, uint32_t mode, const char *name) {
            Toolbox box;
            Vehicle v{&box, family, mode, lang == 0};
            const auto &sink = box.sink;
            QString key = family == 4 ? QCoreApplication::translate("PX4FirmwarePlugin", name) : QString(name);
            for (int count : {1, 2}) {
                box.size = count;
                auto original = [&](const QString &raw) {
                    v._handleFlightModeChanged(raw);
                    assert(sink.text == Vehicle::tr("%1 %2 flight mode").arg(v._vehicleIdSpeech()).arg(raw).toLower());
                    assert(sink.fallback.isEmpty() && sink.parts.isEmpty());
                };
                original("Custom");
                original(QString(name) == "Manual" ? "Acro" : "Manual");
                original(QString(name) + " (1)");
                original("自定义");
                v._custom_mode = UINT32_MAX;
                original(key);
                v._custom_mode = mode;
                v._base_mode = 0;
                original(key);
                v._base_mode = 1;
                if (lang != 0) { original(key); continue; }
                v._handleFlightModeChanged(key);
                auto english = QString("%1 %2 flight mode").arg(v._vehicleIdSpeech(false), name).toLower();
                if (family == 2 || family == 3) {
                    const QStringList shared = family == 2
                        ? QStringList{"Manual", "Auto", "Guided", "RTL", "Smart RTL"}
                        : QStringList{"Manual", "Stabilize", "Auto", "Guided", "Position Hold"};
                    assert(shared.contains(key) == !sink.fallback.isEmpty());
                    if (shared.contains(key)) {
                        const auto phrase = QCoreApplication::translate("FlightModeSpeech",
                            (key + " flight mode").toUtf8().constData());
                        assert(sink.text == (v._vehicleIdSpeech() + phrase).toLower());
                    }
                }
                if (sink.fallback.isEmpty()) {
                    assert(sink.text == english && sink.parts.isEmpty());
                } else {
                    ++recorded[family];
                    assert(sink.fallback == english);
                    if (count == 1) {
                        assert(sink.parts.isEmpty());
                        resource(sink.text.trimmed(), false);
                    } else {
                        assert(sink.parts.size() == 3 && sink.parts[0] == "二" && sink.parts[1] == "号载具");
                        assert(sink.text == (v._vehicleIdSpeech() + sink.parts.last()).toLower());
                        for (const auto &part : sink.parts) resource(part, true);
                    }
                }
            }
        };
""" + "\n".join(cases) + """
        const int expected[] = {10, 13, 5, 5, 10};
        for (int i = 0; i < 5; ++i) assert(recorded[i] == (lang == 0 ? expected[i] * 2 : 0));
        app.removeTranslator(&translator);
    }
    qInfo() << qVersion() << "90 modes, 3 locales, single and numbered speech passed";
}
"""

with tempfile.TemporaryDirectory() as directory:
    tmp = Path(directory)
    (tmp / "check.cpp").write_text(fixture)
    subprocess.run(["rcc", "--binary", src / "Audio/XiaoxiaoAudio.qrc", "-o", tmp / "audio.rcc"], check=True)
    qms = []
    for lang in ("enhanced_zh_CN", "zh_CN"):
        qms.append(tmp / (lang + ".qm"))
        subprocess.run(["lrelease", "-silent", root / f"translations/qgc_source_{lang}.ts", "-qm", qms[-1]], check=True)
    if "QT5_INCLUDE_DIR" in os.environ:
        include = Path(os.environ["QT5_INCLUDE_DIR"])
        flags = [f"-I{include}", f"-I{include}/QtCore", "-L" + os.environ["QT5_LIB_DIR"], "-lQt5Core"]
    else:
        flags = shlex.split(subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt5Core"], text=True))
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++17", "-fPIC", f"-I{src}/FirmwarePlugin/PX4",
                    tmp / "check.cpp", *flags, "-o", tmp / "check"], check=True)
    subprocess.run([tmp / "check", tmp / "audio.rcc", *qms], check=True)
