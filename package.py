"""Reproducible, code-only distribution for manual installation."""

import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

root = Path(__file__).resolve().parent
component = root / "custom_components" / "intuis_energy"
files = [
    "__init__.py",
    "api.py",
    "brand/icon.png",
    "brand/icon@2x.png",
    "config_flow.py",
    "const.py",
    "coordinator.py",
    "manifest.json",
    "model.py",
    "sensor.py",
    "statistics.py",
    "strings.json",
    "translations/en.json",
    "translations/fr.json",
]
manifest = json.loads((component / "manifest.json").read_text())
version = manifest["version"]
out = root / f"intuis-energy-{version}.zip"
with ZipFile(out, "w") as archive:
    for name in sorted(files):
        raw = (component / name).read_bytes()
        if name.endswith(".json"):
            json.loads(raw)
        elif name.endswith(".py"):
            compile(raw, name, "exec")
        entry = ZipInfo(f"custom_components/intuis_energy/{name}")
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, raw, compress_type=ZIP_DEFLATED)

with ZipFile(out) as archive:
    assert archive.testzip() is None
print(out.name, sha256(out.read_bytes()).hexdigest())
