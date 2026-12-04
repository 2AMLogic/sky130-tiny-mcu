"""Run stock and diagnostic privilege-harness probes on pinned SERV and SAIL.

Run from the replay scratch directory prepared by `replay.sh`.
Writes `stock.tsv`, `stock-rvtest-case.tsv`, `diag-no-mip.tsv`, and
`diag-no-mip-mtvec-align8.tsv`, plus per-case ELFs, logs, and signatures under
short relative directories (`cs/`, `cr/`, `dm/`, `da/`) so paths fit inside
`servant_sim.v`'s 1024-bit file-name registers.
"""

import functools
import hashlib
import os
import re
import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import PIPE, STDOUT, run

ROOT = Path.cwd()
os.environ["TMPDIR"] = str(ROOT / "tmp")
TESTS = ROOT / "arch/riscv-test-suite"

RVTEST_CASE_RE = re.compile(r'RVTEST_CASE\(\s*\d+\s*,\s*"([^"]+)"')


def cmd(args: list[str | Path]) -> str:
    proc = run(
        [str(a) for a in args], check=False, stdout=PIPE, stderr=STDOUT, timeout=60
    )
    out = proc.stdout.decode(errors="replace")
    if proc.returncode:
        raise RuntimeError(out[-600:])
    return out


def rvtest_case_macros(
    src: Path,
    isa: str = "RV32IZicsr_Zifencei",
    hw_data_misaligned_support: str = "False",
) -> list[str]:
    """Extract `-D` macros from the matching `RVTEST_CASE` specification in `src`."""
    text = src.read_text()
    for m in RVTEST_CASE_RE.finditer(text):
        spec = m.group(1).strip()
        if spec.startswith("//"):
            spec = spec[2:].strip()
        clauses = [c.strip() for c in spec.split(";") if c.strip()]
        matched = True
        defs: list[str] = []
        for clause in clauses:
            if clause.startswith("check "):
                body = clause[len("check ") :].strip()
                key, expr = [p.strip() for p in body.split(":=", 1)]
                if key == "ISA" and expr.startswith("regex(") and expr.endswith(")"):
                    pat = expr[len("regex(") : -1]
                    if not re.search(pat, isa):
                        matched = False
                        break
                elif key == "hw_data_misaligned_support":
                    if expr != hw_data_misaligned_support:
                        matched = False
                        break
                else:
                    matched = False
                    break
            elif clause.startswith("def "):
                defs.append("-D" + clause[len("def ") :].strip())
        if matched and defs:
            return defs
    raise RuntimeError(f"no matching RVTEST_CASE for {isa} in {src}")


def evaluate_case(
    src: Path,
    cases_rel: str,
    arch_env: Path,
    macros: list[str],
    csr_modes: list[int],
) -> str:
    name = src.stem
    out = ROOT / cases_rel / name
    out.mkdir(parents=True, exist_ok=True)
    suite_name = src.parent.parent.name
    march = (
        "rv32i"
        if suite_name == "I"
        else ("rv32i_zicsr" if suite_name == "privilege" else "rv32i_zifencei")
    )
    results = [name]
    sigsize = 0
    for design, plugin in (("dut", "serv"), ("sail", "sail_cSim")):
        env = ROOT / f"serv/verif/plugin-{plugin}/env"
        elf = out / f"{design}.elf"
        cmd(
            [
                "riscv64-unknown-elf-gcc",
                f"-march={march}",
                "-mabi=ilp32",
                "-mno-relax",
                "-static",
                "-mcmodel=medany",
                "-nostdlib",
                "-nostartfiles",
                "-T",
                env / "link.ld",
                "-I",
                env,
                "-I",
                arch_env,
                *macros,
                src,
                "-o",
                elf,
            ]
        )
        syms = cmd(["riscv64-unknown-elf-nm", "-n", elf])
        begin, end = (
            int(re.search(r"^(\w+)\s+\w\s+" + sym + r"$", syms, re.MULTILINE)[1], 16)
            for sym in ("begin_signature", "end_signature")
        )
        if design == "dut":
            cmd(["riscv64-unknown-elf-objcopy", "-O", "binary", elf, out / "dut.bin"])
            buf = (out / "dut.bin").read_bytes()
            if not (begin < end <= len(buf) <= 2**21):
                raise RuntimeError(
                    f"bad DUT layout in {name}: {begin:#x}..{end:#x} len={len(buf)}"
                )
            sigsize = end - begin
            padded = buf + b"\0" * (-len(buf) % 4)
            (out / "dut.hex").write_text(
                "".join(f"{word:08x}\n" for (word,) in struct.iter_unpack("<I", padded))
            )
        else:
            if end - begin != sigsize:
                raise RuntimeError(
                    f"signature size mismatch in {name}: {end - begin} vs {sigsize}"
                )
            log = cmd(
                [
                    ROOT / "sail-riscv/riscv_sim_RV32",
                    "-C",
                    "-V",
                    "-l",
                    "500000",
                    f"--test-signature={out}/ref.sig",
                    elf,
                ]
            )
            if "SUCCESS" not in log:
                raise RuntimeError(f"SAIL failed on {name}: {log[-300:]}")

    ref = [s.lower() for s in (out / "ref.sig").read_text().splitlines()]
    if len(ref) * 4 != sigsize or not all(re.fullmatch(r"[0-9a-f]{8}", s) for s in ref):
        raise RuntimeError(f"malformed SAIL signature on {name}")
    results.extend(
        [str(sigsize), hashlib.sha256((out / "ref.sig").read_bytes()).hexdigest()]
    )

    case_rel = out.relative_to(ROOT)
    for csr in csr_modes:
        log = cmd(
            [
                ROOT / f"v-isa-{csr}/Vservant_sim",
                "+timeout=1000000000",
                f"+firmware={case_rel}/dut.hex",
                f"+signature={case_rel}/dut{csr}.sig",
            ]
        )
        (out / f"dut{csr}.log").write_text(log)
        s = [w.lower() for w in (out / f"dut{csr}.sig").read_text().splitlines()]
        matched = s == ref and "Test complete" in log
        results.append("match" if matched else f"MISMATCH({len(s)} words)")

    return "\t".join(results)


def _run_one(cases_rel: str, arch_env: Path, macro_fn, csr_fn, src: Path) -> str:
    return evaluate_case(src, cases_rel, arch_env, macro_fn(src), csr_fn(src))


def main() -> None:
    jobs = int(os.environ.get("JOBS", "2"))
    all_paths = sorted(
        p
        for p in (TESTS / "rv32i_m").glob("*/src/*.S")
        if p.parent.parent.name in {"I", "Zifencei", "privilege"}
        and "envcfg" not in p.stem
        and "-cj" not in p.stem
    )
    priv_paths = [p for p in all_paths if p.parent.parent.name == "privilege"]

    stock_env = TESTS / "env"
    diag_env = ROOT / "diag-env"

    runs = [
        (
            "stock.tsv",
            "cs",
            all_paths,
            stock_env,
            lambda p: (
                ["-DXLEN=32", "-DTEST_CASE_1=True"]
                + (
                    ["-Drvtest_mtrap_routine=True"]
                    if p.parent.parent.name == "privilege"
                    else []
                )
            ),
            lambda p: [1] if p.parent.parent.name == "privilege" else [0, 1],
        ),
        (
            "stock-rvtest-case.tsv",
            "cr",
            priv_paths,
            stock_env,
            lambda p: ["-DXLEN=32"] + rvtest_case_macros(p),
            lambda _p: [1],
        ),
        (
            "diag-no-mip.tsv",
            "dm",
            priv_paths,
            diag_env,
            lambda _p: [
                "-DXLEN=32",
                "-DTEST_CASE_1=True",
                "-Drvtest_mtrap_routine=True",
            ],
            lambda _p: [1],
        ),
        (
            "diag-no-mip-mtvec-align8.tsv",
            "da",
            priv_paths,
            diag_env,
            lambda _p: [
                "-DXLEN=32",
                "-DTEST_CASE_1=True",
                "-Drvtest_mtrap_routine=True",
                "-DRVMODEL_MTVEC_ALIGN=8",
            ],
            lambda _p: [1],
        ),
    ]

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for table_name, cases_rel, paths, arch_env, macro_fn, csr_fn in runs:
            worker = functools.partial(_run_one, cases_rel, arch_env, macro_fn, csr_fn)
            lines = list(pool.map(worker, paths))
            (ROOT / table_name).write_text("\n".join(sorted(lines)) + "\n")


if __name__ == "__main__":
    main()
