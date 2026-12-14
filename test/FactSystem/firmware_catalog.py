"""Use the same embedded firmware dictionaries in standalone Qt tests as in QGC."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "translations/firmware"


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Repeated source field in firmware translations")
    for source, zh in fields.items():
        if not source or not isinstance(zh, str) or not zh.strip() or zh != zh.strip():
            raise ValueError(f"Missing or untrimmed translation of {source!r}")
    return fields


def sources(qt, tmp):
    for file in (CATALOG / "zh_CN").glob("*.json"):
        json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    resource = Path(tmp) / "qrc_firmware.cpp"
    subprocess.run([qt / "libexec/rcc", CATALOG / "FirmwareTextZH.qrc", "-o", resource], check=True)
    return [ROOT / "src/FactSystem/FirmwareTextZH.cc", resource]
