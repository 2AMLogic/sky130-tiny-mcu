"""Topology and waveform regressions for the standalone physical ring bench."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ring"))
import check_netlist
import measure


def three_stage_ring():
    cells = {
        str(i): {"type": check_netlist.INV, "connections": {"A": [i], "Y": [(i + 1) % 3]}}
        for i in range(3)
    }
    cells["buffer"] = {"type": check_netlist.BUF, "connections": {"A": [2], "X": [3]}}
    return {"ports": {"clk": {"direction": "output", "bits": [3]}}, "cells": cells}


class RingTopology(unittest.TestCase):
    def test_count_and_closed_feedback(self):
        module = three_stage_ring()
        check_netlist.check(module, 3)
        with self.assertRaises(ValueError):
            check_netlist.check(module, 5)
        module["cells"]["1"]["connections"]["Y"] = [99]
        with self.assertRaises(ValueError):
            check_netlist.check(module, 3)

    def test_two_cycles_and_disconnected_buffer(self):
        module = three_stage_ring()
        module["cells"]["0"]["connections"]["Y"] = [0]
        module["cells"]["2"]["connections"]["Y"] = [1]
        with self.assertRaises(ValueError):
            check_netlist.check(module, 3)
        module = three_stage_ring()
        module["cells"]["buffer"]["connections"]["A"] = [99]
        with self.assertRaises(ValueError):
            check_netlist.check(module, 3)


class RingMeasurement(unittest.TestCase):
    def test_interpolates_both_crossings_and_rejects_truncated_waveform(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(measure, "STOP_NS", 0.02):
            path = Path(tmp) / "tap.dat"
            path.write_text("0 0\n1e-11 1.8\n2e-11 0\n")
            edges, _, _ = measure.crossings(path, 1.8)
            self.assertEqual(edges, [(0.005, "rise", 0.0), (0.015, "fall", 1.8)])
            path.write_text("0 0\n1e-11 1.8\n")
            with self.assertRaisesRegex(ValueError, "end of the observation"):
                measure.crossings(path, 1.8)

    def test_startup_and_measurement_use_different_windows(self):
        edges = []
        for t in range(67, 348, 20):
            edges.extend([(t, "rise", 0), (t + 7, "fall", 1.8)])
        result = measure.metrics(edges, 0, 1.8, 1.8, even=False)
        self.assertEqual(result["status"], "settled")
        self.assertEqual(result["startup_ns"], 67)
        self.assertEqual(result["complete_periods"], 11)
        self.assertEqual(result["period_max_ns"], 20)
        self.assertEqual(result["high_min_ns"], 7)
        self.assertEqual(result["low_max_ns"], 13)
        edges[-1] = (357, "fall", 1.8)
        self.assertEqual(measure.metrics(edges, 0, 1.8, 1.8, even=False)["status"], "unsettled")

    def test_stopped_or_late_clock_cannot_settle(self):
        def clock(start, stop):
            return [edge for t in range(start, stop, 20)
                    for edge in ((t, "rise", 0), (t + 10, "fall", 1.8))]

        def status(edges):
            return measure.metrics(edges, 0, 1.8, 1.8, even=False)["status"]

        # Normal partial pulses at both boundaries.
        self.assertEqual(status(clock(70, 360)), "settled")
        # Stops low, then stops high.
        self.assertEqual(status(clock(70, 200)), "unsettled")
        self.assertEqual(status(clock(70, 200)[:-1]), "unsettled")
        # Qualifies at startup, goes quiet, restarts late from low or high.
        self.assertEqual(status(clock(70, 110) + clock(270, 360)), "unsettled")
        self.assertEqual(status(clock(70, 110)[:-1] + clock(270, 360)[1:]), "unsettled")

    def test_no_edges_or_half_rail_chatter_cannot_qualify_a_clock(self):
        chatter = [(t, "rise" if i % 2 == 0 else "fall", 0.89 if i % 2 == 0 else 0.91)
                   for i, t in enumerate(range(70, 350, 5))]
        self.assertEqual(measure.metrics(chatter, 0.89, 0.91, 1.8, False)["status"], "startup_timeout")
        self.assertEqual(measure.metrics([], 0, 0, 1.8, False)["status"], "startup_timeout")
        self.assertEqual(measure.metrics([], 0, 0, 1.8, True)["status"], "quiet_control")
        self.assertEqual(measure.metrics([], 0.9, 0.9, 1.8, True)["status"], "control_failed")
        self.assertEqual(measure.metrics([], 3, 3, 1.8, True)["status"], "control_failed")
        self.assertEqual(measure.metrics(chatter, 0.89, 0.91, 1.8, True)["status"], "control_failed")


class RingGridReport(unittest.TestCase):
    def test_splits_units_reports_absent_cases_and_rejects_duplicates(self):
        data = {"units": [{"id": "a", "status": "pass"}]}
        reports = measure.grid_reports(Path("w"), data, ["a", "b"])
        self.assertEqual(reports["a"]["units"], data["units"])
        self.assertNotIn("units", reports["b"])
        data["units"] *= 2
        with self.assertRaisesRegex(ValueError, "duplicate case"):
            measure.grid_reports(Path("w"), data, ["a"])

    def test_rerun_replaces_only_a_case_that_did_not_pass(self):
        data = {"units": [{"id": "a", "status": "error"}]}
        rerun = {"units": [{"id": "a", "status": "pass"}]}
        reruns = [(Path("w/rerun-a.json"), rerun)]
        report = measure.grid_reports(Path("w"), data, ["a"], reruns)["a"]
        self.assertEqual(report["units"], rerun["units"])
        with self.assertRaisesRegex(ValueError, "rerun of a passing case"):
            measure.grid_reports(Path("w"), rerun, ["a"], reruns)


class RingSummary(unittest.TestCase):
    """Reduce real files for a two-case grid: one odd ring and its control."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        cases = [("tt_025C_1v80", 0.424, 739, check_netlist.INV),
                 ("tt_025C_1v80", 0.424, 740, check_netlist.INV)]
        self.odd, self.even = (measure.case_id(*case) for case in cases)
        for patcher in (patch.object(measure, "cases", lambda: cases),
                        patch.object(measure, "STOP_NS", 0.02),
                        patch.object(measure, "SETTLE_NS", 0.0),
                        patch("builtins.print")):
            patcher.start()
            self.addCleanup(patcher.stop)
        manifest = {}
        for name, case in zip((self.odd, self.even), cases):
            (self.work / name).mkdir()
            (self.work / name / "ring.spice").write_text(name)
            manifest[name] = dict(view=case[0], stages=case[2], vdd_V=1.8,
                                  ring_area_um2=1.0, tap_area_um2=1.0)
        self.write("cases.json", manifest)

    def write(self, name, data):
        (self.work / name).write_text(json.dumps(data))

    def unit(self, name, directory, level):
        """Write one attempt's artifacts and return its report entry."""
        files = {"tap.dat": f"0 {level}\n1e-11 {level}\n2e-11 {level}\n",
                 "pdk-sources.txt": f"open_pdks {measure.pinned_revision()}\n"}
        (self.work / directory / name).mkdir(parents=True, exist_ok=True)
        for output, text in files.items():
            (self.work / directory / name / output).write_text(text)
        return dict(id=name, status="pass", engine_version="47", missing_outputs=[],
                    deck_sha256=hashlib.sha256(name.encode()).hexdigest(),
                    output_sha256={output: hashlib.sha256(text.encode()).hexdigest()
                                   for output, text in files.items()})

    def statuses(self):
        self.assertFalse(measure.summarize(self.work, False))
        results = json.loads((self.work / "results.json").read_text())
        return {name: result["status"] for name, result in results.items()}

    def failed_grid(self):
        odd = self.unit(self.odd, "output", 0)
        stale = self.unit(self.even, "output", 0)  # A quiet, older trace.
        self.write("grid.json", {"units": [odd, {**stale, "status": "error",
                                                 "diagnostics": []}],
                                 "outdir": {"path": None, "scope": "external"}})

    def test_rerun_is_graded_from_its_own_waveform(self):
        for directory, outdir in (
                (f"rerun-{self.even}", {"path": None, "scope": "external"}),
                ("elsewhere", str(self.work / "elsewhere"))):
            self.failed_grid()
            unit = self.unit(self.even, directory, 0.9)
            self.write(f"rerun-{self.even}.json", {"units": [unit], "outdir": outdir})
            self.assertEqual(self.statuses()[self.even], "control_failed")

    def test_rerun_whose_files_are_elsewhere_is_invalid_evidence(self):
        self.failed_grid()
        unit = self.unit(self.even, "unnamed", 0.9)
        self.write(f"rerun-{self.even}.json", {"units": [unit]})
        self.assertEqual(self.statuses()[self.even], "invalid_evidence")

    def test_reads_batch_set_manifest(self):
        entries = []
        for name in (self.odd, self.even):
            unit = self.unit(name, f"set/{name}", 0)
            del unit["output_sha256"]  # As written by an older klt.
            report = self.work / "set" / name / "report.json"
            report.write_text(json.dumps({"units": [unit]}))
            entries.append({"request": f"{self.work}/{name}/request.json",
                            "report": str(report)})
        self.write("grid.json", {"requests": entries})
        self.assertEqual(self.statuses()[self.even], "quiet_control")

    def test_failed_rerun_is_reported_against_its_case_only(self):
        self.failed_grid()
        path = self.work / f"rerun-{self.even}.json"
        for text in (json.dumps({"error": {"message": "submit refused"}}), "", '{"units": []}'):
            path.write_text(text)
            statuses = self.statuses()
            self.assertEqual(statuses[self.even], "not_run")
            self.assertEqual(statuses[self.odd], "startup_timeout")
            results = json.loads((self.work / "results.json").read_text())
            self.assertEqual(results[self.even]["reason"]["rerun"], path.name)


if __name__ == "__main__":
    unittest.main()
