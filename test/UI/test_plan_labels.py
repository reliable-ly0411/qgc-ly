"""Exercise the planning QML with Qt 5.15, without a window or vehicle."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "src/PlanView"


def function(source, name):
    start = source.index("    function " + name + "(")
    return source[start:source.index("\n    }", start) + 6]


class PlanLabelsTest(unittest.TestCase):
    def test_duration_and_pattern_keys(self):
        toolbar = (PLAN / "PlanToolBarIndicators.qml").read_text()
        plan = (PLAN / "PlanView.qml").read_text()
        panel = plan.split("id: patternDropPanel", 1)[1].split("} // Column", 1)[0]
        button = re.search(r"QGCButton\s*\{\s*text:\s*(.+)", panel)[1]
        self.assertIn("insertComplexItemAfterCurrent(modelData)", panel)
        self.assertIn("insertComplexItemAfterCurrent(_missionController.complexMissionItemNames[0])", plan)
        self.assertIn("_root.patternLabel(_missionController.complexMissionItemNames[0])", plan)

        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            (tmp / "PlanToolBarIndicators.qml").write_text(
                "import QtQml 2.12\nQtObject {\n property real _missionTime: 0\n"
                " property real _azimuth: 0\n property real _heading: NaN\n"
                + re.search(r"property string _headingText:.*", toolbar)[0] + "\n"
                + function(toolbar, "getMissionTime") + "\n}")
            (tmp / "PlanView.qml").write_text("""
import QtQml 2.12
QtObject {
    id: _root
    property var _appSettings: ({qLocaleLanguage: {rawValue: language}})
    property var _missionController: ({surveyComplexItemName:"Survey",
        corridorScanComplexItemName:"Corridor Scan", structureScanComplexItemName:"Structure Scan"})
    property var bar: PlanToolBarIndicators {}
    property var durations: []
    property var labels: []
    property var headings: []
    LABEL_FUNCTION
    Component.onCompleted: {
        headings.push(bar._headingText)
        bar._azimuth = NaN
        bar._heading = 42.6
        headings.push(bar._headingText)
        bar._azimuth = 5
        bar._heading = 360
        headings.push(bar._headingText)
        for (let t of [0, -1, NaN, Infinity, 1, 59.9, 60, 86399, 86400, 2678400, 2764800, 5184003, 8643661]) {
            bar._missionTime = t
            durations.push(bar.getMissionTime())
        }
        for (let modelData of ["Survey", "Corridor Scan", "Structure Scan", "Custom"]) {
            labels.push(BUTTON)
        }
    }
}
""".replace("LABEL_FUNCTION", function(plan, "patternLabel")).replace("BUTTON", button))
            (tmp / "check.cpp").write_text(r"""
#include <QtCore>
#include <QtQml>
int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    QTranslator translator;
    if (argc == 3) {
        if (!translator.load(argv[2])) return 1;
        app.installTranslator(&translator);
    }
    QQmlEngine engine;
    engine.rootContext()->setContextProperty("language", QByteArray(argv[1]).toInt());
    QQmlComponent component(&engine, QUrl::fromLocalFile(QDir::current().absoluteFilePath("PlanView.qml")));
    if (!component.isReady()) qFatal("%s", qPrintable(component.errorString()));
    QScopedPointer<QObject> obj(component.create());
    QTextStream out(stdout);
    out.setCodec("UTF-8");
    for (auto key : {"durations", "labels", "headings"}) {
        for (auto value : obj->property(key).value<QJSValue>().toVariant().toList())
            out << value.toString() << "\n";
    }
}
""")
            def query(name):
                return subprocess.check_output(["qmake", "-query", name], text=True).strip()

            self.assertTrue(query("QT_VERSION").startswith("5.15."))
            include = Path(query("QT_INSTALL_HEADERS"))
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-fPIC", f"-I{include}",
                            f"-I{include}/QtCore", f"-I{include}/QtQml", "check.cpp",
                            "-L" + query("QT_INSTALL_LIBS"), "-lQt5Qml", "-lQt5Core", "-o", "check"],
                           cwd=tmp, check=True)
            for language, catalog in [(10000, "enhanced_zh_CN"), (58, "zh_CN"), (75, None)]:
                args = [tmp / "check", str(language)]
                if catalog:
                    qm = tmp / (catalog + ".qm")
                    subprocess.run(["lrelease", "-silent", ROOT / f"translations/qgc_source_{catalog}.ts",
                                    "-qm", qm], check=True)
                    args.append(qm)
                day = "天" if language == 10000 else "days"
                labels = ["勘测", "走廊扫描", "建筑扫描"] if language == 10000 else ["Survey", "Corridor Scan", "Structure Scan"]
                expected = ["00:00:00"] * 4 + ["00:00:01", "00:00:59", "00:01:00", "23:59:59",
                            f"01 {day} 00:00:00", f"31 {day} 00:00:00", f"32 {day} 00:00:00",
                            f"60 {day} 00:00:03", f"100 {day} 01:01:01"] + labels + ["Custom", "-.-", "43", "0"]
                result = subprocess.run(args, cwd=tmp, check=True, capture_output=True, text=True)
                self.assertEqual(result.stdout.splitlines(), expected)


if __name__ == "__main__":
    unittest.main()
