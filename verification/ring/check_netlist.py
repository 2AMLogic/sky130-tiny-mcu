#!/usr/bin/env python3
"""Check a synthesized Yosys JSON ring, independent of instance and net names."""
import argparse
import json
from pathlib import Path

INV = "sky130_fd_sc_hd__inv_1"
BUF = "sky130_fd_sc_hd__buf_1"


def bit(pins, name):
    bits = pins.get(name, [])
    if len(bits) != 1 or type(bits[0]) is not int:
        raise ValueError(f"{name} must connect to one signal bit")
    return bits[0]


def check(module, count):
    if count < 3 or count % 2 == 0:
        raise ValueError("expected an odd stage count >= 3")
    ports = module["ports"]
    if set(ports) != {"clk"} or ports["clk"]["direction"] != "output":
        raise ValueError("expected one output port, clk")
    clk = bit({"clk": ports["clk"]["bits"]}, "clk")
    successor = {}
    tap = None
    for name, cell in module["cells"].items():
        pins = cell["connections"]
        src = bit(pins, "A")
        if cell["type"] == INV and set(pins) == {"A", "Y"}:
            if src in successor:
                raise ValueError(f"two inverter inputs on net {src}")
            successor[src] = bit(pins, "Y")
        elif cell["type"] == BUF and set(pins) == {"A", "X"}:
            if tap is not None or bit(pins, "X") != clk:
                raise ValueError("expected one tap buffer driving clk")
            tap = src
        else:
            raise ValueError(f"unexpected cell or pins on {name}")

    if len(successor) != count or tap not in successor or clk in successor:
        raise ValueError(f"expected {count} inverters and a distinct buffered tap")
    seen = set()
    node = tap
    while node in successor and node not in seen:
        seen.add(node)
        node = successor[node]
    if node != tap or len(seen) != count:
        raise ValueError(f"feedback does not traverse all {count} stages from the tap")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("stages", type=int)
    args = parser.parse_args()
    try:
        check(json.loads(args.netlist.read_text())["modules"]["ring_oscillator"], args.stages)
    except (KeyError, ValueError) as exc:
        parser.exit(1, f"ring check failed: {exc}\n")
    print(f"one closed loop of {args.stages} inverters and one buffered clk")
