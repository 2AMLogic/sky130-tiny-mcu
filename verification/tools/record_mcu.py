#!/usr/bin/env python3
"""Run the integrated MCU bench and its negative control, and write one
append-only record under verification/records/mcu/.

    . .venv/bin/activate && python3 -I verification/tools/record_mcu.py

Needs cocotb, iverilog and the riscv64-unknown-elf binutils (to show the
committed firmware images match their sources). Nothing is recorded unless
every step passes and the inputs are committed."""
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ("rtl", "verification/tests/mcu", "verification/tests/boot",
          "verification/tools", "verification/Makefile",
          "verification/cocotb.mk", "scripts", "spec/examples/uart-timer.ld")
CASES = ("spi_boot_gpio", "uart_boot_gpio", "spi_boot_uart_tx",
         "uart_boot_uart_tx", "spi_boot_guard", "uart_boot_guard")
COMMAND = "python3 -I verification/tools/record_mcu.py"


def run(*cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"failed, nothing recorded: {' '.join(cmd)}\n"
                 f"{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r.stdout


def scrub(text):
    """No host or home paths in committed evidence."""
    return text.replace(str(ROOT), ".").replace(str(Path.home()), "~")


def main():
    if run("git", "status", "--porcelain", "--", *INPUTS).strip():
        sys.exit("uncommitted inputs; commit first so the record names them")
    sha = run("git", "rev-parse", "HEAD").strip()
    tools = {
        "cocotb": run(sys.executable, "-c",
                      "import cocotb;print(cocotb.__version__)").strip(),
        "iverilog": re.search(r"version (\S+)",
                              run("iverilog", "-V")).group(1),
        "riscv64-unknown-elf-as":
            run("riscv64-unknown-elf-as", "--version").splitlines()[0],
    }
    run("verification/tests/mcu/build.sh", "--check")
    run("make", "-C", "verification", "mcu")
    negative = run("make", "-s", "-C", "verification", "mcu-negative")

    build = ROOT / "verification/sim_build/mcu"
    results = (build / "results.xml").read_text()
    ran = tuple(c.get("name") for c in ET.fromstring(results).iter("testcase"))
    if ran != CASES:
        sys.exit(f"unexpected test list, nothing recorded: {ran}")
    neg_build = ROOT / "verification/sim_build/mcu-negative"

    ts = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    rec = ROOT / "verification/records/mcu" / f"{ts}-{sha}"
    rec.mkdir(parents=True)

    def save(name, text):
        (rec / name).write_text(scrub(text))

    save("results.xml", results)
    save("sim.log.txt", (build / "mcu.log").read_text())
    save("negative.log.txt", (neg_build / "mcu.log").read_text() + negative)
    save("negative-results.xml", (neg_build / "results.xml").read_text())
    save("provenance.json", json.dumps(
        {"commit": sha, "pdk_revision": "n/a, no PDK used (RTL simulation only)",
         "tool_versions": tools, "command": COMMAND}, indent=2) + "\n")
    save("README.md", f"""# Integrated MCU: boot to firmware, RTL simulation

Zero-delay RTL of `rtl/tiny_mcu.v` with the pinned SERV sources and a
deterministic 16 MHz clock in place of the ring oscillator. No timing,
electrical, ring-oscillator, architectural-test, area or ratification claim.

Replay at commit `{sha}`: `{COMMAND}`, or `make -C verification mcu` and
`make -C verification mcu-negative` for the simulation alone.

## Results

| Firmware | SPI flash boot | UART boot |
|---|---|---|
| `gpio.S` (GPIO0 to GPIO3, both levels) | PASS | PASS |
| `uart.S` (0xA7 decoded on pin 5) | PASS | PASS |
| `guard.S` (rejected accesses, report 0x3C) | PASS | PASS |

Each run also checks the 112 committed RAM writes and latch contents, loader
ownership, the handoff pin state and the first fetch at address zero
(`results.xml`, `sim.log.txt`).

Negative control: byte 111 of the delivered image inverted, expected image
unchanged. All six runs report `RAM image mismatch at byte 111` and `make mcu`
exits nonzero (`negative.log.txt`, `negative-results.xml`).
""")
    print(f"record: {rec.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
