"""Run with Qt 5 moc and pkg-config (or QT5_INCLUDE_DIR / QT5_LIB_DIR). No QGC startup."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

src = Path(__file__).resolve().parents[2] / "src"
px4 = src / "FirmwarePlugin/PX4"
facts = src / "FactSystem"


def run(out):
    # Compile the original XML parser, isolating its unrelated application dependencies.
    for name in ("PX4ParameterMetaData.cc", "PX4ParameterMetaData.h"):
        shutil.copy(px4 / name, out)
    shutil.copy(facts / "FactMetaData.h", out)
    for name in ("AutoPilotPlugin.h", "QGCApplication.h", "Vehicle.h"):
        (out / name).touch()
    (out / "FactSystem.h").write_text('#include "FactMetaData.h"\nenum MAV_TYPE { MAV_TYPE_GENERIC };\n')
    (out / "QGCLoggingCategory.h").write_text(
        '#define QGC_LOGGING_CATEGORY Q_LOGGING_CATEGORY\nQ_LOGGING_CATEGORY(ParameterManagerLog, "parameters")\n')
    # Retain the real conversions and range checks. No user unit preferences or JSON loaders.
    meta = (facts / "FactMetaData.cc").read_text()

    def section(start, stop):
        pos = meta.index(start)
        return meta[pos:meta.index(stop, pos)]

    (out / "metadata.cpp").write_text(
        '#include "FactMetaData.h"\n'
        + section("#include <QDebug>", "const FactMetaData::AppSettingsTranslation_s")
        + section("const char* FactMetaData::_rgKnownTypeStrings", "size_t FactMetaData::typeToSize")
        + "void FactMetaData::_setAppSettingsTranslators() {}\n"
        + section("double FactMetaData::cookedIncrement", "FactMetaData* FactMetaData::createFromJsonObject")
        + section("QVariant FactMetaData::cookedMax", "bool FactMetaData::_parseEnum"))

    for name in ("FactMetaData", "PX4ParameterMetaData"):
        subprocess.run(["moc", name + ".h", "-o", "moc_" + name + ".cpp"], cwd=out, check=True)
    if "QT5_INCLUDE_DIR" in os.environ:
        inc = Path(os.environ["QT5_INCLUDE_DIR"])
        flags = [f"-I{inc}", f"-I{inc}/QtCore", "-L" + os.environ["QT5_LIB_DIR"], "-l:libQt5Core.so.5"]
    else:
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt5Core"], text=True).split()
    shutil.copy(Path(__file__).with_name("px4_first_parameter.cpp"), out)
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++17", "-fPIC", "px4_first_parameter.cpp",
                    "PX4ParameterMetaData.cc", "metadata.cpp", "moc_FactMetaData.cpp",
                    "moc_PX4ParameterMetaData.cpp", *flags, "-o", "probe"], cwd=out, check=True)
    subprocess.run(["./probe", px4 / "PX4ParameterFactMetaData.xml"], cwd=out, check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory))
