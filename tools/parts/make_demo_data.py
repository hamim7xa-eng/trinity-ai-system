"""Generate synthetic MVP data: data/g14.demo.json, g15.demo.json, datasheets.demo.json.

Everything written here is FAKE. Records carry ``source_name`` starting with
``DEMO`` and the loader only serves them when ``TRINITY_DEMO_DATA=1``
(refused when ``TRINITY_ENV=production``). Deterministic: same output each run.
"""
from __future__ import annotations

import json
import random
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTS = ROOT / "src" / "engines" / "parts" / "parts.json"
FABS = ROOT / "src" / "engines" / "parts" / "fabs.json"
DATA = ROOT / "data"
SRC_NAME = "DEMO synthetic data (not a quote)"
SRC_URL = "https://example.com/demo"
TODAY = date.today().isoformat()

PRICE_RANGE = {  # INR, fake
    "mcu": (180, 2400), "passive": (1, 25), "sensor": (60, 900),
    "power": (25, 450), "connector": (8, 120), "radio": (150, 1500),
    "display": (120, 1800), "led": (2, 40), "driver": (40, 600),
    "actuator": (90, 1800), "memory": (35, 500),
}
VOLTS = {  # fake operating ranges
    "mcu": [3.0, 3.6], "sensor": [2.4, 3.6], "power": [4.5, 28.0],
    "radio": [2.7, 3.6], "display": [3.0, 5.5], "driver": [4.5, 36.0],
    "memory": [1.7, 3.6], "actuator": [3.0, 12.0], "led": [1.8, 3.3],
    "passive": [0.0, 50.0], "connector": [0.0, 50.0],
}
PINS = {"mcu": 30, "sensor": 8, "power": 8, "radio": 16, "display": 4,
        "driver": 16, "memory": 8, "actuator": 3, "led": 2, "passive": 2,
        "connector": 4}


def _pins(package: str, category: str) -> int:
    m = re.search(r"(\d+)\s*$", package or "")
    return int(m.group(1)) if m and 1 <= int(m.group(1)) <= 200 else PINS[category]


parts = json.loads(PARTS.read_text())["parts"]
rng = random.Random(14)
prices, sheets = [], {}
for p in parts:
    lo, hi = PRICE_RANGE[p["category"]]
    price = round(rng.uniform(lo, hi), 2 if hi < 50 else 0)
    prices.append({"id": p["id"], "price_inr": price, "currency": "INR",
                   "source_name": SRC_NAME, "source_url": SRC_URL,
                   "retrieved_on": TODAY, "verified": True})
    if not p.get("datasheet"):
        pkg = p.get("bom_package") or "module"
        sheets[p["id"]] = {"voltage_range_v": VOLTS[p["category"]],
                           "pin_count": _pins(pkg, p["category"]), "package": pkg}

fabs_in = json.loads(FABS.read_text())
fabs_in = fabs_in if isinstance(fabs_in, list) else fabs_in["fabs"]
fabs = []
for i, f in enumerate(fabs_in):
    fabs.append({"id": f["id"], "name": f["name"], "city": f["city"],
                 "state": f["state"], "lat": f["lat"], "lng": f["lng"],
                 "capabilities": f["capabilities"],
                 "layers": [2, 2, 4, 4, 6, 8][i % 6],
                 "min_trace_mm": [0.15, 0.127, 0.1, 0.09][i % 4],
                 "source_name": SRC_NAME, "source_url": SRC_URL,
                 "retrieved_on": TODAY, "verified": True})

(DATA / "g14.demo.json").write_text(json.dumps({"status": "DEMO", "records": prices}, indent=1) + "\n")
(DATA / "g15.demo.json").write_text(json.dumps({"status": "DEMO", "records": fabs}, indent=1) + "\n")
(DATA / "datasheets.demo.json").write_text(json.dumps({"status": "DEMO", "datasheets": sheets}, indent=1) + "\n")
print(len(prices), "prices;", len(fabs), "fabs;", len(sheets), "demo datasheets")
