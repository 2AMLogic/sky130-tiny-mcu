#!/usr/bin/env python3
"""Prepare the characterized circuits and portable klt sim requests."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from check_netlist import BUF, INV, check

ROOT = Path(__file__).resolve().parents[2]
HD = "sky130_fd_sc_hd"
NAND = HD + "__nand2_1"
STAGES = 739
NOMINAL = "tt_025C_1v80"
VIEWS = (
    NOMINAL, "tt_100C_1v80",
    "ss_n40C_1v60", "ss_n40C_1v76", "ss_100C_1v60",
    "ff_n40C_1v65", "ff_n40C_1v76", "ff_n40C_1v95", "ff_100C_1v65", "ff_100C_1v95",
)
WIRE_FF = 0.424
OUT_FF = 4.604
RAMP_NS = 2
RELEASE_NS = 64
SETTLE_NS = 120
STOP_NS = 360
TIMEOUT_S = 3400
# Fleet grid: one job runs the decks concurrently. State its wall bound, or klt
# bounds it by the serial sum of the deck timeouts, over the fleet's 1 h ceiling.
JOB_TIMEOUT_S = 3480


def pvt(view):
    section, temp, rail = view.split("_")
    return section, int(temp[:-1].replace("n", "-")), float(rail.replace("v", "."))


def cases():
    for view in VIEWS:
        for wire in (0, WIRE_FF):
            yield view, wire, STAGES, INV
    # Isolate the effect of stage count, then the effect of the gate at that count.
    yield NOMINAL, WIRE_FF, 511, INV
    yield NOMINAL, WIRE_FF, 511, NAND
    yield NOMINAL, WIRE_FF, STAGES + 1, INV


def case_id(view, wire, stages, gate):
    return f"{view}-{gate.split('__')[1]}-{stages}-{'wire' if wire else 'zero'}"


def synthesize(work, pdk):
    library = pdk / f"libs.ref/{HD}/verilog/{HD}__blackbox.v"
    script = f'''read_verilog -lib "{library}"
read_verilog -sv "{ROOT}/rtl/ring_oscillator.v"
synth -top ring_oscillator
write_json ring.json
'''
    subprocess.run(["yosys", "-Q", "-q", "-p", script], cwd=work, check=True)
    module = json.loads((work / "ring.json").read_text())["modules"]["ring_oscillator"]
    check(module, STAGES)


def deck(view, wire, stages, gate):
    section, temp, vdd = pvt(view)
    lines = [
        f"{case_id(view, wire, stages, gate)} - standalone HD ring",
        '.lib "$PDK_ROOT/sky130A/libs.tech/ngspice/sky130.lib.spice" ' + section,
        f'.include "$PDK_ROOT/sky130A/libs.ref/{HD}/spice/{HD}.spice"',
        f".temp {temp}", ".option klu",
        f"Vrail vdd 0 PWL(0 0 {RAMP_NS}n {vdd})",
        # Hold one node through power-up to launch a single transition. A
        # released switch contributes only its 1 POhm off resistance.
        f"Vhold hold 0 PWL(0 1 {RELEASE_NS - 0.01}n 1 {RELEASE_NS}n 0)",
        "Sstart n0 0 hold 0 clamp", ".model clamp SW(Ron=5 Roff=1e15 Vt=0.5)",
        f"Xtap n0 0 0 vdd vdd clk {BUF}", f"Cout clk 0 {OUT_FF}f",
    ]
    for i in range(stages):
        source = f"n{(i - 1) % stages}"
        inputs = f"{source} vdd" if gate == NAND else source
        lines.append(f"Xstage{i} {inputs} 0 0 vdd vdd n{i} {gate}")
        if wire:
            lines.append(f"Cwire{i} n{i} 0 {wire}f")
    lines += [
        ".save v(clk)", f".tran 10p {STOP_NS}n 0 10p", ".control",
        'shell cp "$PDK_ROOT/sky130A/SOURCES" pdk-sources.txt',
        "set num_threads=1", "run", "set wr_singlescale", "set numdgt=12",
        "wrdata tap.dat v(clk)", "quit", ".endc", ".end",
    ]
    return "\n".join(lines) + "\n"


def pinned_revision():
    return re.search(r'^PIN_OPEN_PDKS_REV="([0-9a-f]+)"$',
                     (ROOT / "scripts/setup-env.sh").read_text(), re.M)[1]


def write_request(path, decks, **extra):
    request = {"models": {"pdk": "sky130A"}, "decks": decks, **extra}
    path.write_text(json.dumps(request, indent=2) + "\n")


def prepare(work):
    pdk = Path(os.environ.get("PDK_ROOT", Path.home() / ".ciel")).resolve() / "sky130A"
    revision = pinned_revision()
    if f"open_pdks {revision}" not in (pdk / "SOURCES").read_text().splitlines():
        raise ValueError(f"{pdk} must be the pinned open_pdks {revision}")
    libdir = pdk / f"libs.ref/{HD}/lib"
    for view in VIEWS:
        if not (libdir / f"{HD}__{view}.lib").is_file():
            raise FileNotFoundError(view)
    lib = (libdir / f"{HD}__{NOMINAL}.lib").read_text()
    areas = {}
    for cell in (INV, BUF, NAND):
        body = lib.split(f'cell ("{cell}") {{', 1)[1].split('    cell (', 1)[0]
        areas[cell] = float(re.search(r"\barea\s*:\s*([\d.]+)", body)[1])
    work.mkdir(parents=True, exist_ok=False)
    synthesize(work, pdk)
    manifest, decks = {}, []
    for view, wire, stages, gate in cases():
        name = case_id(view, wire, stages, gate)
        directory = work / name
        directory.mkdir()
        (directory / "ring.spice").write_text(deck(view, wire, stages, gate))
        unit = {"id": name, "deck": "ring.spice",
                "outputs": ["tap.dat", "pdk-sources.txt"], "timeout_s": TIMEOUT_S}
        write_request(directory / "request.json", [unit])
        decks.append({**unit, "deck": f"{name}/ring.spice"})
        process, temp, vdd = pvt(view)
        manifest[name] = dict(view=view, section=process, temp_C=temp, vdd_V=vdd,
                              gate=gate, stages=stages, wire_fF=wire, output_fF=OUT_FF,
                              ring_area_um2=round(areas[gate] * stages, 4), tap_area_um2=areas[BUF])
    write_request(work / "request.json", decks, options={"max_workers": len(decks)},
                  batch={"job_timeout_s": JOB_TIMEOUT_S})
    (work / "cases.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return revision


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="new scratch directory")
    args = parser.parse_args()
    print("Prepared ring requests for open_pdks", prepare(args.work.resolve()))
