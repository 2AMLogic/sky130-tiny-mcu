#!/usr/bin/env python3
"""Check cocotb results, optionally requiring a full suite or an assertion.

cocotb's Makefile can exit 0 after a failing test, so the verdict is read
from the results file."""
import argparse
import sys
import xml.etree.ElementTree as ET


def matches_outcome(case, require_run, expected_assertion):
    if case.find("error") is not None or (require_run and case.find("skipped") is not None):
        return False
    failures = case.findall("failure")
    if expected_assertion is None:
        return not failures
    return (len(failures) == 1 and failures[0].get("error_type") == "AssertionError"
            and failures[0].get("error_msg", "").startswith(expected_assertion))


def main(path: str, expected_cases=None, expected_assertion=None) -> int:
    try:
        cases = list(ET.parse(path).getroot().iter("testcase"))
    except (OSError, ET.ParseError) as e:
        print(f"no readable results: {e}", file=sys.stderr)
        return 1
    names = [case.get("name", "<unnamed>") for case in cases]
    if expected_cases and sorted(names) != sorted(expected_cases):
        print(f"expected cases {expected_cases}, found {names}", file=sys.stderr)
        return 1
    require_run = bool(expected_cases or expected_assertion)
    bad = [name for name, case in zip(names, cases)
           if not matches_outcome(case, require_run, expected_assertion)]
    print(f"{len(cases)} test(s), {len(bad)} unexpected outcome(s) {' '.join(bad)}".rstrip())
    return 0 if cases and not bad else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml")
    parser.add_argument("--cases", nargs="+", help="require each named case to run exactly once")
    parser.add_argument("--expect-assertion",
                        help="require each case to fail with an AssertionError starting with this text")
    args = parser.parse_args()
    sys.exit(main(args.xml, args.cases, args.expect_assertion))
