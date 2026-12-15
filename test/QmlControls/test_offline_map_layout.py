"""Run with Qt 6 qmltestrunner on PATH. Exercise offline map controls with synthetic statistics only."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


class OfflineMapLayout(unittest.TestCase):
    def test_layout(self):
        controls = Path(__file__).resolve().parents[2] / "src/QmlControls"
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("QGCComboBox.qml", "QGCLabel.qml", "OfflineMapInfo.qml"):
                source = (controls / name).read_text(encoding="utf-8")
                source = re.sub(r"(?m)^import QGroundControl.*$", "", source)
                source = re.sub(r"QGCPalette \{[^}]*\}", "", source)
                source = source.replace("ScreenTools.", "metrics.").replace("QGCPalette.Light", "0")
                source = source.replace("QGCButton {", "Button {")
                source = source.replace("QGCColoredImage {", "Rectangle { property string source")
                (Path(tmp) / name).write_text(source, encoding="utf-8")
            test = Path(tmp) / "tst_map.qml"
            editor = (controls / "OfflineMapEditor.qml").read_text(encoding="utf-8")
            # Exercise only the dialog controls, without constructing a FlightMap or tile engine.
            info_id = editor.index("id: infoViewComponent")
            info = editor[editor.rindex("Component {", 0, info_id):editor.index("Component {", info_id)]
            fields = editor[editor.index('QGCLabel { text: qsTr("Name:") }'):
                            editor.index("QGCCheckBox {", editor.index("mapCombo"))]
            zoom = editor[editor.index("GridLayout {", editor.index("zoomColumn")):
                          editor.index("} // Column - Zoom info")]
            content = QML.replace("INFO", info).replace("FIELDS", fields).replace("ZOOM", zoom)
            content = content.replace("QGroundControl.elevationProviderName", "'Elevation'")
            content = content.replace("QGroundControl.mapEngineManager", "manager").replace("ScreenTools.", "metrics.")
            test.write_text(content.replace("QGCTextField {", "TextField {").replace("QGCButton {", "Button {"), encoding="utf-8")
            subprocess.run(["qmltestrunner", "-input", str(test)], check=True, timeout=30,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                                    QT_QUICK_CONTROLS_STYLE="Basic"))


QML = """
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtTest

Item {
    id: root
    width: 944
    height: 566
    property var metrics: ({defaultFontPixelWidth: 10, defaultFontPointSize: 12,
                            defaultFontPixelHeight: 20, mediumFontPointSize: 14, isTinyScreen: false,
                            normalFontFamily: "Sans", comboBoxPadding: 6, buttonBorderRadius: 2})
    property var qgcPal: ({globalTheme: 0, buttonHighlightText: "white", buttonText: "black",
                           buttonHighlight: "blue", button: "white", window: "white",
                           text: "black", buttonBorder: "black"})
    property var tileSet: ({name: "Local survey".repeat(6), defaultSet: false, complete: false,
        downloading: false, mapTypeStr: "Esri World Satellite", minZoom: 1, maxZoom: 20,
        totalTileCount: 4294967295, totalTileCountStr: "4,294,967,295", totalTilesSizeStr: "112,345.6TB",
        uniqueTileCount: 1, uniqueTileCountStr: "3,123,456,789", uniqueTileSizeStr: "92,345.6TB",
        savedTileCountStr: "2,123,456,789", savedTileSize: 1, savedTileSizeStr: "82,345.6TB",
        errorCount: 1, errorCountStr: "1", downloadStatus: "82,345.6TB / 112,345.6TB"})
    property bool _defaultSet: false
    property bool _saveRealEstate: true
    property int _adjustableFontPointSize: 12
    property string mapType: manager.mapList[0]
    property var _map: root
    function mapTypeLabel(s) { return s }
    property var _appSettings: ({qLocaleLanguage: manager})
    QtObject {
        id: manager
        property string tileCountStr: "129,051,910,575"
        property string tileSizeStr: "2,294.8TB"
        property var mapList: ["CustomURL " + "LongLayer".repeat(5)]
        property string suggestion: "Tile Set 001"
        function getUniqueName() { return suggestion }
        signal tileSetsChanged()
        signal rawValueChanged()
    }
    OfflineMapInfo { id: row; width: 470; tileSet: root.tileSet }
    INFO
    Column {
        y: 150; width: 260
        Column {
            anchors.left: parent.left
            anchors.right: parent.right
            FIELDS
        }
        Item { id: zoomBox; width: 240; height: 100; ZOOM }
    }
    TestCase {
        name: "OfflineMap"
        when: windowShown
        function test_estimates() {
            const grid = zoomBox.children[0]
            const narrow = Math.ceil(grid.children[1].implicitWidth) + metrics.defaultFontPixelWidth + 4
            for (const width of [narrow, 380, narrow]) {
                zoomBox.width = width
                tryCompare(grid, "columns", width === narrow ? 1 : 2)
                waitForRendering(grid)
                compare(grid.children[1].lineCount, 1)
                compare(grid.children[3].lineCount, 1)
                verify(grid.children[3].y + grid.children[3].height <= grid.height + 1)
            }
            compare(grid.children[1].text, manager.tileCountStr)
            compare(grid.children[3].text, manager.tileSizeStr)
            for (let field of grid.children) {
                verify(field.paintedWidth <= field.width + 1)
                verify(field.paintedHeight <= field.height + 1)
            }
        }
        function test_count() {
            verify(row.children[1].text.includes(tileSet.totalTileCountStr))
            verify(row.children[1].text.includes(tileSet.downloadStatus))
        }
        function test_list() {
            for (let label of [row.children[0], row.children[1]]) {
                verify(label.paintedWidth <= label.width + 1)
                verify(label.paintedHeight <= row.height + 1)
            }
        }
        function test_detail() {
            const view = infoViewComponent.createObject(root)
            waitForRendering(view)
            const col = view.children[0]
            let checked = 0
            for (let line of col.children) {
                if (!line.visible || line.children.length !== 2 || line.children[1].paintedWidth === undefined) continue
                ++checked
                verify(line.x >= -1 && line.x + line.width <= col.width + 1)
                for (let label of line.children) {
                    verify(label.paintedWidth <= label.width + 1, label.text)
                }
            }
            compare(checked, 5)
            verify(view.x >= 0 && view.y >= 0)
            view.destroy()
        }
        function test_mapType() {
            compare(mapCombo.currentText, mapType)
            verify(!mapCombo.contentItem.truncated)
            verify(mapCombo.contentItem.paintedHeight <= mapCombo.height)
        }
        function test_name() {
            compare(setName.text, manager.suggestion)
            manager.suggestion = "瓦片集 001"
            manager.rawValueChanged()
            tryCompare(setName, "text", manager.suggestion)
            manager.rawValueChanged()
            setName.text = "My map"
            setName.textEdited()
            manager.tileSetsChanged()
            wait(10)
            compare(setName.text, "My map")
        }
    }
}
"""

if __name__ == "__main__":
    unittest.main()
