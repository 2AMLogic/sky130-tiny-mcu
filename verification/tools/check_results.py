#!/usr/bin/env python3
"""Exit 1 unless a cocotb results.xml holds at least one test and no failure.

cocotb's Makefile can exit 0 after a failing test, so the verdict is read
from the results file."""
import sys
import xml.etree.ElementTree as ET


def main(path: str) -> int:
    try:
        cases = list(ET.parse(path).getroot().iter("testcase"))
    except (OSError, ET.ParseError) as e:
        print(f"no readable results: {e}", file=sys.stderr)
        return 1
    bad = [c.get("name") for c in cases
           if c.find("failure") is not None or c.find("error") is not None]
    print(f"{len(cases)} test(s), {len(bad)} failed {' '.join(bad)}".rstrip())
    return 0 if cases and not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
