"""Exercise the real mode page's scroll lifecycle with a reused Qt Quick viewport."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class FlightModeDrawerTest(unittest.TestCase):
    def test_reopen_and_expand(self):
        src = Path(__file__).resolve().parents[2] / "src/QmlControls/FlightModeIndicator.qml"
        source = src.read_text()
        start = source.index("ToolIndicatorPage {", source.index("id: drawerComponent"))
        end = source.index("\n    }", start)
        page = source[start:end].strip()
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            # Only supply the page interface. No vehicle, settings, or actions are needed.
            (tmp / "ToolIndicatorPage.qml").write_text("""
import QtQuick
Item {
    property var drawer
    property bool expanded: false
    property bool showExpand
    property bool waitForParameters
    property Component contentComponent
    property Component expandedComponent
}
""")
            (tmp / "tst_drawer.qml").write_text("""
import QtQuick
import QtTest
Item {
    id: control
    width: 944
    height: 566
    property bool waitForParameters: false
    property bool editMode: false
    property Component flightModeContentComponent
    property Component flightModeExpandedComponent
    QtObject {
        id: popup
        property var contentItem: viewport
    }
    Flickable {
        id: viewport
        height: 431
        width: 300
        contentHeight: 1013
    }
    Component {
        id: modePage
        PAGE
    }
    TestCase {
        name: "ModeDrawer"
        when: windowShown
        function test_scroll() {
            for (let i = 0; i < 2; ++i) {
                viewport.contentY = viewport.contentHeight - viewport.height
                const page = createTemporaryObject(modePage, control)
                page.drawer = popup
                compare(viewport.contentY, viewport.originY)
                viewport.contentY = viewport.contentHeight - viewport.height
                page.expanded = true
                compare(viewport.contentY, viewport.originY)
                control.editMode = true
                page.expanded = false
                verify(!control.editMode)
                page.destroy()
            }
        }
    }
}
""".replace("PAGE", page))
            subprocess.run(["qmltestrunner", "-input", directory], check=True, timeout=15,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))


if __name__ == "__main__":
    unittest.main()
