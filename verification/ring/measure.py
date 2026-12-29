#!/usr/bin/env python3
"""Reduce klt's tap waveforms to VDD/2 edges and full-cycle measurements."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from prepare import (INV, NOMINAL, RELEASE_NS, ROOT, SETTLE_NS, STAGES, STOP_NS,
                     WIRE_FF, case_id, cases, pinned_revision)

OUTPUTS = ("tap.dat", "pdk-sources.txt")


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
        low_rail = -0.1 * vdd <= lo <= hi <= 0.1 * vdd
        high_rail = 0.9 * vdd <= lo <= hi <= 1.1 * vdd
        quiet = not window and (low_rail or high_rail)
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
    if settled:
        # A pulse cut off by a window boundary may be short, but a longer one
        # than a settled pulse means the clock stopped or restarted.
        first, last = window[0], window[-1]
        settled = (first[0] - SETTLE_NS <= 1.02 * min(high if first[1] == "fall" else low)
                   and STOP_NS - last[0] <= 1.02 * min(high if last[1] == "rise" else low))
    if startup is None or startup > SETTLE_NS:
        status = "startup_timeout"
    else:
        status = "settled" if settled else "unsettled"
    return dict(result, status=status)


def read_json(path):
    return json.loads(path.read_text())


def read_report(path):
    try:
        report = read_json(path)
        if not isinstance(report, dict):
            raise ValueError(f"{path}: expected a JSON object")
        return report
    except (OSError, ValueError) as exc:
        return {"error": str(exc)}


def artifact_dirs(report):
    """Where one klt report's unit files may be, most specific first."""
    outdir = report.get("outdir")
    if isinstance(outdir, dict):
        outdir = ROOT / outdir["path"] if outdir.get("path") else None
    fallback = report["fallback_dir"]
    return [Path(outdir), fallback] if outdir else [fallback]


def completion_digests(directory, unit):
    """Read an older worker's digests after matching its execution metadata."""
    record = read_json(directory / "unit.json")
    completed = record["result"]
    identity = ("id", "status", "deck_sha256", "engine_version", "exit_code", "duration_s")
    if (record["record_version"] != 1 or completed["duration_s"] is None
            or any(completed[field] != unit[field] for field in identity)):
        raise ValueError("completion record does not match the selected attempt")
    return record["output_sha256"]


def attempt_directory(unit, report):
    """The directory holding the files this attempt's unit entry describes."""
    dirs = artifact_dirs(report)
    name = unit["id"]
    if "output_sha256" not in unit:  # Older reports may have only the artifact path.
        return dirs[0] / name
    digests = unit["output_sha256"]
    if not isinstance(digests, dict):
        raise ValueError("expected an output digest map")
    unknown = any(digests.get(output) is None for output in OUTPUTS)
    # A retry may reuse the grid's output directory when its report identifies
    # the bytes directly. A worker record found there could be from another run.
    if not unknown and "shared_dir" in report:
        dirs.append(report["shared_dir"])
    errors = []
    for base in dict.fromkeys(dirs):
        directory = base / name
        try:
            expected = completion_digests(directory, unit) if unknown else digests
            for output in OUTPUTS:
                digest = expected[output]
                if (digests.get(output) not in (None, digest)
                        or hashlib.sha256((directory / output).read_bytes()).hexdigest() != digest):
                    raise ValueError(f"{output}: output digest mismatch")
            return directory
        except (OSError, KeyError, TypeError, ValueError) as exc:
            errors.append(f"{directory}: {exc}")
    raise ValueError("could not verify attempt artifacts: " + "; ".join(errors))


def single_unit(report):
    units = report.get("units")
    if isinstance(units, list) and len(units) == 1 and isinstance(units[0], dict):
        return units[0]
    return {}


def measure(work, name, case, report, writer):
    unit = single_unit(report)
    if not unit:
        raise ValueError("expected exactly one simulation unit")
    expected = hashlib.sha256((work / name / "ring.spice").read_bytes()).hexdigest()
    if unit["id"] != name:
        raise ValueError("wrong simulation unit")
    result = dict(engine_version=unit["engine_version"], deck_sha256=unit["deck_sha256"])
    if unit["status"] != "pass":
        return dict(result, status=unit["status"], diagnostics=unit["diagnostics"])
    if expected != unit["deck_sha256"] or unit["missing_outputs"]:
        raise ValueError("deck identity mismatch or missing outputs")
    directory = attempt_directory(unit, report)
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


def grid_reports(work, data, planned, reruns=()):
    """Split the grid results into one single-unit report per case.

    `data` is either the combined deck-list report or a `--batch-set` manifest
    of per-case reports. `reruns` holds (path, report) pairs. A rerun replaces
    a case only when the grid run did not pass it; a rerun without a unit
    reports its error against the case named by its file.
    """
    grid = {}

    def add(name, report, fallback_dir):
        if name in grid:
            raise ValueError(f"duplicate case {name}")
        grid[name] = {**report, "fallback_dir": fallback_dir}

    if "requests" in data:
        for entry in data["requests"]:
            name = Path(entry["request"]).parent.name
            if entry.get("report"):
                path = Path(entry["report"])
                add(name, read_report(path), path.parent)
            else:
                add(name, entry, work / "output")
    else:
        for unit in data.get("units", []):
            add(unit["id"], {**data, "units": [unit]}, work / "output")
    reports = {**dict.fromkeys(planned, {"error": data.get("error")}), **grid}
    for path, rerun in reruns:
        unit_id = single_unit(rerun).get("id")
        name = unit_id or path.stem.removeprefix("rerun-")
        original = single_unit(grid.get(name, {}))
        if original.get("id") == name and original.get("status") == "pass":
            continue
        if unit_id:
            reports[name] = {**rerun, "fallback_dir": work / path.stem,
                             "shared_dir": work / "output"}
        else:
            if name not in planned:
                raise ValueError(f"{path.name} has no unit and names no case")
            reports[name] = {"error": {"rerun": path.name,
                                       "error": rerun.get("error") or "no unit report"}}
    return reports


def summarize(work, debug_pair):
    nominal = case_id(NOMINAL, WIRE_FF, STAGES, INV)
    control = case_id(NOMINAL, WIRE_FF, STAGES + 1, INV)
    planned = [nominal, control] if debug_pair else [case_id(*case) for case in cases()]
    manifest = read_json(work / "cases.json")
    if debug_pair:
        reports = {nominal: read_report(work / "nominal.json"),
                   control: read_report(work / "control.json")}
        for report in reports.values():
            report["fallback_dir"] = work / "output"
    else:
        reruns = [(path, read_report(path)) for path in sorted(work.glob("rerun-*.json"))]
        reports = grid_reports(work, read_report(work / "grid.json"), planned, reruns)
    results = {}
    with (work / "edges.csv").open("w", newline="") as csvfile:
        writer = csv.writer(csvfile, lineterminator="\n")
        writer.writerow(["case", "time_ns", "edge", "preceding_extremum_V"])
        for name in planned:
            report = reports[name]
            case = manifest[name]
            if "units" in report:
                try:
                    value = measure(work, name, case, report, writer)
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    value = dict(status="invalid_evidence", reason=str(exc))
            else:
                value = dict(status="not_run", reason=report.get("error") or "no unit report")
            total_area = round(case["ring_area_um2"] + case["tap_area_um2"], 4)
            results[name] = {**case, "total_cell_area_um2": total_area, **value}
    (work / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    for name, result in results.items():
        print(name, result["status"])
    return (all(result["status"] in ("settled", "quiet_control") for result in results.values())
            and results[nominal].get("nominal_period_met", False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--debug-pair", action="store_true",
                        help="grade nominal.json and the matched control.json; default: grid.json")
    args = parser.parse_args()
    raise SystemExit(0 if summarize(args.work, args.debug_pair) else 1)
