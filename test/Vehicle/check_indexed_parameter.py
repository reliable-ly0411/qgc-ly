"""Qt 5 offline regression for the JSON lookup branch of CompInfoParam::factMetaDataForName."""
import os
from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[2] / "src/Vehicle/CompInfoParam.cc").read_text()
start = source.index("    if (!factMetaData) {", source.index("FactMetaData* CompInfoParam::factMetaDataForName"))
lookup = source[start:source.index("\n}", start)]

# Use the production exact lookup, indexed expansion, generic fallback and cache.
# A data-only fixture stands in for metadata loaded from JSON, without a vehicle.
fixture = r"""
#include <QtCore>
static_assert(QT_VERSION_MAJOR == 5);
constexpr int MAV_COMP_ID_AUTOPILOT1 = 1;
struct FactMetaData : QObject {
    FactMetaData(int t, QObject* p) : QObject(p), type(t) {}
    FactMetaData(const FactMetaData& m, QObject* p) : QObject(p), type(m.type), shortText(m.shortText), longText(m.longText) {}
    int type;
    QString name, shortText, longText, group, category;
    QString shortDescription() const { return shortText; }
    QString longDescription() const { return longText; }
    void setName(QString s) { name = s; }
    void setShortDescription(QString s) { shortText = s; }
    void setLongDescription(QString s) { longText = s; }
    void setGroup(QString s) { group = s; }
    void setCategory(QString s) { category = s; }
};
struct Fixture : QObject {
    using RegexFactMetaDataPair_t = QPair<QString, FactMetaData*>;
    QList<RegexFactMetaDataPair_t> _indexedNameMetaDataList;
    QMap<QString, FactMetaData*> _nameToMetaDataMap;
    const char* _indexedNameTag = "{n}";
    int compId = MAV_COMP_ID_AUTOPILOT1;
    FactMetaData* get(const QString& name, int type = 9) {
        FactMetaData* factMetaData = nullptr;
""" + lookup + r"""
    }
};
int main() {
    Fixture f;
    FactMetaData item(1, &f), single(2, &f), exact(3, &f);
    item.shortText = "Short {n}";
    item.longText = "Long {n} / {n}";
    single.shortText = "Bank {n}";
    f._indexedNameMetaDataList = {
        {"EXAMPLE_{n}", &item}, {"BANK.{n}_X", &single}, {"A+[B]({n})$", &item},
        {"EXAMPLE_0{n}", &single}, {"PAIR{n}_{n}", &item}
    };
    f._nameToMetaDataMap.insert("EXAMPLE_17", &exact);
    int failures = 0;
    auto check = [&](bool ok, QString what) { if (!ok) { ++failures; qWarning() << what; } };
    check(f.get("EXAMPLE_17") == &exact, "exact name first");
    auto* a = f.get("EXAMPLE_007");
    check(a->name == "EXAMPLE_007" && a->type == 1 && a->shortText == "Short 007", "first matching template");
    check(a->longText == "Long 007 / 007", "independent long description");
    check(f.get("EXAMPLE_007") == a && f.get("EXAMPLE_18")->shortText == "Short 18", "cache and template reuse");
    auto* b = f.get("BANK.23_X");
    check(b->shortText == "Bank 23" && b->longText.isEmpty(), "empty long description");
    check(f.get("A+[B](42)$")->shortText == "Short 42", "literal regex punctuation");
    for (QString key : {"PRE_EXAMPLE_17", "EXAMPLE_17_EXT", "EXAMPLE_17\n", "EXAMPLE_", "EXAMPLE_-1",
                        "BANKx23_X", "PAIR1_2"}) {
        auto* u = f.get(key);
        check(u->type == 9 && u->name.isEmpty() && u->shortText.isEmpty() && u->longText.isEmpty()
              && u->category.isEmpty() && u == f.get(key), key);
    }
    f.compId = 42;
    auto* other = f.get("UNKNOWN_ITEM");
    check(other->group == "UNKNOWN" && other->category == "Component 42", "other component fallback");
    qInfo() << qVersion() << "failures:" << failures;
    return failures != 0;
}
"""


def main():
    if "QT5_INCLUDE_DIR" in os.environ:
        inc = Path(os.environ["QT5_INCLUDE_DIR"])
        flags = [f"-I{inc}", f"-I{inc}/QtCore", "-L" + os.environ["QT5_LIB_DIR"], "-lQt5Core"]
    else:
        flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "Qt5Core"], text=True).split()
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([os.getenv("CXX", "g++"), "-std=c++17", "-fPIC", "-x", "c++", "-", *flags,
                        "-o", "probe"], input=fixture, text=True, cwd=out, check=True)
        subprocess.run(["./probe"], cwd=out, check=True)


if __name__ == "__main__":
    main()
