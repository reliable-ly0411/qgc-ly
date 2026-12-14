"""Check an AppDir or extracted AppImage. Supply --qt-prefix to repair Qt links first."""

import argparse
import os
from pathlib import Path
import shutil
import tempfile


def links(directory):
    # Include directory links without following them. Propagate traversal errors.
    with os.scandir(directory) as entries:
        for entry in entries:
            if entry.is_symlink():
                yield Path(entry.path)
            elif entry.is_dir(follow_symlinks=False):
                yield from links(entry.path)


def repair_qt_links(root, prefix):
    # Never use an absolute target from the package as the copy source.
    prefix = prefix.resolve(strict=True)
    for link in links(root):
        relative = link.relative_to(root)
        if relative.parts[:2] not in (("usr", "plugins"), ("usr", "qml")):
            continue
        if not link.readlink().is_absolute():
            continue
        source = (prefix / relative.relative_to("usr")).resolve(strict=True)
        if not source.is_relative_to(prefix) or not source.is_file():
            raise ValueError(f"Invalid Qt SDK file for {relative}: {source}")
        # Replace the link itself, without writing through it into the SDK.
        with tempfile.TemporaryDirectory(dir=link.parent) as directory:
            staged = Path(directory) / link.name
            shutil.copy2(source, staged)
            staged.replace(link)
        print(f"Staged {relative}")


def check_links(root):
    errors = []
    for link in links(root):
        target = link.readlink()
        try:
            if target.is_absolute():
                raise ValueError("absolute target")
            if not link.resolve(strict=True).is_relative_to(root):
                raise ValueError("target outside AppDir")
        except (OSError, RuntimeError, ValueError) as error:
            errors.append(f"{link.relative_to(root)} -> {target}: {error}")
    if errors:
        raise ValueError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("appdir", type=Path)
    parser.add_argument("--qt-prefix", type=Path, help="matching Qt SDK with plugins/ and qml/")
    args = parser.parse_args()
    try:
        root = args.appdir.resolve(strict=True)
        if args.qt_prefix:
            repair_qt_links(root, args.qt_prefix)
        check_links(root)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"AppDir link validation failed: {error}\n")


if __name__ == "__main__":
    main()
