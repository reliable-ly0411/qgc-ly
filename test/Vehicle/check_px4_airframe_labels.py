"""Qt 5 offline PX4 label test. Use Qt5 moc, rcc and pkg-config or QT5_INCLUDE_DIR/QT5_LIB_DIR."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
px4 = root / "src/AutoPilotPlugins/PX4"


def run(out):
    # Do not link the vehicle toolbox or construct the controller. Exercise its pure label method.
    for stem in ("PX4AirframeLoader", "AirframeComponentAirframes", "FirmwareTextZH"):
        for ext in (".cc", ".h"):
            directory = root / "src/FactSystem" if stem == "FirmwareTextZH" else px4
            shutil.copy(directory / (stem + ext), out)
    controller = (px4 / "AirframeComponentController.cc").read_text()
    pos = controller.index("QString AirframeComponentController::airframeLabel")
    (out / "label.inc").write_text(controller[pos:controller.index("\n}", pos) + 2])
    (out / "ParameterManager.h").write_text("#include <QtCore>\nclass FactMetaData;\n")
    (out / "FactSystem.h").touch()
    (out / "UASInterface.h").write_text("class UASInterface;\n")
    (out / "AutoPilotPlugin.h").write_text("class AutoPilotPlugin;\n")
    (out / "QGCLoggingCategory.h").write_text("#define QGC_LOGGING_CATEGORY Q_LOGGING_CATEGORY\n")
    (out / "QGCApplication.h").write_text("""
struct TestApp { bool runningUnitTests() const { return qEnvironmentVariableIsSet("TEST_RESOURCE"); } };
inline TestApp *qgcApp() { static TestApp app; return &app; }
""")
    shutil.copy(Path(__file__).with_name("px4_airframe_labels.cpp"), out)
    subprocess.run(["moc", "PX4AirframeLoader.h", "-o", "moc_loader.cpp"], cwd=out, check=True)
    if "QT5_INCLUDE_DIR" in os.environ:
        inc = Path(os.environ["QT5_INCLUDE_DIR"])
        flags = [f"-I{inc}/{part}" for part in ("", "QtCore", "QtGui", "QtQml", "QtQuick")]
        flags += ["-L" + os.environ["QT5_LIB_DIR"], "-l:libQt5Core.so.5"]
    else:
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt5Quick"], text=True).split()
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++17", "-fPIC", "-include", "QtCore",
                    "PX4AirframeLoader.cc", "AirframeComponentAirframes.cc", "FirmwareTextZH.cc",
                    "moc_loader.cpp", "px4_airframe_labels.cpp", *flags, "-o", "probe"], cwd=out, check=True)
    shutil.copy(root / "translations/firmware/zh_CN/Airframes.json", out)
    (out / "data.qrc").write_text("""<RCC>
<qresource prefix="/AutoPilotPlugins/PX4"><file>AirframeFactMetaData.xml</file></qresource>
<qresource prefix="/firmware/zh_CN"><file>Airframes.json</file></qresource>
</RCC>""")
    real = (px4 / "AirframeFactMetaData.xml").read_text()
    sample = """<airframes><version>1</version>
<airframe_version_major>1</airframe_version_major><airframe_version_minor>1</airframe_version_minor>
<airframe_group name="Airship" image="">
<airframe name="Cloudship" id="91"/><airframe name="Cloudship custom" id="17"/>
</airframe_group></airframes>"""
    minor = "<airframe_version_minor>1</airframe_version_minor>"
    major = minor.replace("minor", "major")
    old = sample.replace(minor, minor.replace(">1<", ">0<"))
    new = sample.replace(minor, minor.replace(">1<", ">2<"))
    failures = []
    for case, resource, cache, translate in [
        ("bundled", real, "", True), ("unit", real, old, True),
        ("cache-old", real, old, False), ("cache-new", real, new, False),
        ("cache-same-version", real, sample, True),
        ("cache-link", real, sample, False),
        ("cache-missing", real, sample.replace(major, ""), False),
        ("cache-duplicate", real, sample.replace(major, major + major), False),
        ("cache-invalid", real, sample.replace(minor, minor.replace(">1<", ">x<")), False),
        ("cache-late", real, sample.replace(minor, "").replace("</airframes>", minor + "</airframes>"), False),
        ("matching", sample, "", True), ("old", old, "", False), ("new", new, "", False),
        ("missing", sample.replace(minor, ""), "", False),
        ("missing-both", sample.replace(minor, "").replace(major, ""), "", False),
        ("major", sample.replace(major, major.replace(">1<", ">2<")), "", False),
        ("invalid", sample.replace(major, major.replace(">1<", ">x<")), "", False),
        ("duplicate", sample.replace(minor, minor * 2), "", False),
        ("schema", sample.replace("<version>1", "<version>2"), "", False),
        ("malformed", sample.replace("</airframes>", ""), "", False),
    ]:
        (out / "AirframeFactMetaData.xml").write_text(resource)
        (out / "cache.xml").write_text(cache)
        subprocess.run(["rcc", "-binary", "data.qrc", "-o", "data.rcc"], cwd=out, check=True)
        env = dict(os.environ, HOME=str(out), XDG_CONFIG_HOME=str(out / case))
        env.pop("TEST_RESOURCE", None)
        if case == "unit":
            env["TEST_RESOURCE"] = "1"
        if subprocess.run(["./probe", case, str(int(translate))], cwd=out, env=env).returncode:
            failures.append(case)
    if failures:
        raise SystemExit("Failed: " + ", ".join(failures))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory))
