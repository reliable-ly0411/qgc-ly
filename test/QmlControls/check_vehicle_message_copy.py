"""Run the message TextArea under Qt's private offscreen clipboard with QT_ROOT set. Add --handler for the Qt 6 C++ integration test."""
import os
from pathlib import Path
import re
import shutil
import sys
import subprocess
import tempfile

qt = Path(os.environ["QT_ROOT"])
controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    source = (controls / "VehicleMessageList.qml").read_text()
    source = re.sub(r"^import QGroundControl.*", "", source, flags=re.M)
    source = source.replace("ScreenTools.", "metrics.").replace("QGroundControl.globalPalette", "qgcPal")
    (folder / "VehicleMessageList.qml").write_text(source)
    for name, body in {
        "FactPanelController": "QtObject {}",
        "ParameterEditorDialog": "Item { property string title; property var fact; property bool destroyOnClose }",
        "QGCColoredImage": 'Image { property color color; onSourceChanged: source = "" }',
    }.items():
        (folder / (name + ".qml")).write_text("import QtQuick\n" + body)

    area = re.sub(r"^import QGroundControl.*", "", (controls / "QGCMouseArea.qml").read_text(), flags=re.M)
    (folder / "QGCMouseArea.qml").write_text(area.replace("ScreenTools.", "metrics.").replace(
        "QGroundControl.corePlugin.showTouchAreas", "false"))

    fixture = r"""
import QtQuick
import QtTest
Item {
    id: mainWindow
    width: 600; height: 400
    property int closed: 0
    function closeIndicatorDrawer() { ++closed }
    QtObject {
        id: metrics
        property int defaultFontPixelWidth: 8
        property int defaultFontPixelHeight: 20
        property real defaultFontPointSize: 11
        property bool isMobile: false
        property real minTouchPixels: 80
    }
    QtObject {
        id: qgcPal
        property color text: "black"
        property color warningText: "red"
        property color button: "gray"
        property color buttonText: "white"
        signal paletteChanged()
    }
    VehicleMessageList { id: messages; width: 400 }
    TextEdit { id: pasted; y: 250; textFormat: TextEdit.PlainText }
"""
    (folder / "tst_copy.qml").write_text(fixture + r"""
    property var _activeVehicle: history
    QtObject {
        id: history
        property string saved: ""
        readonly property string formattedMessages: saved
        signal newFormattedMessage(string formattedMessage)
        function resetAllMessages() {}
        function clearMessages() { saved = "" }
    }
    TestCase {
        name: "VehicleMessageCopy"
        when: windowShown
        function test_copy() {
            const prefix = "[12:01] Info: "
            const original = "A   & <B>\n  next\tline"
            const html = '<font style="<#N>">' + prefix + 'A   &amp; &lt;B&gt;<br/>  next\tline<br/>【译】附注</font><br/>'
            history.newFormattedMessage(html)
            // Update the history without emitting a second new-message signal.
            history.saved = html
            for (let i = 0; i < 2; ++i) {
                messages.select(prefix.length, prefix.length + original.length)
                messages.copy()
                pasted.clear()
                pasted.paste()
                compare(pasted.text, original)
                qgcPal.paletteChanged()
            }
            // On mobile the clear target extends left of the visible icon.
            metrics.defaultFontPointSize = 12
            metrics.isMobile = true
            history.saved = '<font style="<#N>">[12:34:56.789 ] 通知: EKF3 IMU0 is using GPS<br/></font>'
            qgcPal.paletteChanged()
            const icon = messages.childAt(messages.width - 12, 12)
            const target = icon.childAt(icon.width / 2, icon.height / 2)
            const left = target.mapToItem(messages, 0, 0).x
            verify(left < icon.x)
            verify(messages.width - messages.rightPadding <= left)
            const end = messages.positionToRectangle(messages.getText(0, messages.length).indexOf("using") + 5)
            mouseClick(messages, end.x - 2, end.y + end.height / 2)
            compare(closed, 0)
            verify(!messages.noMessages)
            mouseClick(messages, messages.width - 12, 12)
            compare(closed, 1)
            compare(history.saved, "")
            verify(messages.noMessages)
            qgcPal.paletteChanged()
            verify(messages.noMessages)
        }
    }
}
""")
    env = {"LANG": "C.UTF-8", "HOME": tmp, "TMPDIR": tmp, "QT_QPA_PLATFORM": "offscreen",
           "QT_QUICK_BACKEND": "software", "LD_LIBRARY_PATH": f"{qt}/lib:{qt}"}
    runner = qt / "bin/qmltestrunner"
    if "--handler" in sys.argv:
        # Compile only the real history/formatting code. Transport is never entered.
        for name in ("StatusTextHandler.cc", "StatusTextHandler.h"):
            shutil.copy(controls.parent / "MAVLink" / name, folder)
        shutil.copy(Path(__file__).with_name("message_copy_runner.cpp"), folder / "runner.cpp")
        (folder / "QGCLoggingCategory.h").write_text("#define QGC_LOGGING_CATEGORY Q_LOGGING_CATEGORY\n")
        (folder / "MAVLinkLib.h").write_text("""
#include <QtCore/QMap>
#include <cstdlib>
#include <cstring>
enum MAV_COMPONENT { MAV_COMP_ID_USER1, MAV_COMPONENT_ENUM_END };
enum MAV_SEVERITY { MAV_SEVERITY_EMERGENCY, MAV_SEVERITY_ALERT, MAV_SEVERITY_CRITICAL,
                    MAV_SEVERITY_ERROR, MAV_SEVERITY_WARNING, MAV_SEVERITY_NOTICE,
                    MAV_SEVERITY_INFO, MAV_SEVERITY_DEBUG };
constexpr int MAVLINK_MSG_ID_STATUSTEXT = 253, MAVLINK_MSG_STATUSTEXT_FIELD_TEXT_LEN = 50;
struct mavlink_message_t { int msgid, compid; };
struct mavlink_statustext_t { int id, severity, chunk_seq; };
inline void mavlink_msg_statustext_get_text(const mavlink_message_t *, char *) { std::abort(); }
inline void mavlink_msg_statustext_decode(const mavlink_message_t *, mavlink_statustext_t *) { std::abort(); }
""")

        def build(*args):
            subprocess.run(args, cwd=folder, env={**os.environ, **env}, check=True)

        for locale in ("zh_CN", "enhanced_zh_CN"):
            ts = controls.parents[1] / "translations" / f"qgc_source_{locale}.ts"
            build(qt / "bin/lrelease", "-silent", "-nounfinished", ts, "-qm", locale + ".qm")
        build(qt / "libexec/moc", "StatusTextHandler.h", "-o", "moc_handler.cpp")
        build(qt / "libexec/moc", "runner.cpp", "-o", "runner.moc")
        runner = folder / "runner"
        modules = ["QuickTest", "Quick", "Test", "Qml", "Gui", "Core"]
        build("g++", "-std=c++20", "-fPIC", "-I.", f"-I{qt}/include",
              *(f"-I{qt}/include/Qt{m}" for m in modules),
              "runner.cpp", "StatusTextHandler.cc", "moc_handler.cpp",
              f"-L{qt}/lib", *(f"-lQt6{m}" for m in modules), "-o", runner)
        (folder / "tst_history.qml").write_text(fixture + r"""
    property var _activeVehicle: handler
    TestCase {
        name: "VehicleMessageHistory"
        when: windowShown
        function copyAll() {
            messages.selectAll()
            messages.copy()
            pasted.clear()
            pasted.paste()
            return pasted.text
        }
        function test_history() {
            const raw = "  <#N> <b>A</b> &amp; %1 '中文'  😃\n\n  end\t  "
            const known = "Landing detected"
            verify(handler.language("enhanced_zh_CN"))
            handler.add(raw, "", false)
            handler.add(known, 'See\r\n<a href="param://TEST">TEST</a> &amp; more', true)
            handler.add("third\r\nline", "", false)
            // The stored text stays verbatim. Qt's plain clipboard uses one LF per line break.
            verify(handler.hasOriginal("third\r\nline"))
            const original = copyAll()
            const stamp = /\[\d\d:\d\d:\d\d\.\d{3} \] /g
            compare(original.replace(stamp, ""), "信息: third\nline\n警告: " + known +
                    "\n【译】检测到着陆\nSee\nTEST & more\n信息: " + raw + "\n")
            compare(original.match(stamp).length, 3)
            const plain = original.replace(/信息: /g, "Info: ").replace("警告: ", "Warning: ")
                                  .replace("\n【译】检测到着陆", "")
            for (const lang of ["zh_CN", "", "enhanced_zh_CN"]) {
                verify(handler.language(lang))
                const expected = lang === "enhanced_zh_CN" ? original : plain
                compare(copyAll(), expected)
                qgcPal.text = qgcPal.text.toString() === "#000000" ? "white" : "black"
                qgcPal.paletteChanged()
                compare(copyAll(), expected)
                const rect = messages.positionToRectangle(expected.indexOf("TEST"))
                compare(messages.linkAt(rect.x + 1, rect.y + rect.height / 2), "param://TEST")
            }
            mouseClick(messages, messages.width - 12, 12)
            compare(closed, 1)
            compare(handler.formattedMessages, "")
            verify(messages.noMessages)
            verify(handler.language(""))
            qgcPal.paletteChanged()
            verify(messages.noMessages)
            handler.add("fresh", "", false)
            compare(copyAll().replace(stamp, ""), "Info: fresh\n")
        }
    }
}
""")
    subprocess.run([runner, "-platform", "offscreen", "-input", folder], cwd=folder, env=env, check=True)
