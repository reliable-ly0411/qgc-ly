"""Check the actual template grid across compact and large panel heights."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PlanTemplates(unittest.TestCase):
    def test_resize(self):
        folder = ROOT / "src"
        plan = next(p for p in (folder / "QmlControls/PlanView.qml", folder / "PlanView/PlanView.qml") if p.is_file())
        source = plan.read_text()
        start = source.rindex("GridLayout {", 0, source.index("model: _planMasterController.planCreators"))
        grid = source[start:source.index("SectionHeader {", start)]
        grid = grid.replace("GridLayout {", "GridLayout { id: grid", 1)
        grid = grid.replace("Repeater {", "Repeater { id: tiles", 1)
        grid = re.sub(r"id:\s+button\b", "id: button; property var object: modelData", grid)
        grid = grid.replace("ScreenTools.", "metrics.").replace("QGCLabel {", "Text {")
        grid = grid.replace("QGCMouseArea {", "MouseArea {")
        prefix = """
import QtQuick 2.15
import QtQuick.Layouts 1.15
import QtTest 1.2
Item {
    width: 330; height: 750
    property int _margin: 8
    property var qgcPal: ({button: "white", buttonHighlight: "gray", buttonHighlightText: "white", buttonText: "black"})
    property var createSection: ({checked: true})
    property var _planMasterController: ({dirty: false, planCreators:
        ["Blank", "Survey", "CorridorScan", "StructureScan"].map(function(s) {
            return {name: s, imageResource: "IMAGES/" + s + "PlanCreator.png"}
        })})
    QtObject { id: metrics; property real defaultFontPixelHeight: 18 }
    QtObject { id: toolStrip; property real maxHeight: 360 }
    ColumnLayout {
        id: columnHolder
        property bool compact: toolStrip.maxHeight < metrics.defaultFontPixelHeight * 24
        property bool textOnly: toolStrip.maxHeight < metrics.defaultFontPixelHeight * 18
        spacing: compact ? _margin / 2 : _margin
"""
        checks = """
        Item { id: storage; implicitHeight: 26; implicitWidth: 180 }
    }
    TestCase {
        name: "PlanTemplates"
        when: windowShown
        function test_grid() {
            compare(tiles.count, 4)
            for (const h of [360, 655, 290, 500, 710]) {
                toolStrip.maxHeight = h
                wait(50)
                const cell = tiles.itemAt(0)
                console.log(h, cell.height, cell.children[1].y + cell.children[1].height, grid.height)
                for (let i = 0; i < 4; ++i) {
                    const tile = tiles.itemAt(i)
                    const caption = tile.children[1]
                    verify(caption.y + caption.height <= tile.height + 1, "Caption outside template")
                    if (i < 2) verify(tile.y + tile.height <= tiles.itemAt(i + 2).y)
                    verify(grid.y + tile.y + tile.height <= storage.y)
                }
            }
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as d:
            test = Path(d) / "tst_templates.qml"
            test.write_text(prefix.replace("IMAGES", (folder / "MissionManager").as_uri()) + grid + checks)
            subprocess.run(["qmltestrunner", "-input", test], check=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))


if __name__ == "__main__":
    unittest.main()
