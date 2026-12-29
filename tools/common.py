"""Shared configuration, paths and rendering helpers."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
# Also support running 'python tools/build.py' without activating the project venv.
if sys.prefix == sys.base_prefix:
    local = ROOT / ".venv"
    packages = local / ("Lib" if sys.platform == "win32" else
                        f"lib/python{sys.version_info.major}.{sys.version_info.minor}") / "site-packages"
    if packages.is_dir():
        sys.path.insert(0, str(packages))

from jinja2 import Environment, FileSystemLoader, StrictUndefined

TEMPLATES = Environment(
    loader=FileSystemLoader(ROOT / "templates"),
    autoescape=True, undefined=StrictUndefined, keep_trailing_newline=True,
    trim_blocks=True, lstrip_blocks=True,
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def script(name, payload):
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return f"window.{name} = {data};\n"


def featured(site, data):
    trips = {t["id"]: t for t in data["trips"]}
    photos = []
    for pick in site["picks"]:
        images = {p["key"]: p for p in trips[pick["id"]]["photos"]}
        photos.append(dict(pick, image=images[pick["photo"]]))
    return photos
