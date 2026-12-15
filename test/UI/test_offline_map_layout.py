"""Qt 5.15 offscreen offline map controls. No QtLocation, cache or downloads."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


def query(key):
    return subprocess.check_output(["qmake", "-query", key], text=True).strip()


class OfflineMapLayout(unittest.TestCase):
    def test_layout(self):
        self.assertTrue(query("QT_VERSION").startswith("5.15."))
        page = (ROOT / "src/QtLocationPlugin/QMLControl/OfflineMap.qml").read_text()
        info = page[page.index("//-- Show Set Info"):page.index("// Rectangle - infoView")]
        combo = page[page.index("QGCComboBox {", page.index('qsTr("Map type:")')):]
        helpers = page[page.index("readonly property bool _enhancedChinese:"):page.index("QGCPalette {")]
        qml = QML.replace("INFO", info).replace("COMBO", combo[:combo.index("QGCCheckBox {")])
        zoom = page[page.index("GridLayout {", page.index("zoomColumn")):page.index("} // Column - Zoom info")]
        qml = qml.replace("ZOOM", zoom)
        qml = qml.replace("HELPERS", helpers).replace("QGroundControl.", "stub.")
        qml = qml.replace("QGCButton {", "Button {").replace("QGCTextField {", "TextField {")
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            (tmp / "OfflineMap.qml").write_text(qml.replace("ScreenTools.", "metrics."))
            for name in ("OfflineMapButton.qml", "QGCLabel.qml", "QGCComboBox.qml"):
                s = (ROOT / "src/QmlControls" / name).read_text()
                s = re.sub(r"(?m)^import QGroundControl.*$", "", s)
                s = s.replace("ScreenTools.", "metrics.").replace("QGCPalette.Light", "0")
                s = re.sub(r"QGCPalette \{[^}]*\}", "qgcPal" if name == "QGCComboBox.qml" else "", s)
                s = re.sub(r'source:\s+"/[^"]+"', 'source: ""', s)
                s = s.replace("QGCColoredImage {", "Image { property color color")
                (tmp / name).write_text(s)
            (tmp / "main.cpp").write_text(CPP)
            inc = Path(query("QT_INSTALL_HEADERS"))
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", f"-I{inc}",
                            f"-I{inc}/QtCore", f"-I{inc}/QtGui", f"-I{inc}/QtQml", "main.cpp",
                            "-L" + query("QT_INSTALL_LIBS"), "-lQt5Qml", "-lQt5Gui", "-lQt5Core",
                            "-o", "probe"], cwd=tmp, check=True)
            subprocess.run(["lrelease", "-silent", "-nounfinished", ROOT / "translations/qgc_source_enhanced_zh_CN.ts",
                            "-qm", "zh.qm"], cwd=tmp, check=True)
            for lang in ("en", "zh"):
                for width in ("450", "320"):
                    result = subprocess.run([tmp / "probe", lang, width], cwd=tmp, timeout=6,
                                            env=dict(os.environ, HOME=directory, XDG_CACHE_HOME=directory,
                                                     QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software"))
                    with self.subTest(lang=lang, width=width):
                        self.assertEqual(result.returncode, 0)


CPP = """
#include <QGuiApplication>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QTranslator>
int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QTranslator catalog;
    if (QString(argv[1]) == "zh") {
        if (!catalog.load("zh.qm")) return 2;
        app.installTranslator(&catalog);
    }
    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty("rowWidth", atoi(argv[2]));
    engine.load(QStringLiteral("OfflineMap.qml"));
    return engine.rootObjects().isEmpty() ? 1 : app.exec();
}
"""

QML = """
import QtQuick 2.12
import QtQuick.Window 2.12
import QtQuick.Layouts 1.11
import QtQuick.Controls 2.4
Window {
    id: offlineMapView
    width: 944; height: 566; visible: true
    property var metrics: ({defaultFontPointSize:12, defaultFontPixelWidth:9, defaultFontPixelHeight:20,
        implicitComboBoxWidth:100, implicitComboBoxHeight:40, comboBoxPadding:6, isMobile:false, normalFontFamily:"Sans"})
    property var qgcPal: ({window:Qt.rgba(1,1,1,1), globalTheme:0, button:"white", buttonText:"black",
        buttonHighlight:"blue", buttonHighlightText:"white", text:"black"})
    property bool _defaultSet: false
    property bool _saveRealEstate: true
    property var _appSettings: ({qLocaleLanguage:{rawValue:10000}})
    property var stub: ({elevationProviderName:"Elevation", mapEngineManager:{mapList:[mapType],
        tileCountStr:"129,051,910,575",tileSizeStr:"43.9TB"}})
    property string mapType: "CustomURL " + "LongLayer".repeat(5)
    property var _currentSelection: ({
        name:"Local survey ".repeat(5), defaultSet:false, complete:false, downloading:false,
        mapTypeStr:mapType, minZoom:1, maxZoom:20, totalTileCount:4294967295,
        totalTileCountStr:"4,294,967,295", totalTilesSizeStr:"112,345.6TB",
        uniqueTileCount:1, uniqueTileCountStr:"3,123,456,789", uniqueTileSizeStr:"92,345.6TB",
        savedTileSize:1, savedTileCountStr:"2,123,456,789", savedTileSizeStr:"82,345.6TB",
        errorCount:1, errorCountStr:"1", downloadStatus:"82,345.6TB / 112,345.6TB"})
    HELPERS
    INFO
    OfflineMapButton {
        id: row
        width: rowWidth
        tileSet: _currentSelection
        text: tileSet.name
        size: tileSet.downloadStatus
        tiles: tileSet.totalTileCount
    }
    property real _adjustableFontPointSize: 12
    Item {
        id: zoomBox
        width: rowWidth === 320 ? Math.ceil(children[0].children[1].implicitWidth) + 4 : 380
        ZOOM
    }
    Item { y:250; width:234; COMBO }
    Component.onCompleted: infoView.visible = true
    Timer {
        interval: 150; running: true
        onTriggered: {
            let errors = []
            const grid = zoomBox.children[0]
            if (grid.children[1].text !== stub.mapEngineManager.tileCountStr) errors.push("wrong count")
            if (grid.columns !== (rowWidth === 320 ? 1 : 2)) errors.push("estimate columns")
            if (grid.children[1].lineCount !== 1 || grid.children[3].lineCount !== 1) errors.push("split estimate")
            if (grid.children[3].y + grid.children[3].height > grid.height + 1) errors.push("estimate overflow")
            const name = row.contentItem.children[0]
            const size = row.contentItem.children[1]
            const current = mapCombo.contentItem.text !== undefined ? mapCombo.contentItem : mapCombo.contentItem.children[0]
            if (!size.text.includes(_currentSelection.totalTileCountStr)) errors.push("missing count")
            if (name.truncated || name.paintedHeight > row.height || size.paintedHeight > row.height) errors.push("list overflow")
            if (mapCombo.currentText !== mapType || current.truncated || current.text !== mapType || current.paintedHeight > mapCombo.height) errors.push("selection clipped")
            for (let i = 0; i < tileInfoColumn.children.length; ++i) {
                const line = tileInfoColumn.children[i]
                if (!line.visible) continue
                if (line.paintedWidth !== undefined && line.paintedWidth > line.width + 1) errors.push("layer overflow")
                if (line.children.length !== 2 || line.children[1].paintedWidth === undefined) continue
                const value = line.children[1]
                if (line.children[0].paintedWidth > value.x + value.width - value.paintedWidth)
                    errors.push(line.children[0].text + " overlaps value")
                if (value.paintedWidth > value.width + 1) errors.push("detail value overflow")
            }
            if (infoView.x < 0 || infoView.y < 0) errors.push("panel outside window")
            const arrow = row.contentItem.children[5]
            if (arrow.mapToItem(row, arrow.width, 0).x > row.width + 1) errors.push("arrow outside row")
            console.log(row.width, size.text, name.lineCount, current.lineCount, infoView.width, infoView.height, errors)
            Qt.exit(errors.length)
        }
    }
}
"""

if __name__ == "__main__":
    unittest.main()
