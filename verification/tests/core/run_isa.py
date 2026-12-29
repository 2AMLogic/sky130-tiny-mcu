"""Run the pinned I and Zifencei programs on tiny_mcu_core and SAIL."""
import gzip
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import tarfile
from tempfile import TemporaryDirectory

VERIFICATION = Path(__file__).resolve().parents[2]
BUILD = VERIFICATION / "sim_build/core-isa"
SIMULATOR = BUILD / "obj/Vcore_tb"
SERV = VERIFICATION / "sim_build/serv"
SUITE = VERIFICATION / "sim_build/arch/riscv-test-suite"
RAM_BYTES = 2**21  # Verilator parameter in verification/Makefile


def run(args, cwd):
    result = subprocess.run(args, cwd=cwd, timeout=120, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"{cwd.name}: {args[0]} exited {result.returncode}\n{result.stdout[-2000:]}")
    return result.stdout


def build_elf(src, plugin, case):
    env = SERV / f"verif/plugin-{plugin}/env"
    elf = case / f"{plugin}.elf"
    march = "rv32i" if src.parent.parent.name == "I" else "rv32i_zifencei"
    run(["riscv64-unknown-elf-gcc", f"-march={march}", "-mabi=ilp32", "-mno-relax",
         "-static", "-mcmodel=medany", "-nostdlib", "-nostartfiles",
         "-T", env / "link.ld", "-I", env, "-I", SUITE / "env", "-DXLEN=32",
         "-DTEST_CASE_1=True", src, "-o", elf], case)
    symbols = run(["riscv64-unknown-elf-nm", "-n", elf], case)
    symbols_by_name = {name: int(addr, 16) for addr, name in re.findall(
        r"^([0-9a-fA-F]+) \w (begin_signature|end_signature)$", symbols, re.M)}
    return elf, symbols_by_name["begin_signature"], symbols_by_name["end_signature"]


def evaluate(src, sail, case):
    case.mkdir()
    dut, start, end = build_elf(src, "serv", case)
    run(["riscv64-unknown-elf-objcopy", "-O", "binary", dut, "program.bin"], case)
    program = (case / "program.bin").read_bytes()
    if not 0 <= start < end <= len(program) <= RAM_BYTES:
        raise ValueError(f"{src.name}: invalid DUT image or signature bounds")
    padded = program + bytes(-len(program) % 4)
    words = struct.iter_unpack("<I", padded)
    (case / "program.hex").write_text("".join(f"{word:08x}\n" for word, in words))

    ref, ref_start, ref_end = build_elf(src, "sail_cSim", case)
    if ref_end - ref_start != end - start:
        raise ValueError(f"{src.name}: DUT and SAIL signature sizes differ")
    log = run([sail, "-C", "-V", "-l", "500000", "--test-signature=ref.sig", ref], case)
    if "SUCCESS" not in log:
        raise ValueError(f"{src.name}: SAIL did not halt successfully\n{log[-400:]}")
    log = run([SIMULATOR, "+firmware=program.hex", f"+words={len(padded) // 4}",
               "+signature=dut.sig"], case)
    if "signature complete" not in log:
        raise ValueError(f"{src.name}: wrapper did not halt\n{log[-400:]}")

    expected = (case / "ref.sig").read_text().splitlines()
    actual = (case / "dut.sig").read_text().splitlines()
    if len(expected) * 4 != end - start or len(actual) != len(expected):
        raise ValueError(f"{src.name}: expected {(end - start) // 4} words, "
                         f"SAIL emitted {len(expected)}, wrapper emitted {len(actual)}")
    for i, (got, want) in enumerate(zip(actual, expected)):
        if not re.fullmatch("[0-9a-fA-F]{8}", want) or got.lower() != want.lower():
            raise ValueError(f"{src.name} word {i}: wrapper {got}, SAIL {want}")
    return actual


def main():
    programs = sorted((SUITE / "rv32i_m/I/src").glob("*.S"))
    fence = list((SUITE / "rv32i_m/Zifencei/src").glob("*.S"))
    if len(programs) != 38 or [p.name for p in fence] != ["Fencei.S"]:
        raise ValueError(f"expected 38 I programs and Fencei.S, found {len(programs)} and {fence}")
    rows = ["test\twords\tmatched_signature_sha256"]
    with TemporaryDirectory(dir=BUILD) as tmp:
        work = Path(tmp)
        # The reference executable ships inside the checked upstream commit.
        sail = work / "riscv_sim_RV32"
        with tarfile.open(SERV / "verif/bin/sail-riscv.tar.gz") as archive:
            sail.write_bytes(archive.extractfile("sail-riscv/riscv_sim_RV32").read())
        sail.chmod(0o755)
        sigs = work / "signatures.tsv.gz"
        with gzip.GzipFile(sigs, "wb", mtime=0) as output:
            output.write(b"test\tmatched_signature_words_in_file_order\n")
            for src in programs + fence:
                words = evaluate(src, sail, work / src.stem)
                digest = hashlib.sha256(("\n".join(words) + "\n").encode()).hexdigest()
                rows.append(f"{src.stem}\t{len(words)}\t{digest}")
                output.write(f"{src.stem}\t{' '.join(words)}\n".encode())
                print(f"{src.stem}: {len(words)} words match SAIL", flush=True)
        sigs.replace(BUILD / sigs.name)
        (BUILD / "isa.tsv").write_text("\n".join(rows) + "\n")
    print("39/39 wrapper signatures match SAIL")


if __name__ == "__main__":
    main()
