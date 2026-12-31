"""Regression tests for MCU suite results and their recording paths."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import record_mcu

CHECK = TOOLS / "check_results.py"
MISMATCH = "RAM image mismatch at byte 111:"
FAILURE = f'<failure error_type="AssertionError" error_msg="{MISMATCH} got 0x5a, want 0xa5"/>'


class SuiteOutcomes(unittest.TestCase):
    def check(self, cases, *args):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "results.xml"
            xml.write_text("<testsuite>" + "".join(
                f'<testcase name="{name}">{result}</testcase>' for name, result in cases
            ) + "</testsuite>")
            return subprocess.run(
                [sys.executable, "-I", str(CHECK), str(xml), "--cases", "spi", "uart", *args],
                capture_output=True, text=True)

    def test_requires_every_positive_to_run_and_pass(self):
        self.assertEqual(self.check([("uart", ""), ("spi", "")]).returncode, 0)
        for result in ("<skipped/>", "<error/>", FAILURE):
            with self.subTest(result=result):
                run = self.check([("spi", ""), ("uart", result)])
                self.assertEqual(run.returncode, 1)
                self.assertIn("uart", run.stdout)

    def test_case_list_must_match_exactly_once(self):
        for names in [("spi",), ("spi", "spi"), ("spi", "uart", "other")]:
            with self.subTest(names=names):
                self.assertEqual(self.check([(name, "") for name in names]).returncode, 1)

    def test_every_negative_requires_the_expected_assertion(self):
        args = ("--expect-assertion", MISMATCH)
        self.assertEqual(self.check([("spi", FAILURE), ("uart", FAILURE)], *args).returncode, 0)
        for result in ("", "<skipped/>", "<error/>", FAILURE.replace("111:", "11:"),
                       FAILURE.replace("AssertionError", "SimTimeoutError")):
            with self.subTest(result=result):
                run = self.check([("spi", FAILURE), ("uart", result)], *args)
                self.assertEqual(run.returncode, 1)
                self.assertIn("uart", run.stdout)


class RecordingPaths(unittest.TestCase):
    def test_archives_current_make_outputs_with_mcu_build_overridden(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            verification = root / "verification"
            for name in ("mcu", "mcu-negative"):
                stale = verification / "sim_build" / name
                stale.mkdir(parents=True)
                for file in ("results.xml", "mcu.log"):
                    (stale / file).write_text("stale")

            # Stand in for the two simulator recipes, preserving Make's path handling.
            (verification / "Makefile").write_text(
                "mcu-negative: suffix := -negative\n"
                "mcu mcu-negative:\n"
                '\t@mkdir -p "$(MCU_BUILD)$(suffix)"\n'
                '\t@echo "$@ xml" > "$(MCU_BUILD)$(suffix)/results.xml"\n'
                '\t@echo "$@ log" > "$(MCU_BUILD)$(suffix)/mcu.log"\n')
            with patch.object(record_mcu, "ROOT", root), patch.dict(
                    os.environ, MCU_BUILD=str(root / "override")):
                artifacts = record_mcu.simulate()
            self.assertEqual(artifacts["results.xml"], "mcu xml\n")
            self.assertEqual(artifacts["sim.log.txt"], "mcu log\n")
            self.assertEqual(artifacts["negative-results.xml"], "mcu-negative xml\n")
            self.assertTrue(artifacts["negative.log.txt"].startswith("mcu-negative log\n"))
