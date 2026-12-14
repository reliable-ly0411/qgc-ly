"""Qt 5.15 offline test. Compile the real player against a silent QObject double."""
import os
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src/Audio"


def query(name):
    return subprocess.check_output(["qmake", "-query", name], text=True).strip()


def main(tmp):
    if not query("QT_VERSION").startswith("5.15."):
        raise RuntimeError("Use Qt 5.15 qmake")
    include = Path(query("QT_INSTALL_HEADERS"))
    cxx = [os.environ.get("CXX", "c++"), "-std=c++17", "-fPIC", f"-I{SRC}",
           f"-I{include}", f"-I{include}/QtCore"]
    # Check the real Qt 5 API without constructing a multimedia backend.
    subprocess.run([*cxx, f"-I{include}/QtMultimedia", "-fsyntax-only", "-xc++", "-"],
                   input='#include "XiaoxiaoAudio.h"\n', text=True, check=True)
    effect = tmp / "QSoundEffect"
    effect.write_text("""
#pragma once
#include <QObject>
#include <QUrl>
class QSoundEffect : public QObject {
    Q_OBJECT
public:
    enum Status { Null, Loading, Ready, Error };
    inline static QSoundEffect *last = nullptr;
    inline static int starts = 0;
    QSoundEffect() { last = this; }
    QUrl source() const { return url; }
    void setSource(const QUrl &s) {
        if (url == s) return;
        url = s;
        statusValue = s.isEmpty() ? Null : Loading;
    }
    Status status() const { return statusValue; }
    void update(Status s) { statusValue = s; emit statusChanged(); }
    void play() { ++starts; playing = canPlay; emit playingChanged(); }
    void stop() { playing = false; emit playingChanged(); }
    bool isPlaying() const { return playing; }
    bool canPlay = true;
private:
    bool playing = false;
    QUrl url;
    Status statusValue = Null;
signals:
    void statusChanged();
    void playingChanged();
};
""")
    moc = tmp / "effect.cpp"
    subprocess.run([Path(query("QT_INSTALL_BINS")) / "moc", effect, "-o", moc], check=True)
    subprocess.run([*cxx, f"-I{tmp}", HERE / "clip_loading.cpp", moc,
                    "-L" + query("QT_INSTALL_LIBS"), "-lQt5Core", "-o", tmp / "check"], check=True)
    subprocess.run([tmp / "check"], cwd=tmp, check=True, timeout=12)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(Path(directory))
