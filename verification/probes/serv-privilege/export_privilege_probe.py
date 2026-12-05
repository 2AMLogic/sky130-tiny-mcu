"""Export deterministic ISA, signature, and divergence tables for SERV privilege probes.

Run from the replay scratch directory after `run_privilege_probe.py` finishes.
Writes `isa.tsv`, `divergences.tsv`, and `signatures.tsv.gz` (`mtime=0`).
"""

import gzip
import re
import subprocess
from pathlib import Path

DEFAULT_ENV_SPECS = (
    ("stock", "stock.tsv", "cs"),
    ("stock-rvtest-case", "stock-rvtest-case.tsv", "cr"),
    ("diag-no-mip", "diag-no-mip.tsv", "dm"),
    ("diag-no-mip-mtvec-align8", "diag-no-mip-mtvec-align8.tsv", "da"),
)


def default_nm(elf: Path) -> str:
    return subprocess.run(
        ["riscv64-unknown-elf-nm", "-n", str(elf)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def sym_addr(syms: str, name: str) -> str | None:
    m = re.search(
        r"^([0-9a-fA-F]+)\s+\w\s+" + re.escape(name) + r"$", syms, re.MULTILINE
    )
    return m.group(1).lower().zfill(8) if m else None


def first_diff(
    serv_words: list[str], sail_words: list[str]
) -> tuple[int, int, str, str] | None:
    limit = min(len(serv_words), len(sail_words))
    for idx in range(limit):
        if serv_words[idx] != sail_words[idx]:
            return idx, idx * 4, serv_words[idx], sail_words[idx]
    if len(serv_words) != len(sail_words):
        sw = serv_words[limit] if limit < len(serv_words) else "<empty>"
        rw = sail_words[limit] if limit < len(sail_words) else "<empty>"
        return limit, limit * 4, sw, rw
    return None


def parse_trap_records(
    words: list[str], start_word: int, end_word: int
) -> list[tuple[str, str, str, str]]:
    """Parse variable-stride RVTEST trap signature entries starting at `mtrap_sigptr`."""
    records: list[tuple[str, str, str, str]] = []
    idx = start_word
    stop = min(end_word, len(words))
    while idx + 4 <= stop:
        hdr = words[idx].lower()
        if hdr in ("deadbeef", "6f5ca309"):
            break
        hdr_val = int(hdr, 16)
        stride_words = (hdr_val >> 2) & 0xF
        if stride_words < 3:
            break
        records.append(
            (
                hdr,
                words[idx + 1].lower(),
                words[idx + 2].lower(),
                words[idx + 3].lower(),
            )
        )
        idx += stride_words
    return records


def classify_divergence(
    mtrampoline_hex: str | None,
    serv_traps: list[tuple[str, str, str, str]],
    sail_traps: list[tuple[str, str, str, str]],
) -> str:
    causes: list[str] = []
    if mtrampoline_hex is not None and ((int(mtrampoline_hex, 16) >> 7) & 1) == 1:
        serv_strides = {(int(t[0], 16) & 0x3C) for t in serv_traps}
        sail_strides = {(int(t[0], 16) & 0x3C) for t in sail_traps}
        if 0x18 in serv_strides and 0x10 in sail_strides:
            causes.append(
                "SERV aliases csrr misa(0x301)->mtvec(0x305); Mtrampoline[7]=1 "
                "sets H-mode 24B trap stride (0x8db vs 0x8d3) and leaves 2-word gaps"
            )
    sail_illegal = [t for t in sail_traps if int(t[1], 16) == 2]
    serv_illegal = [t for t in serv_traps if int(t[1], 16) == 2]
    if sail_illegal and not serv_illegal:
        causes.append(
            "SAIL traps with illegal-instruction (mcause=2) on TEST_JAL_OP 0x0000 "
            "padding word at 3:; SERV drops instr[1:0] and implements no illegal-insn trap"
        )
    return "; ".join(causes) if causes else "unclassified signature mismatch"


def outcome(case_dir: Path, csr: int, ref: list[str]) -> tuple[str, list[str]]:
    sig = (case_dir / f"dut{csr}.sig").read_text().split()
    log = (case_dir / f"dut{csr}.log").read_text()
    if "Timeout" in log:
        return "timeout", sig
    return ("match" if sig == ref and "Test complete" in log else "mismatch"), sig


def export_all(
    root: Path,
    env_specs: tuple[tuple[str, str, str], ...]
    | list[tuple[str, str, str]] = DEFAULT_ENV_SPECS,
    nm_runner=default_nm,
) -> None:
    priv_dir = root / "arch/riscv-test-suite/rv32i_m/privilege/src"
    privileged = {p.stem for p in priv_dir.glob("*.S")}

    isa_rows: list[list[str]] = []
    sig_rows: list[list[str]] = []
    div_rows: list[list[str]] = []

    for env, table_name, cases_rel in env_specs:
        table_path = root / table_name
        if not table_path.is_file():
            continue
        for line in sorted(table_path.read_text().splitlines()):
            if not line.strip():
                continue
            name = line.split("\t")[0]
            case_dir = root / cases_rel / name
            ref = [w.lower() for w in (case_dir / "ref.sig").read_text().split()]
            dut_syms = nm_runner(case_dir / "dut.elf")
            sail_syms = nm_runner(case_dir / "sail.elf")
            sb = sym_addr(dut_syms, "begin_signature")
            se = sym_addr(dut_syms, "end_signature")
            rb = sym_addr(sail_syms, "begin_signature")
            re_ = sym_addr(sail_syms, "end_signature")
            if not all((sb, se, rb, re_)):
                raise RuntimeError(f"missing signature bounds in {case_dir}")

            row = [env, name, sb, se, rb, re_, str(len(ref))]
            sig_rows.append([env, name, "SAIL", " ".join(ref)])

            for csr in (0, 1):
                sig_file = case_dir / f"dut{csr}.sig"
                if name in privileged and csr == 0 and not sig_file.is_file():
                    row.append("n/a")
                    continue
                res, raw_sig = outcome(case_dir, csr, ref)
                sig = [w.lower() for w in raw_sig]
                row.append(res)
                sig_rows.append([env, name, f"SERV-CSR{csr}", " ".join(sig)])

                if csr == 1 and name in privileged and res == "mismatch":
                    diff = first_diff(sig, ref)
                    if diff is None:
                        raise RuntimeError(f"mismatch without word diff in {case_dir}")
                    w_idx, b_off, sw, rw = diff
                    mt = sym_addr(dut_syms, "Mtrampoline")
                    mt_bit7 = str((int(mt, 16) >> 7) & 1) if mt else "n/a"
                    tsig_b = sym_addr(dut_syms, "mtrap_sigptr")
                    tsig_e = (
                        sym_addr(dut_syms, "tsig_end_canary")
                        or sym_addr(dut_syms, "sig_end_canary")
                        or se
                    )
                    if tsig_b and tsig_e:
                        tw_start = (int(tsig_b, 16) - int(sb, 16)) // 4
                        tw_end = (int(tsig_e, 16) - int(sb, 16)) // 4
                        serv_traps = parse_trap_records(sig, tw_start, tw_end)
                        sail_traps = parse_trap_records(ref, tw_start, tw_end)
                    else:
                        serv_traps, sail_traps = [], []
                    cause = classify_divergence(mt, serv_traps, sail_traps)
                    div_rows.append(
                        [
                            env,
                            name,
                            mt or "n/a",
                            mt_bit7,
                            str(w_idx),
                            str(b_off),
                            sw,
                            rw,
                            str(len(serv_traps)),
                            str(len(sail_traps)),
                            cause,
                        ]
                    )

            isa_rows.append(row)

    isa_head = [
        "environment",
        "test",
        "serv_begin",
        "serv_end",
        "sail_begin",
        "sail_end",
        "sail_words",
        "csr_off",
        "csr_on",
    ]
    (root / "isa.tsv").write_text(
        "\n".join("\t".join(r) for r in [isa_head] + isa_rows) + "\n"
    )

    div_head = [
        "environment",
        "test",
        "mtrampoline_addr",
        "mtvec_bit7",
        "first_diff_word",
        "first_diff_byte",
        "serv_word",
        "sail_word",
        "serv_traps",
        "sail_traps",
        "architectural_cause",
    ]
    (root / "divergences.tsv").write_text(
        "\n".join("\t".join(r) for r in [div_head] + div_rows) + "\n"
    )

    sig_head = ["environment", "test", "model", "signature_words_in_file_order"]
    with gzip.GzipFile(root / "signatures.tsv.gz", "wb", mtime=0) as gz:
        gz.write(
            ("\n".join("\t".join(r) for r in [sig_head] + sig_rows) + "\n").encode()
        )


if __name__ == "__main__":
    export_all(Path.cwd())
