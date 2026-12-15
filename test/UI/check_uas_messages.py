"""Offline Qt 5.15 message regression. Needs moc, lrelease and Qt5Qml/Gui via
pkg-config or QT5_INCLUDE_DIR and QT5_LIB_DIR. Requires the QtQuick 2.12 QML module.
"""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def check(tmp):
    def run(*args):
        subprocess.run(args, cwd=tmp, check=True, env=dict(os.environ, HOME=str(tmp),
                       XDG_RUNTIME_DIR=str(tmp), QT_QPA_PLATFORM="offscreen"))

    # Compile the complete handler against the probe's signal-only vehicle.
    for name in ("UASMessageHandler.cc", "UASMessageHandler.h"):
        shutil.copy(ROOT / "src/uas" / name, tmp)
    for name in ("QGCApplication.h", "QGCToolbox.h", "Vehicle.h", "MultiVehicleManager.h"):
        (tmp / name).touch()
    shutil.copy(HERE / "uas_message_probe.cpp", tmp)
    run("moc", "uas_message_probe.cpp", "-o", "probe.moc")
    run("moc", "UASMessageHandler.h", "-o", "handler.moc")
    for locale in ("zh_CN", "enhanced_zh_CN"):
        run("lrelease", "-silent", "-nounfinished", ROOT / f"translations/qgc_source_{locale}.ts",
            "-qm", f"{locale}.qm")

    # Use the same style expansion as the popup before Qt parses the HTML.
    qml = (ROOT / "src/ui/toolbar/MessageIndicator.qml").read_text(encoding="utf-8")
    start = qml.index("function formatMessage(")
    end = qml.index("\n            }", start)
    (tmp / "format.js").write_text(qml[start:end] + "\n}", encoding="utf-8")

    # Use the popup's actual insertion logic, including Qt's choice of line breaks.
    live = qml.index("function onNewFormattedMessage(")
    stop = qml.index("\n                }", live)
    (tmp / "CopyProbe.qml").write_text("""
import QtQuick 2.12
TextEdit {
    id: messageText
    readOnly: true
    textFormat: TextEdit.RichText
    property var qgcPal: ({ text: "black", warningText: "red" })
    property var metrics: ({ defaultFontPointSize: 12 })
    function scrollToEnd() {}
    function copyHistory() { selectAll(); copy(); deselect() }
""" + qml[start:end].replace("ScreenTools.", "metrics.") + "\n}\n" + qml[live:stop] + "\n}\n}\n",
        encoding="utf-8")

    if "QT5_INCLUDE_DIR" in os.environ:
        inc = Path(os.environ["QT5_INCLUDE_DIR"])
        flags = [f"-I{inc / part}" for part in ("", "QtCore", "QtGui", "QtQml")]
        flags += ["-L" + os.environ["QT5_LIB_DIR"], "-lQt5Qml", "-lQt5Gui", "-lQt5Core"]
    else:
        flags = shlex.split(subprocess.check_output(
            ["pkg-config", "--cflags", "--libs", "Qt5Qml", "Qt5Gui"], text=True))
    run(os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", "uas_message_probe.cpp", *flags, "-o", "probe")
    run("./probe")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))
