"""Build Qt 5 AudioOutput with silent backend and settings doubles, using QtCore only."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1] / "src/Audio"


def query(name):
    return subprocess.check_output(["qmake", "-query", name], text=True).strip()


def main(tmp):
    if not query("QT_VERSION").startswith("5.15."):
        raise RuntimeError("Use Qt 5.15 qmake")
    # Keep the queue implementation intact. Expose its timer to shorten only test waits.
    header = (SRC / "AudioOutput.h").read_text().replace("private:", "public:")
    (tmp / "AudioOutput.h").write_text(header)
    shutil.copy(SRC / "AudioOutput.cc", tmp)
    shutil.copy(HERE / "speech_queue.cpp", tmp)
    for name in ("QAudioDeviceInfo", "QApplication", "QTextToSpeech", "QVoice", "QGCToolbox.h", "QGCApplication.h",
                 "Fact.h", "SettingsManager.h", "QGC.h", "XiaoxiaoAudio.h"):
        (tmp / name).touch()
    moc = Path(query("QT_INSTALL_BINS")) / "moc"
    for name in ("AudioOutput.h", "speech_queue.cpp"):
        subprocess.run([moc, name, "-o", name + ".moc"], cwd=tmp, check=True)
    include = Path(query("QT_INSTALL_HEADERS"))
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-fPIC", "-I.",
                    f"-I{include}", f"-I{include}/QtCore", "speech_queue.cpp",
                    "-L" + query("QT_INSTALL_LIBS"), "-lQt5Core", "-o", "check"], cwd=tmp, check=True)
    subprocess.run([tmp / "check"], cwd=tmp, timeout=8, check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(Path(directory))
