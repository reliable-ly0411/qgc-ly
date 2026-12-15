"""Qt 5 offline display regression. Run with Qt5 moc on PATH and Qt5 pkg-config or QT5_INCLUDE_DIR/QT5_LIB_DIR."""
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
src = here.parents[1] / "src"
facts = src / "FactSystem"


def prepare(out):
    for name in ("Fact.cc", "Fact.h", "FactMetaData.h", "FactControls/FactComboBox.qml"):
        shutil.copy(facts / name, out)
    shutil.copy(os.getenv("FIRMWARE_TEXT_HEADER", facts / "FirmwareTextZH.h"), out / "FirmwareTextZH.h")
    for name in ("QGCMAVLink.h", "QGCCorePlugin.h", "QGCApplication.h", "FactValueSliderListModel.h"):
        (out / name).touch()
    # Only the unitless metadata path is needed. Avoid settings, file I/O and the vehicle toolbox.
    meta = (facts / "FactMetaData.cc").read_text()
    def section(start, stop):
        pos = meta.index(start)
        return meta[pos:meta.index(stop, pos)]
    (out / "metadata.inc").write_text(
        section("const char* FactMetaData::kDefaultCategory", "const char* FactMetaData::qgcFileType")
        + section("FactMetaData::FactMetaData(QObject*", "void FactMetaData::setBuiltInTranslator")
        + "void FactMetaData::setBuiltInTranslator() { setTranslators(_defaultTranslator, _defaultTranslator); }\n"
        + section("double FactMetaData::cookedIncrement", "FactMetaData* FactMetaData::createFromJsonObject")
        + section("QVariant FactMetaData::cookedMax", "void FactMetaData::setVolatileValue"))
    # Exercise the real label binding without requiring the application's visual theme.
    combo = (src / "QmlControls/QGCComboBox.qml").read_text()
    label = next(line for line in combo.splitlines() if "control.alternateText ===" in line)
    (out / "QGCComboBox.qml").write_text("""import QtQuick 2.12
import QtQuick.Templates 2.12 as T
T.ComboBox {
    id: control
    property var displayLabels: []
    property string alternateText: ""
""" + combo[combo.index("    function _itemLabel"):combo.index("    function _adjustSizeToContents")] + """
    delegate: Item {}
    contentItem: Text {
        objectName: "label"
""" + label + """
    }
}
""")
    # Keep the card's actual display bindings and index selection, without the vehicle controller.
    page = (src / "AutoPilotPlugins/APM/APMAirframeComponent.qml").read_text()
    helper = re.search(r"function frameLabel\(.*?\n            }", page, re.S)[0]
    title = re.search(r"id:\s+title\s+(.*?)\n                        }", page, re.S)[1]
    combo = re.search(r"QGCComboBox \{.*?\n                                }", page, re.S)[0]
    (out / "QGCLabel.qml").write_text("import QtQuick 2.12\nText {}\n")
    (out / "Card.qml").write_text("""import QtQuick 2.12
import QtQuick.Layouts 1.2
Item {
    id: mainColumn
    width: 142
    property var _frameClass: frameClassFact
    property var _frameType: frameTypeFact
    property bool _frameTypeAvailable: !!_frameType
    property var airframeCheckBox: ({checked: true})
    property var object: ({name:"Quad", frameClass:1, frameTypeSupported:!!_frameType,
                           frameTypeEnumStrings:["X", "Plus", "Vendor"], frameTypeEnumValues:[1, 0, 3]})
    property string result: [title.text, combo.currentText, combo.currentIndex,
                             combo.displayLabels.join("|")].join(";")
    property bool wrapped: combo.contentItem.lineCount > 1 && !combo.contentItem.truncated
                           && combo.contentItem.paintedHeight <= combo.contentItem.height + 1
    Component.onCompleted: combo.width = 42
    function removeType() { _frameType = null }
""" + helper + "\n    Text { id: title; " + title + "\n    }\n" + combo + "\n}")
    shutil.copy(here / "firmware_fact_probe.cpp", out)


def run(out):
    prepare(out)
    for name in ("Fact", "FactMetaData"):
        subprocess.run(["moc", name + ".h", "-o", "moc_" + name + ".cpp"], cwd=out, check=True)
    subprocess.run(["moc", "firmware_fact_probe.cpp", "-o", "probe.moc"], cwd=out, check=True)
    if "QT5_INCLUDE_DIR" in os.environ:
        inc = Path(os.environ["QT5_INCLUDE_DIR"])
        flags = ["-I" + str(inc / m) for m in ("", "QtCore", "QtGui", "QtQml", "QtQuick")]
        flags += ["-L" + os.environ["QT5_LIB_DIR"]] + ["-l:libQt5" + m + ".so.5" for m in ("Quick", "Qml", "Gui", "Core")]
    else:
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt5Quick"], text=True).split()
    subprocess.run([os.getenv("CXX", "g++"), "-std=c++17", "-fPIC", "firmware_fact_probe.cpp",
                    *flags, "-o", "probe"], cwd=out, check=True)
    subprocess.run(["./probe"], cwd=out, check=True, env=dict(os.environ, QT_QPA_PLATFORM="offscreen",
                   QT_QUICK_BACKEND="software", HOME=str(out), XDG_RUNTIME_DIR=str(out)))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory))
