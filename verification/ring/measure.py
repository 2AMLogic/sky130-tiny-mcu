#!/usr/bin/env python3
"""Reduce klt's tap waveforms to VDD/2 edges and full-cycle measurements."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from prepare import (INV, NOMINAL, RELEASE_NS, SETTLE_NS, STAGES, STOP_NS,
                     WIRE_FF, case_id, cases, pinned_revision)


def crossings(path, vdd):
    """Return (ns, direction, preceding lobe extremum in V) at half-rail."""
    edges = []
    threshold = vdd / 2
    previous = None
    lo, hi = math.inf, -math.inf
    with path.open() as stream:
        for line in stream:
            time_s, value = map(float, line.split())
            t = time_s * 1e9
            if not (math.isfinite(t) and math.isfinite(value)):
                raise ValueError("non-finite waveform sample")
            if t >= SETTLE_NS:
                lo, hi = min(lo, value), max(hi, value)
            if previous is None:
                if t != 0:
                    raise ValueError("missing initial sample")
                extreme = value
            else:
                t0, v0 = previous
                if not 0 < t - t0 <= 0.01001:
                    raise ValueError("nonmonotonic or undersampled waveform")
                if (v0 >= threshold) != (value >= threshold):
                    at = t0 + (t - t0) * (threshold - v0) / (value - v0)
                    edges.append((at, "rise" if value >= threshold else "fall", extreme))
                    extreme = value
                elif value >= threshold:
                    extreme = max(extreme, value)
                else:
                    extreme = min(extreme, value)
            previous = t, value
    if previous is None or not math.isclose(previous[0], STOP_NS, abs_tol=1e-6):
        raise ValueError("transient did not reach the end of the observation window")
    return edges, lo, hi


def metrics(edges, lo, hi, vdd, even):
    window = [edge for edge in edges if SETTLE_NS <= edge[0] <= STOP_NS]
    result = dict(window_crossings=len(window), window_min_V=lo, window_max_V=hi)
    if even:
        quiet = not window and (lo >= 0.9 * vdd or hi <= 0.1 * vdd)
        return dict(result, status="quiet_control" if quiet else "control_failed")

    startup = next((rise[0] for rise, fall, following in zip(edges, edges[1:], edges[2:])
                    if rise[1] == "rise" and rise[0] >= RELEASE_NS
                    and fall[2] >= 0.9 * vdd and following[2] <= 0.1 * vdd), None)
    rises = [t for t, direction, _ in window if direction == "rise"]
    periods = [b - a for a, b in zip(rises, rises[1:])]
    high, low = [], []
    full_swing = True
    for (a, direction, _), (b, _, peak) in zip(window, window[1:]):
        if direction == "rise":
            high.append(b - a)
            full_swing &= peak >= 0.9 * vdd
        else:
            low.append(b - a)
            full_swing &= peak <= 0.1 * vdd
    result.update(startup_ns=startup, complete_periods=len(periods))
    settled = len(periods) >= 2 and full_swing
    for quantity, values in (("period", periods), ("high", high), ("low", low)):
        if values:
            result[quantity + "_min_ns"] = min(values)
            result[quantity + "_max_ns"] = max(values)
            settled &= max(values) <= 1.02 * min(values)
    if startup is None or startup > SETTLE_NS:
        status = "startup_timeout"
    else:
        status = "settled" if settled else "unsettled"
    return dict(result, status=status)


def read_json(path):
    return json.loads(path.read_text())


def measure(work, name, case, report, writer):
    unit, = report["units"]
    expected = hashlib.sha256((work / name / "ring.spice").read_bytes()).hexdigest()
    if unit["id"] != name:
        raise ValueError("wrong simulation unit")
    result = dict(engine_version=unit["engine_version"], deck_sha256=unit["deck_sha256"])
    if unit["status"] != "pass":
        return dict(result, status=unit["status"], diagnostics=unit["diagnostics"])
    if expected != unit["deck_sha256"] or unit["missing_outputs"]:
        raise ValueError("deck identity mismatch or missing outputs")
    directory = Path(report["outdir"]) / name
    stamp = (directory / "pdk-sources.txt").read_text().splitlines()
    # Read the executing host's stamp, including for a batch simulation.
    revision, = [line.split()[1] for line in stamp if line.startswith("open_pdks ")]
    if revision != pinned_revision():
        raise ValueError(f"unexpected executing PDK revision {revision}")
    edges, lo, hi = crossings(directory / "tap.dat", case["vdd_V"])
    writer.writerows((name, f"{t:.9f}", direction, f"{peak:.9f}") for t, direction, peak in edges)
    result["pdk_revision"] = revision
    result.update(metrics(edges, lo, hi, case["vdd_V"], case["stages"] % 2 == 0))
    if case["view"] == NOMINAL and result["status"] == "settled":
        result["nominal_period_met"] = result["period_max_ns"] <= 62.5
    return result


def summarize(work, report_path, nominal_only):
    data = read_json(report_path)
    nominal = case_id(NOMINAL, WIRE_FF, STAGES, INV)
    planned = [nominal] if nominal_only else [case_id(*case) for case in cases()]
    manifest = read_json(work / "cases.json")
    if nominal_only:
        reports = {nominal: data}
    else:
        reports = {}
        for entry in data.get("requests", []):
            name = Path(entry["request"]).parent.name
            if name in reports:
                raise ValueError(f"duplicate case {name}")
            try:
                reports[name] = read_json(Path(entry["report"])) if entry["report"] else entry
            except (OSError, ValueError) as exc:
                reports[name] = {"error": str(exc)}
    results = {}
    with (work / "edges.csv").open("w", newline="") as csvfile:
        writer = csv.writer(csvfile, lineterminator="\n")
        writer.writerow(["case", "time_ns", "edge", "preceding_extremum_V"])
        for name in planned:
            report = reports.get(name, {"error": data.get("error")})
            case = manifest[name]
            if "units" in report:
                try:
                    value = measure(work, name, case, report, writer)
                except (OSError, KeyError, ValueError) as exc:
                    value = dict(status="invalid_evidence", reason=str(exc))
            else:
                value = dict(status="not_run", reason=report.get("error") or "no unit report")
            results[name] = {**case, **value}
    (work / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    for name, result in results.items():
        print(name, result["status"])
    return (all(result["status"] in ("settled", "quiet_control") for result in results.values())
            and results[nominal].get("nominal_period_met", False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--nominal-only", action="store_true", help="grade the single loaded TT debug run")
    args = parser.parse_args()
    raise SystemExit(0 if summarize(args.work, args.report, args.nominal_only) else 1)
