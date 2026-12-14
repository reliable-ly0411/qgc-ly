"""Linux offline Fact regression. Run with QT_ROOT pointing to a Qt 6.8 host kit."""
import os
from pathlib import Path
import subprocess
import tempfile
import firmware_catalog

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
QT = Path(os.environ["QT_ROOT"])
FACT = SRC / "FactSystem"


def build(tmp, fixture="fact_display.cpp", gui=False):
    # Supply only the application state needed by Fact. No controller, link or settings store.
    (tmp / "QGCApplication.h").write_text("""
#pragma once
#include <QQmlApplicationEngine>
struct App {
    bool enhanced = false;
    QQmlApplicationEngine engine;
    QQmlApplicationEngine *qmlAppEngine() { return &engine; }
    bool isEnhancedSimplifiedChinese() const { return enhanced; }
    bool runningUnitTests() const { return true; }
    void showRebootAppMessage(QString) { abort(); }
};
inline App *testApp;
inline App *qgcApp() { return testApp; }
""")
    (tmp / "QGCLoggingCategory.h").write_text("#define QGC_LOGGING_CATEGORY Q_LOGGING_CATEGORY\n")
    (tmp / "QGCCorePlugin.h").write_text("""
struct QGCCorePlugin {
    static QGCCorePlugin *instance() { abort(); }
    void adjustSettingMetaData(QString, FactMetaData&) { abort(); }
};
""")
    (tmp / "MAVLinkLib.h").write_text("#define MAVLINK_MSG_PARAM_EXT_SET_FIELD_PARAM_VALUE_LEN 128\n")

    sources = [Path(__file__).with_name(fixture), *firmware_catalog.sources(QT, tmp)]
    for name in ("Fact", "FactMetaData", "FactValueSliderListModel"):
        moc = tmp / f"moc_{name}.cpp"
        subprocess.run([QT / "libexec/moc", FACT / f"{name}.h", "-o", moc], check=True)
        sources.extend([FACT / f"{name}.cc", moc])
    includes = [tmp, FACT, SRC / "QmlControls", SRC / "Settings", SRC / "Utilities", QT / "include",
                QT / "include/QtCore", QT / "include/QtQml"]
    if gui:
        includes.append(QT / "include/QtGui")
    subprocess.run([os.getenv("CXX", "c++"), "-std=c++20", "-fPIC", "-ffunction-sections",
                    "-fdata-sections", "-Wl,--gc-sections", *[f"-I{p}" for p in includes],
                    *sources, f"-L{QT}/lib", *(["-lQt6Gui"] if gui else []), "-lQt6Qml", "-lQt6Core",
                    "-o", tmp / "check"], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        build(Path(directory))
        subprocess.run([Path(directory) / "check"], check=True)
