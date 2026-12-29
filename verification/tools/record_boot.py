#!/usr/bin/env python3
"""Run the boot bench, its mutants and the synthesis of rtl/boot/, and write
one append-only record under verification/records/boot-loader/.

    . .venv/bin/activate && python3 -I verification/tools/record_boot.py

Needs cocotb, iverilog, Yosys, the pinned sky130A PDK and the pinned klt
(resolved through scripts/setup-env.sh --klt-bin). Nothing is recorded unless
every step passes and the RTL, bench and requests are committed."""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BLOCKS = ("boot_top", "boot_loader", "boot_pin_mux", "reset_sync")
ESTIMATE_UM2 = 1000
INPUTS = ("rtl/boot", "flow/boot", "verification/tests/boot",
          "verification/tools", "verification/Makefile", "scripts/setup-env.sh")


def run(cmd, **kw):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f"failed, nothing recorded: {' '.join(cmd)}\n"
                 f"{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r.stdout


def scrub(text):
    """No host or home paths in committed evidence."""
    return text.replace(str(ROOT), ".").replace(str(Path.home()), "~")


def main():
    if run(["git", "status", "--porcelain", "--", *INPUTS]).strip():
        sys.exit("uncommitted inputs; commit first so the record names them")
    sha = run(["git", "rev-parse", "HEAD"]).strip()
    env = dict(os.environ)
    env.setdefault("PDK_ROOT", str(Path.home() / ".ciel"))
    sources = Path(env["PDK_ROOT"]) / "sky130A" / "SOURCES"
    pdk = re.search(r"^open_pdks\s+(\S+)", sources.read_text(), re.M).group(1)
    klt = shlex.split(run(["bash", "scripts/setup-env.sh", "--klt-bin"]).strip())
    tools = {
        "cocotb": run([sys.executable, "-c",
                       "import cocotb;print(cocotb.__version__)"]).strip(),
        "iverilog": run(["iverilog", "-V"]).splitlines()[0],
        "yosys": run(["yosys", "-V"]).strip(),
        "klt": run(klt + ["--version"]).splitlines()[0],
    }

    run(["make", "-C", "verification", "boot"], env=env)
    build = ROOT / "verification/sim_build/boot"
    mutants = run([sys.executable, "-I", "verification/tools/mutate_boot.py"],
                  env=env)

    shutil.rmtree(ROOT / "flow/build/boot", ignore_errors=True)
    synth, commands = {}, []
    for block in BLOCKS:
        argv = ["synthesize", "--format", "json", "--pdk", "sky130A",
                f"flow/boot/synth-{block}.json"]
        commands.append("klt " + " ".join(argv))
        out = run(klt + argv, env=env)
        synth[block] = (out, json.loads(out))
        st = synth[block][1].get("structural") or {}
        bad = {k: st.get(k) for k in
               ("unexpected_latches", "comb_loops", "multi_driven")
               if st.get(k) != 0}
        if synth[block][1].get("status") != "ok" or bad:
            sys.exit(f"synthesis of {block} failed, nothing recorded: {bad}")

    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    rec = ROOT / "verification/records/boot-loader" / f"{ts}-{sha}"
    rec.mkdir(parents=True)
    (rec / "sim.log.txt").write_text(scrub((build / "boot.log").read_text()))
    (rec / "results.xml").write_text(scrub((build / "results.xml").read_text()))
    (rec / "mutants.txt").write_text(scrub(mutants))
    for block, (out, _) in synth.items():
        (rec / f"synthesize-{block}.json").write_text(scrub(out))
    command = "python3 -I verification/tools/record_boot.py"
    (rec / "provenance.json").write_text(json.dumps(
        {"commit": sha, "pdk_revision": pdk, "tool_versions": tools,
         "command": command}, indent=2) + "\n")

    rows = "\n".join(
        f"| `{b}` | {e['instance_count']} | {e['area_um2']:.1f} | "
        f"{e['sequential_area_um2']:.1f} |" for b, (_, e) in synth.items())
    total = synth["boot_top"][1]["area_um2"]
    (rec / "README.md").write_text(f"""# Reset sequence and boot loaders: simulation and mapped area

RTL simulation (behavioral clock, flash and UART host; assumptions in
`verification/tests/boot/test_boot.py`) and synthesis only. No routed,
timing, electrical or ratification claim.

## Replay

At commit `{sha}`, with the pinned cocotb venv active:

```
make -C verification boot                      # the bench alone
python3 -I verification/tools/mutate_boot.py   # the bench fails on broken RTL
{chr(10).join(commands)}
{command}   # all of the above, recorded
```

`klt` is the pinned release resolved by `scripts/setup-env.sh --klt-bin`;
PDK sky130A, open_pdks `{pdk}`; {tools['yosys']}; {tools['klt']}.

## Results

* Bench: see `results.xml` and `sim.log.txt` (every test passed).
* Mutants: {mutants.strip().splitlines()[-1]} (`mutants.txt`).

## Mapped SKY130 HD area (`sky130_fd_sc_hd`, `tt_025C_1v80`)

| Block | Cells | Area (um2) | of which sequential (um2) |
|---|---:|---:|---:|
{rows}

`boot_top` is synthesized as one flattened unit, so it is not exactly the sum
of the three blocks below it. Cell counts are the `instance_count` of the
`klt synthesize` envelopes; no routing, clock tree or timing repair.

## Against the {ESTIMATE_UM2} um2 estimate

Decision 0002 lists "Boot loader logic: SPI sequencing and handoff state" at
{ESTIMATE_UM2} um2. `boot_top` measures {total:.1f} um2, and the scopes differ:

* `boot_loader` also holds the **UART loader** (12-bit bit timer and 12-bit
  measured period, training and framing checks) and the **256-edge strap
  counter**, neither of which that row names. The counters and the byte,
  bit and shift registers are shared, so there is no separate SPI-only or
  UART-only figure.
* `reset_sync` belongs to the table's "Reset and clock/enable buffers" row.
* `boot_pin_mux` belongs to its "GPIO and pin mux" row. It holds no GPIO
  registers; those are a separate block.
""")
    print(f"record: {rec.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
