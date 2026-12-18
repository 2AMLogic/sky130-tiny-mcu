"""Run the 16 stock privilege programs on the CSR-off (`WITH_CSR=0`) build.

Run from the replay scratch directory (the one holding `arch/`, `serv/`,
`sail-riscv/` and `v-isa-0/`) with `run_privilege_probe.py` importable.
Each program is built with its own `RVTEST_CASE` macros (the stock
per-test selection), not a forced `rvtest_mtrap_routine`. Writes
`privilege-csr-off-per-file.tsv` and, with `FORCED=1`, also
`privilege-csr-off-forced.tsv` (the earlier forced-handler build, flags
`-DTEST_CASE_1=True -Drvtest_mtrap_routine=True`).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_privilege_probe as r  # noqa: E402


def sweep(name, cases_rel, macro_fn):
    paths = sorted(
        p
        for p in (r.TESTS / "rv32i_m/privilege/src").glob("*.S")
        if "envcfg" not in p.stem and "-cj" not in p.stem
    )
    lines = [
        r.evaluate_case(p, cases_rel, r.TESTS / "env", macro_fn(p), [0]) for p in paths
    ]
    (r.ROOT / name).write_text("\n".join(sorted(lines)) + "\n")


sweep(
    "privilege-csr-off-per-file.tsv",
    "po",
    lambda p: ["-DXLEN=32"] + r.rvtest_case_macros(p),
)
if os.environ.get("FORCED"):
    sweep(
        "privilege-csr-off-forced.tsv",
        "pf",
        lambda p: ["-DXLEN=32", "-DTEST_CASE_1=True", "-Drvtest_mtrap_routine=True"],
    )
