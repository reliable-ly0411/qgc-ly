import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class AppDirLinksTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "AppDir"
        self.root.mkdir()
        self.qt = self.base / "Qt SDK"
        self.qt.mkdir()

    def check(self, *args):
        return subprocess.run(
            [sys.executable, Path(__file__).with_name("appdir_links.py"), self.root, *args],
            capture_output=True, text=True)

    def test_repair_from_sdk_preserves_relative_links(self):
        for name in ("plugins/platforms/libqxcb.so", "qml/QtMultimedia/qmldir"):
            source = self.qt / name
            source.parent.mkdir(parents=True)
            source.write_text(name)
            link = self.root / "usr" / name
            link.parent.mkdir(parents=True)
            link.symlink_to("/missing/build/qt/" + name)
        alias = self.root / "alias"
        alias.symlink_to("usr")
        result = self.check("--qt-prefix", self.qt)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(alias.is_symlink())
        self.assertEqual(self.check().returncode, 0)
        self.assertEqual((alias / "plugins/platforms/libqxcb.so").read_text(),
                         "plugins/platforms/libqxcb.so")
        self.assertEqual((alias / "qml/QtMultimedia/qmldir").read_text(), "qml/QtMultimedia/qmldir")

    def test_reject_invalid_links_anywhere(self):
        for target in (self.qt, "../Qt SDK", "missing", "loop"):
            with self.subTest(target=target):
                link = self.root / "loop"
                link.symlink_to(target)
                self.assertNotEqual(self.check().returncode, 0)
                link.unlink()

    def test_no_copy_outside_sdk(self):
        link = self.root / "usr/plugins/host"
        link.parent.mkdir(parents=True)
        host = self.base / "host"
        host.write_text("untouched")
        link.symlink_to(host)
        (self.qt / "plugins").mkdir()
        (self.qt / "plugins/host").symlink_to(host)
        self.assertNotEqual(self.check("--qt-prefix", self.qt).returncode, 0)
        self.assertTrue(link.is_symlink())
        self.assertEqual(host.read_text(), "untouched")

    def test_cmake_stops_before_appimagetool(self):
        for tool in ("linuxdeploy", "appimagetool"):
            stub = self.base / (tool + "-x86_64.AppImage")
            stub.write_text("#!/bin/sh\ntouch " + tool + "\n")
            stub.chmod(0o755)
        script = Path(__file__).resolve().parents[2] / "cmake/CreateAppImage.cmake"
        env = dict(os.environ, QGC_APPDIR_QT_PREFIX=str(self.qt), QGC_QT6_FOLDERLISTMODEL_LIBRARY="")
        link = self.root / "broken"
        link.symlink_to("missing")
        for expected in (False, True):
            result = subprocess.run(["cmake", "-P", script], cwd=self.base, env=env,
                                    capture_output=True, text=True)
            self.assertTrue((self.base / "linuxdeploy").exists())
            self.assertEqual(result.returncode == 0, expected, result.stderr)
            self.assertEqual((self.base / "appimagetool").exists(), expected)
            if not expected:
                self.assertIn("broken", result.stderr)
                link.unlink()


if __name__ == "__main__":
    unittest.main()
