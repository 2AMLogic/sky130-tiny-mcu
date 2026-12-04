"""Unit and record-integrity tests for verification/probes/serv-privilege.

python3 -I verification/tools/tests/test_serv_privilege_probe.py
"""

import gzip
import importlib.util
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EXPORT_PATH = (
    REPO_ROOT
    / "verification"
    / "probes"
    / "serv-privilege"
    / "export_privilege_probe.py"
)
RUNNER_PATH = (
    REPO_ROOT / "verification" / "probes" / "serv-privilege" / "run_privilege_probe.py"
)
RECORDS_DIR = REPO_ROOT / "verification" / "records" / "serv-privilege"


def load_module(path: Path, name: str):
    if not path.is_file():
        raise FileNotFoundError(f"missing module: {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_exporter():
    return load_module(EXPORT_PATH, "export_privilege_probe")


def load_runner():
    return load_module(RUNNER_PATH, "run_privilege_probe")


class ServPrivilegeProbeTests(unittest.TestCase):
    def test_rvtest_case_macros_selection(self):
        runner = load_runner()
        with tempfile.TemporaryDirectory() as tmp:
            p_jalr1 = Path(tmp) / "misalign1-jalr-01.S"
            p_jalr1.write_text(
                'RVTEST_CASE(0,"//check ISA:=regex(.*32.*);check ISA:=regex(.*I.*);def TEST_CASE_1=True;",misalign1-jalr)\n'
            )
            self.assertEqual(runner.rvtest_case_macros(p_jalr1), ["-DTEST_CASE_1=True"])

            p_jal = Path(tmp) / "misalign-jal-01.S"
            p_jal.write_text(
                'RVTEST_CASE(0,"//check ISA:=regex(.*32.*);check ISA:=regex(.*I.*C.*); def rvtest_mtrap_routine=True;def TEST_CASE_1=True;",misalign-jal)\n'
                'RVTEST_CASE(1,"//check ISA:=regex(.*32.*);check ISA:=regex(.*I.*Zicsr.*); check ISA:=regex(^[^C]+$); def rvtest_mtrap_routine=True;def TEST_CASE_1=True;",misalign-jal)\n'
            )
            self.assertEqual(
                runner.rvtest_case_macros(p_jal),
                ["-Drvtest_mtrap_routine=True", "-DTEST_CASE_1=True"],
            )

            p_lw = Path(tmp) / "misalign-lw-01.S"
            p_lw.write_text(
                'RVTEST_CASE(0,"//check ISA:=regex(.*32.*);check ISA:=regex(.*I.*); check hw_data_misaligned_support:=True; def rvtest_mtrap_routine=True;def TEST_CASE_1=True;",misalign-lw)\n'
                'RVTEST_CASE(1,"//check ISA:=regex(.*32.*);check ISA:=regex(.*I.*Zicsr.*); check hw_data_misaligned_support:=False; def rvtest_mtrap_routine=True;def TEST_CASE_1=True;",misalign-lw)\n'
            )
            self.assertEqual(
                runner.rvtest_case_macros(p_lw),
                ["-Drvtest_mtrap_routine=True", "-DTEST_CASE_1=True"],
            )

    def test_first_diff_offsets(self):
        mod = load_exporter()
        sail = ["6f5ca309", "00000002", "6f5ca309", "000008d3", "00000000"]
        serv = ["6f5ca309", "00000002", "6f5ca309", "000008db", "00000000"]
        self.assertIsNone(mod.first_diff(sail, sail))
        self.assertEqual(mod.first_diff(serv, sail), (3, 12, "000008db", "000008d3"))
        self.assertEqual(mod.first_diff([], sail), (0, 0, "<empty>", "6f5ca309"))

    def test_parse_trap_records_handles_16b_and_24b_strides(self):
        mod = load_exporter()
        sail_words = [
            "6f5ca309",
            "0000006e",
            "6f5ca309",
            "000008d3",
            "00000000",
            "0000008c",
            "00000296",
            "000008d3",
            "00000000",
            "0000009c",
            "000002c6",
            "000008d3",
            "00000002",
            "00000294",
            "00000000",
            "000008d3",
            "00000000",
            "000002c0",
            "000002c6",
            "deadbeef",
            "deadbeef",
            "6f5ca309",
        ]
        serv_words = [
            "6f5ca309",
            "0000006e",
            "6f5ca309",
            "000008db",
            "00000000",
            "0000008c",
            "00000296",
            "deadbeef",
            "deadbeef",
            "000008db",
            "00000000",
            "0000009c",
            "000002c6",
            "deadbeef",
            "deadbeef",
            "000008db",
            "00000000",
            "000002c0",
            "000002c6",
            "deadbeef",
            "deadbeef",
            "6f5ca309",
        ]
        sail_traps = mod.parse_trap_records(sail_words, 3, 21)
        serv_traps = mod.parse_trap_records(serv_words, 3, 21)
        self.assertEqual(len(sail_traps), 4)
        self.assertEqual(len(serv_traps), 3)
        self.assertEqual(
            sail_traps[2], ("000008d3", "00000002", "00000294", "00000000")
        )
        self.assertEqual(
            serv_traps[2], ("000008db", "00000000", "000002c0", "000002c6")
        )

        cause_both = mod.classify_divergence("000005c0", serv_traps, sail_traps)
        self.assertIn("misa(0x301)->mtvec(0x305)", cause_both)
        self.assertIn("illegal-instruction", cause_both)

        lw_sail = [("000008d3", "00000004", "00000040", "00000009")]
        lw_serv = [("000008db", "00000004", "00000040", "00000009")]
        cause_alias_only = mod.classify_divergence("00000380", lw_serv, lw_sail)
        self.assertIn("misa(0x301)->mtvec(0x305)", cause_alias_only)
        self.assertNotIn("illegal-instruction", cause_alias_only)

        jal_align8_serv = [
            ("000008d3", "00000000", "0000008c", "00000296"),
            ("000008d3", "00000000", "0000009c", "000002c6"),
            ("000008d3", "00000000", "000002c0", "000002c6"),
        ]
        cause_illegal_only = mod.classify_divergence(
            "00000600", jal_align8_serv, sail_traps
        )
        self.assertNotIn("misa(0x301)->mtvec(0x305)", cause_illegal_only)
        self.assertIn("illegal-instruction", cause_illegal_only)

    def test_export_all_deterministic_gzip_and_tables(self):
        mod = load_exporter()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            priv_src = root / "arch/riscv-test-suite/rv32i_m/privilege/src"
            priv_src.mkdir(parents=True)
            (priv_src / "misalign2-jalr-01.S").write_text("")

            env_specs = [
                ("stock", "stock.tsv", "cases-stock"),
                ("diag-no-mip", "diag-no-mip.tsv", "cases-diag-no-mip"),
            ]
            ref_words = [
                "6f5ca309",
                "00000002",
                "6f5ca309",
                "000008d3",
                "00000000",
                "00000060",
                "00000076",
                "deadbeef",
            ]
            diag_words = [
                "6f5ca309",
                "00000002",
                "6f5ca309",
                "000008db",
                "00000000",
                "00000060",
                "00000076",
                "deadbeef",
            ]

            for env, table, cases_dir in env_specs:
                cdir = root / cases_dir / "misalign2-jalr-01"
                cdir.mkdir(parents=True)
                (root / table).write_text("misalign2-jalr-01\t32\tabcd\n")
                (cdir / "ref.sig").write_text("\n".join(ref_words) + "\n")
                (cdir / "dut.elf").write_text("stub")
                (cdir / "sail.elf").write_text("stub")
                if env == "stock":
                    (cdir / "dut1.sig").write_text("")
                    (cdir / "dut1.log").write_text("Timeout\n")
                else:
                    (cdir / "dut1.sig").write_text("\n".join(diag_words) + "\n")
                    (cdir / "dut1.log").write_text("Test complete at 100\n")

            def fake_nm(elf_path):
                if str(elf_path).endswith("sail.elf"):
                    return "80003110 D begin_signature\n80003130 D end_signature\n"
                return (
                    "00000380 T Mtrampoline\n"
                    "00002000 D begin_signature\n"
                    "0000200c d mtrap_sigptr\n"
                    "0000201c d tsig_end_canary\n"
                    "00002020 D end_signature\n"
                )

            mod.export_all(root, env_specs=env_specs, nm_runner=fake_nm)
            gz_bytes = (root / "signatures.tsv.gz").read_bytes()
            mtime = struct.unpack("<I", gz_bytes[4:8])[0]
            self.assertEqual(mtime, 0)

            isa_lines = (root / "isa.tsv").read_text().splitlines()
            self.assertEqual(len(isa_lines), 3)
            self.assertTrue(isa_lines[1].endswith("\tn/a\ttimeout"))
            self.assertTrue(isa_lines[2].endswith("\tn/a\tmismatch"))

            div_lines = (root / "divergences.tsv").read_text().splitlines()
            self.assertEqual(len(div_lines), 2)
            cols = div_lines[1].split("\t")
            self.assertEqual(
                cols[:7],
                [
                    "diag-no-mip",
                    "misalign2-jalr-01",
                    "00000380",
                    "1",
                    "3",
                    "12",
                    "000008db",
                ],
            )
            self.assertEqual(cols[7], "000008d3")

    def test_replay_compares_archive_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            generated = Path(tmp)
            archived = generated / "archived"
            archived.mkdir()
            for directory in (generated, archived):
                (directory / "isa.tsv").write_text("isa\n")
                (directory / "divergences.tsv").write_text("divergences\n")

            payload = b"signature words\n"
            signature = gzip.compress(payload, mtime=0)
            (generated / "signatures.tsv.gz").write_bytes(signature)
            compare = ["bash", RUNNER_PATH.with_name("compare_record.sh"), archived]
            for case, data, expected_status in (
                ("identical", signature, 0),
                ("missing trailer", signature[:-8], 1),
                ("different timestamp", gzip.compress(payload, mtime=1), 1),
            ):
                with self.subTest(case=case):
                    (archived / "signatures.tsv.gz").write_bytes(data)
                    result = subprocess.run(
                        compare,
                        cwd=generated,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, expected_status, result.stderr)
                    self.assertEqual(
                        "REPRODUCED" in result.stdout, expected_status == 0
                    )

    def test_committed_serv_privilege_records_if_present(self):
        if not RECORDS_DIR.is_dir():
            return
        recs = sorted(p for p in RECORDS_DIR.iterdir() if p.is_dir())
        self.assertGreaterEqual(len(recs), 1)
        latest = recs[-1]
        isa_rows = [
            line.split("\t")
            for line in (latest / "isa.tsv").read_text().splitlines()[1:]
        ]
        by_env = {}
        for r in isa_rows:
            by_env.setdefault(r[0], []).append(r)
        self.assertEqual(
            set(by_env),
            {"stock", "stock-rvtest-case", "diag-no-mip", "diag-no-mip-mtvec-align8"},
        )
        # Stock: 55 cases (39 I+Zifencei match, 16 privilege timeout)
        self.assertEqual(len(by_env["stock"]), 55)
        self.assertEqual(sum(1 for r in by_env["stock"] if r[8] == "match"), 39)
        self.assertEqual(sum(1 for r in by_env["stock"] if r[8] == "timeout"), 16)
        # stock-rvtest-case: 1 match (misalign1-jalr-01), 15 timeout
        self.assertEqual(len(by_env["stock-rvtest-case"]), 16)
        self.assertEqual(
            sum(1 for r in by_env["stock-rvtest-case"] if r[8] == "match"), 1
        )
        self.assertEqual(
            sum(1 for r in by_env["stock-rvtest-case"] if r[8] == "timeout"), 15
        )
        # diag-no-mip: 13 match, 3 mismatch
        self.assertEqual(len(by_env["diag-no-mip"]), 16)
        self.assertEqual(sum(1 for r in by_env["diag-no-mip"] if r[8] == "match"), 13)
        self.assertEqual(sum(1 for r in by_env["diag-no-mip"] if r[8] == "mismatch"), 3)
        # diag-no-mip-mtvec-align8: 15 match, 1 mismatch (misalign-jal-01)
        self.assertEqual(len(by_env["diag-no-mip-mtvec-align8"]), 16)
        self.assertEqual(
            sum(1 for r in by_env["diag-no-mip-mtvec-align8"] if r[8] == "match"), 15
        )
        self.assertEqual(
            sum(1 for r in by_env["diag-no-mip-mtvec-align8"] if r[8] == "mismatch"), 1
        )

        # Verify empty stock privilege SERV signatures are retained and non-empty diag signatures exist
        with gzip.open(latest / "signatures.tsv.gz", "rt", encoding="utf-8") as f:
            sig_rows = [
                line.rstrip("\n").split("\t") for line in f.read().splitlines()[1:]
            ]
        sig_map = {(r[0], r[1], r[2]): (r[3] if len(r) > 3 else "") for r in sig_rows}
        self.assertEqual(sig_map[("stock", "ecall", "SERV-CSR1")], "")
        self.assertTrue(len(sig_map[("stock", "ecall", "SAIL")].split()) == 8)
        self.assertEqual(
            sig_map[("diag-no-mip", "ecall", "SERV-CSR1")],
            sig_map[("diag-no-mip", "ecall", "SAIL")],
        )

        # Verify exact first-differing words in divergences.tsv
        div_rows = {
            (r[0], r[1]): r
            for r in (
                line.split("\t")
                for line in (latest / "divergences.tsv").read_text().splitlines()[1:]
            )
        }
        self.assertEqual(
            div_rows[("diag-no-mip", "misalign-jal-01")][4:8],
            ["3", "12", "000008db", "000008d3"],
        )
        self.assertEqual(
            div_rows[("diag-no-mip", "misalign2-jalr-01")][4:8],
            ["3", "12", "000008db", "000008d3"],
        )
        self.assertEqual(
            div_rows[("diag-no-mip", "misalign-lw-01")][4:8],
            ["5", "20", "000008db", "000008d3"],
        )
        self.assertEqual(
            div_rows[("diag-no-mip-mtvec-align8", "misalign-jal-01")][4:8],
            ["12", "48", "00000000", "00000002"],
        )


if __name__ == "__main__":
    unittest.main()
