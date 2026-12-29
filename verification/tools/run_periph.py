#!/usr/bin/env python3
"""Run the peripheral tests and area synthesis and record both.

    python3 -I verification/tools/run_periph.py

Needs the flow pins (`scripts/setup-env.sh --check-flow`, run first) with the
cocotb venv active. Writes records/periph/<UTC-timestamp>-<sha>/ and refuses
a tree with uncommitted changes, so <sha> is what actually ran. A failing test
or synthesis still writes the record and exits 1.

Block areas are the per-module areas of the hierarchical mapping (the request
does not flatten). "shared" is the top module's area less the three blocks:
address decode, acknowledge and the read multiplexer.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUEST = "flow/periph/synth.json"
SYNTH_DIR = ROOT / "flow/build/periph/synth"
# hand estimates, spec/decisions/0002-memory.md
BLOCKS = {"timer": ("periph_timer", 2700),
          "uart": ("periph_uart", 3000),
          "gpio_pinmux": ("periph_gpio", 600)}
TOP = "tiny_periph"


def out(*cmd: str) -> str:
    return subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True,
                          text=True).stdout.strip()


def areas(stats: dict) -> dict:
    mods = {k.lstrip("\\"): v for k, v in stats["modules"].items()}
    total = stats["design"]["area"]
    rows = {name: {"mapped_um2": round(mods[m]["area"], 2),
                   "sequential_um2": round(mods[m]["sequential_area"], 2),
                   "estimate_um2": est}
            for name, (m, est) in BLOCKS.items()}
    shared = total - sum(mods[m]["area"] for m, _ in BLOCKS.values())
    rows["shared"] = {"mapped_um2": round(shared, 2), "estimate_um2": None}
    return {"blocks": rows, "total_mapped_um2": round(total, 2)}


def main() -> int:
    subprocess.run(["scripts/setup-env.sh", "--check-flow"], cwd=ROOT,
                   check=True)
    if out("git", "status", "--porcelain"):
        print("uncommitted changes: not recording", file=sys.stderr)
        return 1
    sha = out("git", "rev-parse", "HEAD")
    klt = out("scripts/setup-env.sh", "--klt-bin").split()
    pdk_root = os.environ.get("PDK_ROOT", str(Path.home() / ".ciel"))

    build = ROOT / "verification/sim_build/periph"
    shutil.rmtree(build, ignore_errors=True)
    shutil.rmtree(SYNTH_DIR, ignore_errors=True)
    sim = subprocess.run(["make", "-C", "verification", "periph"], cwd=ROOT,
                         capture_output=True, text=True)
    synth = subprocess.run(
        [*klt, "synthesize", REQUEST, "--pdk", "sky130A", "--pdk-root",
         pdk_root, "--format", "json"],
        cwd=ROOT, capture_output=True, text=True)

    cocotb = out("python3", "-c", "import cocotb;print(cocotb.__version__)")
    iverilog = re.search(r"version (\S+)", out("iverilog", "-V")).group(1)
    envelope = json.loads(synth.stdout)
    provenance = {
        "commit": sha,
        "pdk_revision": envelope["provenance"]["pdk"]["version"],
        "tool_versions": {
            "cocotb": cocotb,
            "iverilog": iverilog,
            "klt": envelope["provenance"]["klt_version"],
            "yosys": envelope["engine_version"],
        },
        "command": "python3 -I verification/tools/run_periph.py",
    }

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    rec = ROOT / "verification/records/periph" / f"{ts}-{sha}"
    rec.mkdir(parents=True)

    def save(name: str, text: str) -> None:
        # no host paths in committed evidence
        text = text.replace(str(ROOT), "<repo>").replace(str(Path.home()), "~")
        (rec / name).write_text(text)

    save("provenance.json", json.dumps(provenance, indent=2) + "\n")
    save("sim.log.txt", sim.stdout + sim.stderr)
    save("synthesize.json", synth.stdout)
    ok = sim.returncode == 0 and synth.returncode == 0
    if (build / "results.xml").is_file():
        save("results.xml", (build / "results.xml").read_text())
    else:
        ok = False
    stats_path = SYNTH_DIR / f"{TOP}_stats.json"
    if stats_path.is_file():
        stats = json.loads(stats_path.read_text())
        save("yosys-stats.json", json.dumps(stats, indent=2) + "\n")
        save("area.json", json.dumps(areas(stats), indent=2) + "\n")
        print((rec / "area.json").read_text())
    else:
        ok = False
    print(f"periph: {'PASS' if ok else 'FAIL'} (record {rec})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
