"""Qt 5.15 offline map label regression. Does not load QtLocation or a tile cache."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class OfflineMapLabels(unittest.TestCase):
    def test_labels(self):
        page = (ROOT / "src/QtLocationPlugin/QMLControl/OfflineMap.qml").read_text()
        helpers = page[page.index("readonly property bool _enhancedChinese:"):page.index("QGCPalette {")]
        start = page.index("property bool edited:", page.index("id:             setName"))
        field = page[start:page.index("anchors.left:", start)]
        self.assertIn("mapType = textAt(index)", page)
        self.assertIn("findName(setName.text)", page)
        self.assertIn("startDownload(setName.text, mapType)", page)
        qml = """
import QtQml 2.12
QtObject {
    id: manager
    property var _appSettings: manager
    property QtObject qLocaleLanguage: QtObject { property int rawValue: 10000 }
    property string text
    property var names: ["瓦片集 001", "瓦片集 002", "Tile Set 001"]
    function findName(name) { return names.indexOf(name) >= 0 }
    function getUniqueName() { return "Tile Set 002" }
    HELPERS
    FIELD
    function check() {
        refreshSuggestion()
        if (text !== "瓦片集 003" || tileSetLabel({defaultSet:true,name:"Default Tile Set"}) !== "默认瓦片集") return false
        if (tileSetLabel({defaultSet:false,name:"Default Tile Set"}) !== "Default Tile Set") return false
        if (mapTypeLabel("Bing Satellite") !== "Bing 卫星地图" || mapTypeLabel("Bing Hybrid") !== "Bing 混合地图") return false
        if (mapTypeLabel("CustomURL Satellite") !== "CustomURL Satellite" || mapTypeLabel("Other") !== "Other") return false
        qLocaleLanguage.rawValue = 31
        if (text !== "Tile Set 002" || mapTypeLabel("Bing Satellite") !== "Bing Satellite") return false
        text = "My tiles"
        qLocaleLanguage.rawValue = 10000
        refreshSuggestion()
        return text === "My tiles"
    }
}
""".replace("HELPERS", helpers).replace("FIELD", field.replace("QGroundControl.mapEngineManager", "manager"))
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            env = dict(os.environ, HOME=directory, XDG_CACHE_HOME=directory)
            (tmp / "OfflineMap.qml").write_text(qml)
            (tmp / "probe.cpp").write_text("""
#include <QQmlApplicationEngine>
#include <QCoreApplication>
#include <QTranslator>
int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    QTranslator catalog;
    if (!catalog.load("zh.qm")) return 1;
    app.installTranslator(&catalog);
    QQmlApplicationEngine engine(QStringLiteral("OfflineMap.qml"));
    if (engine.rootObjects().isEmpty()) return 2;
    QVariant ok;
    QMetaObject::invokeMethod(engine.rootObjects().first(), "check", Q_RETURN_ARG(QVariant, ok));
    return ok.toBool() ? 0 : 3;
}
""")
            def query(key):
                return subprocess.check_output(["qmake", "-query", key], text=True, env=env).strip()

            self.assertTrue(query("QT_VERSION").startswith("5.15."))
            include = Path(query("QT_INSTALL_HEADERS"))
            subprocess.run(["lrelease", "-nounfinished", ROOT / "translations/qgc_source_enhanced_zh_CN.ts",
                            "-qm", "zh.qm"], cwd=tmp, env=env, check=True)
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", f"-I{include}",
                            f"-I{include}/QtCore", f"-I{include}/QtQml", "probe.cpp",
                            "-L" + query("QT_INSTALL_LIBS"), "-lQt5Qml", "-lQt5Core", "-o", "probe"],
                           cwd=tmp, env=env, check=True)
            subprocess.run([tmp / "probe"], cwd=tmp, env=env, check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
