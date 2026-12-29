#!/usr/bin/env python3
"""Show that the boot bench fails on broken RTL: each mutant below breaks one
requirement, and the named tests must FAIL on it. Exit 1 if any mutant
survives. Works on copies under verification/sim_build/mutants/."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RTL = ("reset_sync.v", "boot_loader.v", "boot_pin_mux.v", "boot_top.v")

# name, file, original text, replacement, test filter
MUTANTS = (
    ("strap-one-edge-early", "boot_loader.v", "timer == 255", "timer == 254",
     "test_spi_ready_from_unknown_state"),
    ("busy-ignored", "boot_loader.v", "if (!shift[0]) state", "state",
     "test_spi_busy_flash"),
    ("no-guard-before-handoff", "boot_loader.v", "state  <= S_HOLD;",
     "begin state <= S_DONE; released <= 1'b1; cs_n <= 1'b1; end",
     "test_handoff_against_worst_case_gpio"),
    ("arms-after-15-samples", "boot_loader.v", "timer == 15", "timer == 14",
     "test_uart_idle_qualification"),
    ("framing-error-keeps-address", "boot_loader.v", "addr  <= 7'd0;\n                    timer",
     "timer", "test_uart_framing_error"),
    ("stop-bit-unchecked", "boot_loader.v", "(bitcnt == 5'd9 && !rx) ||",
     "1'b0 ||", "test_uart_framing_error"),
    ("cs-released-in-reset", "boot_pin_mux.v", "released ? gpio_oe[1] : 1'b1",
     "released ? gpio_oe[1] : spi_drive", "test_spi_ready_from_unknown_state"),
    ("async-assert-lost", "reset_sync.v", "posedge clk or negedge reset_n",
     "posedge clk", "test_spi_ready_from_unknown_state"),
)


def main() -> int:
    survivors = []
    for name, victim, old, new, tests in MUTANTS:
        work = ROOT / "verification/sim_build/mutants" / name
        work.mkdir(parents=True, exist_ok=True)
        for f in RTL:
            text = (ROOT / "rtl/boot" / f).read_text()
            if f == victim:
                if text.count(old) != 1:
                    print(f"{name}: pattern not unique in {f}", file=sys.stderr)
                    return 1
                text = text.replace(old, new)
            (work / f).write_text(text)
        rtl = " ".join(str(work / f) for f in RTL)
        results = work / "results.xml"
        results.unlink(missing_ok=True)
        subprocess.run(
            ["make", "-C", str(ROOT / "verification"), "boot",
             f"BOOT_RTL={rtl}", f"BOOT_BUILD={work}"],
            env=dict(os.environ, COCOTB_TEST_FILTER=tests),
            capture_output=True, text=True)
        # killed only if the bench ran and reported a failure (not a build error)
        killed = results.is_file() and "<failure" in results.read_text()
        print(f"{name}: {'caught' if killed else 'SURVIVED'} by {tests}")
        if not killed:
            survivors.append(name)
    print(f"{len(MUTANTS) - len(survivors)}/{len(MUTANTS)} mutants caught")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
