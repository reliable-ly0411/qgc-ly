#!/usr/bin/env python3
"""Check Xiaoxiao assets offline in a QGC 4.4 or 5.0 source tree.

Run python3 tools/check_voice_assets.py [source-root]. No playback or downloads.
By default, report unavailable external recordings. Supply --source-wav-dir DIR
for each source folder to require all recordings. This checks file consistency
only, not speaker identity, service provenance or licensing.
"""

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import unicodedata
import wave
import xml.etree.ElementTree as ET


def digest(data):
    return hashlib.sha256(data).hexdigest()


def text_hash(text):
    return digest(unicodedata.normalize("NFC", text.strip()).encode("utf-8"))


def frames(value):
    if type(value) is not int or value < 0:
        raise ValueError(f"invalid frame count {value!r}")
    return value


def read_wav(data):
    with wave.open(io.BytesIO(data)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (24000, 1, 2):
            raise ValueError("expected 24 kHz mono 16-bit WAV")
        samples = w.readframes(w.getnframes())
        if len(samples) != 2 * w.getnframes():
            raise ValueError("truncated WAV")
        return samples


def external_wav(dirs, name, expected):
    # Only probe the exact text hash in each directory, never a manifest path.
    for directory in dirs:
        path = directory / name
        if path.is_symlink():
            raise ValueError(f"unexpected source symlink: {name}")
        if path.is_file():
            data = path.read_bytes()
            if digest(data) != expected:
                raise ValueError(f"wrong external WAV SHA-256: {name}")
            return read_wav(data)
    raise FileNotFoundError(f"missing external WAV: {name}")


def check_slice(item, pcm, wavs, by_hash, manifest, source_dirs):
    """Return False only for source recordings absent by design."""
    external = manifest == "manifest.json" or (
        manifest == "numbered-manifest.json" and item.get("source_kind") == "new Microsoft Xiaoxiao WAV"
    )
    if "reconstruction" in item:
        spec = item["reconstruction"]
        name = spec["wav_file"]
        expected = spec["wav_sha256"]
        start = frames(spec["start_frame"])
        count = frames(spec["frames"])
        silence = frames(spec["leading_silence_frames"])
    else:
        expected = item["source_wav_sha256"]
        if not re.fullmatch("[0-9a-f]{64}", expected):
            raise ValueError("invalid source_wav_sha256")
        name = item.get("source_wav", by_hash.get(expected))
        start = frames(item["trimmed_head_frames"])
        silence = 0

    if external:
        name = text_hash(item["text"]) + ".wav"
        if item.get("source_wav", name) != name:
            raise ValueError(f"expected source_wav {name}")
        if not source_dirs:
            return False
        raw = external_wav(source_dirs, name, expected)
    elif name in wavs and by_hash.get(expected) == name:
        raw = wavs[name]
    else:
        raise ValueError(f"missing source or wrong WAV SHA-256: {name}")
    if "reconstruction" not in item:
        count = len(raw) // 2 - start - frames(item["trimmed_tail_frames"])
    if count <= 0 or start + count > len(raw) // 2 or (silence + count) * 2 != len(pcm):
        raise ValueError(f"invalid slice bounds or length: {name}")
    if any(pcm[:2 * silence]) or pcm[2 * silence:] != raw[2 * start:2 * (start + count)]:
        raise ValueError(f"PCM differs from silence + WAV slice: {name}")
    return True


def audit(base, source_dirs=()):
    root = base / "xiaoxiao"
    errors = []
    audio = {p.relative_to(root).as_posix(): p.read_bytes()
             for p in sorted(root.rglob("*")) if p.suffix.lower() in (".wav", ".pcm")}
    if not audio:
        raise ValueError("no Xiaoxiao audio found")
    wavs = {}
    for name, data in audio.items():
        if name.endswith(".wav"):
            try:
                wavs[name] = read_wav(data)
            except (EOFError, wave.Error, ValueError) as exc:
                errors.append(f"{name}: invalid WAV: {exc}")
    by_hash = {digest(audio[n]): n for n in wavs}
    listed = Counter()
    aliases = {}
    verified = external = 0
    for path in sorted(root.rglob("*manifest.json")):
        label = path.relative_to(root).as_posix()
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(doc, dict) or not isinstance(doc.get("items"), list):
                raise ValueError("expected an items array")
        except ValueError as exc:
            raise ValueError(f"{label}: {exc}") from exc
        totals = Counter()
        for index, item in enumerate(doc["items"]):
            where = f"{label} items[{index}]"
            try:
                name = (path.parent / item["file"]).relative_to(root).as_posix()
                where += f" {name}"
                listed[name] += 1
                data = audio[name]
                totals["total_bytes"] += len(data)
                if path.name == "numbered-manifest.json":
                    field = {"new Microsoft Xiaoxiao WAV": "new_recording_bytes",
                             "existing QGC Xiaoxiao announcement": "reused_recording_bytes"}
                    totals[field[item["source_kind"]]] += len(data)
                text = item["text"]
                ext = Path(name).suffix
                if Path(name).stem != text_hash(text):
                    errors.append(f"{where}: filename does not match text hash")
                # Vehicle::_say lowercases full mode announcements, not PCM parts.
                if ext == ".wav" and text in ("电传 A 飞行模式", "电传 B 飞行模式"):
                    aliases[name] = text_hash(text.lower()) + ext
                for key, actual in (("bytes", len(data)), (ext[1:] + "_sha256", digest(data))):
                    if item.get(key) != actual:
                        errors.append(f"{where}: {key} expected {item.get(key)}, actual {actual}")
                if ext == ".pcm":
                    if len(data) % 2 or item.get("frames", len(data) // 2) != len(data) // 2:
                        errors.append(f"{where}: bad PCM frame count")
                    if check_slice(item, data, wavs, by_hash, path.name, source_dirs):
                        verified += 1
                    else:
                        external += 1
            except FileNotFoundError as exc:
                external += 1
                errors.append(f"{where}: {exc}")
            except (KeyError, ValueError, TypeError, AttributeError, OSError, EOFError, wave.Error) as exc:
                errors.append(f"{where}: invalid entry or missing file: {exc}")
        required = set()
        if label in ("parts/manifest.json", "parts/mode-manifest.json",
                     "parts/numbered-manifest.json", "parts/supplemental-manifest.json"):
            required.add("total_bytes")
        if path.name == "numbered-manifest.json":
            required.update(("new_recording_bytes", "reused_recording_bytes"))
        for field in ("total_bytes", "new_recording_bytes", "reused_recording_bytes"):
            if (field in doc or field in required) and doc.get(field) != totals[field]:
                errors.append(f"{label}: {field} expected {doc.get(field)}, actual {totals[field]}")

    resources = Counter()
    seen = set()
    qrc = ET.parse(base / "XiaoxiaoAudio.qrc")
    for group in qrc.findall("qresource"):
        for entry in group.findall("file"):
            source = entry.text or ""
            name = source.partition("xiaoxiao/")[2]
            uri = group.attrib.get("prefix", "") + "/" + entry.get("alias", source)
            expected = "/Speech/zh-CN-XiaoxiaoNeural/" + aliases.get(name, name)
            if source != "xiaoxiao/" + name or name not in audio:
                errors.append(f"QRC: unknown source {source}")
            if uri != expected or uri in seen:
                errors.append(f"QRC: wrong or duplicate alias {uri} for {source}, expected {expected}")
            seen.add(uri)
            resources[name] += 1
    for name in audio:
        for label, counts in (("manifest", listed), ("QRC", resources)):
            if counts[name] != 1:
                errors.append(f"{name}: {label} entries {counts[name]}, expected 1")
    for error in errors:
        print(error, file=sys.stderr)
    print(f"{len(audio)} audio files, {len(wavs)} WAV, {verified} verified PCM slices, "
          f"{external} PCM sources unavailable for verification, {len(errors)} errors")
    return int(bool(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--source-wav-dir", type=Path, action="append", default=[], metavar="DIR",
                        help="require external source WAVs in these directories (repeatable, non-recursive)")
    args = parser.parse_args()
    for directory in args.source_wav_dir:
        if not directory.is_dir():
            parser.error(f"not a source WAV directory: {directory}")
    candidates = [args.root / "src" / sub for sub in ("Audio", "Utilities/Audio")]
    bases = [p for p in candidates if (p / "xiaoxiao").is_dir()]
    if len(bases) != 1:
        parser.error("expected one src/{Audio,Utilities/Audio}/xiaoxiao directory")
    try:
        sys.exit(audit(bases[0], args.source_wav_dir))
    except (OSError, ET.ParseError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(f"Invalid voice asset metadata: {exc}")
