# Single runner entry point for the cocotb + Icarus harness.
#
#   make -C verification smoke        harness smoke test on tests/smoke/ (a
#                                     trivial counter DUT, not design RTL),
#                                     recorded under records/smoke/
#   make -C verification memory       RTL retention, memory bus and RF tests
#   make -C verification memory-mapped  same checks plus sky130 mapping and record
#   make -C verification periph       standalone timer/UART/GPIO tests on
#                                     ../rtl/ (recorded by tools/run_periph.py)
#   make -C verification flow-smoke   run the smoke DUT through the six
#                                     implementation-flow verbs (synthesize,
#                                     place-and-route, sta, drc, lvs, erc)
#                                     via the pinned klt, gated and recorded
#                                     under records/flow-smoke/. Toolchain
#                                     evidence on a smoke DUT only -- no
#                                     design claim, no block manifest.
#
# Copied by pattern from sky130-riscv-soc's verification/Makefile (source
# commit in verification/README.md), cut down to the targets this block
# needs. A new test directory under
# tests/<name>/ adds a target the same way.
# Needs cocotb (pinned in ../scripts/setup-env.sh) and iverilog on PATH.
# Fails, rather than skips, when either is missing.

SIM ?= icarus
export PYTHON_BIN ?= python3
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))

# Guards, stated once and used as a recipe line: every cocotb target starts
# with $(CHECK_COCOTB) and $(CHECK_IVERILOG). Fail, not skip.
define CHECK_COCOTB
@$(PYTHON_BIN) -c 'import cocotb' || { echo "cocotb not importable: see verification/README.md" >&2; exit 1; }
endef

define CHECK_IVERILOG
@command -v iverilog >/dev/null || { echo "iverilog not on PATH: see verification/README.md" >&2; exit 1; }
endef

SMOKE_BUILD := $(ROOT)/sim_build/smoke
SMOKE_LOG := $(SMOKE_BUILD)/smoke.log

# The recording step probes both tool versions before it creates anything
# under records/: a failed probe exits 1 and writes nothing, so the records
# tree never gains a directory with no provenance.json (lint_records.py
# rejects one, and the append-only rule makes hand-deleting it awkward).
.PHONY: smoke
smoke:
	$(CHECK_COCOTB)
	$(CHECK_IVERILOG)
	@mkdir -p $(SMOKE_BUILD)
	$(MAKE) -f $(ROOT)/cocotb.mk \
	    TESTDIR=$(ROOT)/tests/smoke TOPLEVEL=smoke MODULE=test_smoke \
	    VERILOG_SOURCES=$(ROOT)/tests/smoke/smoke.v \
	    COCOTB_RESULTS_FILE=$(SMOKE_BUILD)/results.xml \
	    SIM_BUILD=$(SMOKE_BUILD) >$(SMOKE_LOG) 2>&1 \
	    || { tail -40 $(SMOKE_LOG) >&2; exit 1; }
	@set -e; \
	cocotb_run=$$($(PYTHON_BIN) -c 'import cocotb;print(cocotb.__version__)' 2>/dev/null) \
	    || { echo "cannot probe the running cocotb version: not recording" >&2; exit 1; }; \
	iverilog_run=$$(iverilog -V 2>/dev/null | sed -n 's/^Icarus Verilog version \([^ ]*\) .*/\1/p'); \
	[ -n "$$iverilog_run" ] || { echo "cannot probe the running iverilog version: not recording" >&2; exit 1; }; \
	ts=$$(date -u +%Y%m%dT%H%M%SZ); sha=$$(git rev-parse HEAD); \
	while [ -e $(ROOT)/records/smoke/$${ts}-$${sha} ]; do sleep 1; ts=$$(date -u +%Y%m%dT%H%M%SZ); done; \
	rec=$(ROOT)/records/smoke/$${ts}-$${sha}; mkdir -p $$rec; \
	cp $(SMOKE_LOG) $$rec/smoke.log.txt; \
	cp $(SMOKE_BUILD)/results.xml $$rec/results.xml; \
	$(PYTHON_BIN) -c 'import json,sys; rec,sha,coc,iv=sys.argv[1:]; json.dump({"commit":sha,"pdk_revision":"n/a, no PDK used (RTL simulation only)","tool_versions":{"cocotb":coc,"iverilog":iv},"command":"make -C verification smoke"}, open(rec+"/provenance.json","w"), indent=2); print("record:", rec)' $$rec "$$sha" "$$cocotb_run" "$$iverilog_run"; \
	echo "smoke: PASS (record $$rec)"

# Reset sequence and boot loaders (rtl/boot/): simulation only, writes no
# record. `tools/record_boot.py` runs this plus synthesis and records both.
BOOT_BUILD := $(ROOT)/sim_build/boot
BOOT_RTL := $(addprefix $(ROOT)/../rtl/boot/,reset_sync.v boot_loader.v boot_pin_mux.v boot_top.v)

.PHONY: boot
boot:
	$(CHECK_COCOTB)
	$(CHECK_IVERILOG)
	@mkdir -p $(BOOT_BUILD)
	@rm -f $(BOOT_BUILD)/results.xml
	$(MAKE) -B -f $(ROOT)/cocotb.mk \
	    TESTDIR=$(ROOT)/tests/boot TOPLEVEL=tb_boot MODULE=test_boot \
	    VERILOG_SOURCES="$(BOOT_RTL) $(ROOT)/tests/boot/tb_boot.v" \
	    COCOTB_RESULTS_FILE=$(BOOT_BUILD)/results.xml \
	    SIM_BUILD=$(BOOT_BUILD) >$(BOOT_BUILD)/boot.log 2>&1 \
	    || { tail -60 $(BOOT_BUILD)/boot.log >&2; exit 1; }
	@$(PYTHON_BIN) $(ROOT)/tools/check_results.py $(BOOT_BUILD)/results.xml \
	    || { tail -60 $(BOOT_BUILD)/boot.log >&2; exit 1; }

# The implementation-flow smoke run: request-driven through the pinned klt
# (see ../flow/smoke/), gated on the six envelopes, recorded append-only.
# The guard is the flow pin check -- PDK revision, klt, Yosys, OpenROAD --
# which fails, never skips, on any mismatch or absence. run_flow_smoke.py
# runs `scripts/setup-env.sh --check-flow` itself, so the pins are verified
# once for both this target and a direct script invocation. It needs the
# cold-start venv active for the cocotb pin. Heavy tools run here, not in
# hosted CI (see README.md, "What CI runs").
.PHONY: flow-smoke
flow-smoke:
	@cd $(ROOT)/.. && $(PYTHON_BIN) -I verification/tools/run_flow_smoke.py

# Standalone peripheral tests (rtl/, issue #90). No record is written here;
# `python3 -I verification/tools/run_periph.py` runs this target plus the
# area synthesis and records both under records/periph/.
PERIPH_BUILD := $(ROOT)/sim_build/periph
RTL := $(abspath $(ROOT)/../rtl)

.PHONY: periph
periph:
	$(CHECK_COCOTB)
	$(CHECK_IVERILOG)
	@mkdir -p $(PERIPH_BUILD)
	@rm -f $(PERIPH_BUILD)/results.xml
	$(MAKE) -f $(ROOT)/cocotb.mk \
	    TESTDIR=$(ROOT)/tests/periph TOPLEVEL=tiny_periph MODULE=test_periph \
	    VERILOG_SOURCES="$(RTL)/tiny_periph.v $(RTL)/periph_timer.v $(RTL)/periph_uart.v $(RTL)/periph_gpio.v" \
	    COCOTB_HDL_TIMEUNIT=1ns COCOTB_HDL_TIMEPRECISION=100ps \
	    COCOTB_RESULTS_FILE=$(PERIPH_BUILD)/results.xml \
	    SIM_BUILD=$(PERIPH_BUILD)
	@! grep -q -E '<(failure|error)' $(PERIPH_BUILD)/results.xml

# The integrated MCU (../rtl/tiny_mcu.v), boot to firmware. The ring
# oscillator is replaced by a deterministic clock; SERV is the pinned checkout.
# `mcu` writes no record (tools/record_mcu.py does). MCU_CORRUPT_BYTE=N sends a
# wrong byte N against the fixed expected image and must fail.
MCU_TEST := $(ROOT)/tests/mcu
MCU_BUILD ?= $(ROOT)/sim_build/mcu
MCU_CASES := spi_boot_gpio uart_boot_gpio spi_boot_uart_tx uart_boot_uart_tx \
    spi_boot_guard uart_boot_guard
MCU_RTL = $(CORE_RTL) $(addprefix $(RTL)/,latch_ram.v mcu_memory.v tiny_periph.v \
    periph_timer.v periph_uart.v periph_gpio.v tiny_mcu.v) $(BOOT_RTL)

.PHONY: mcu mcu-negative
mcu: core-pin
	$(CHECK_COCOTB)
	$(CHECK_IVERILOG)
	@mkdir -p $(MCU_BUILD)
	@rm -f $(MCU_BUILD)/results.xml
	PYTHONPATH=$(ROOT)/tests/boot:$$PYTHONPATH $(MAKE) -B -f $(ROOT)/cocotb.mk SIM=icarus \
	    TESTDIR=$(MCU_TEST) TOPLEVEL=tb_mcu MODULE=test_mcu \
	    VERILOG_SOURCES="$(MCU_RTL) $(MCU_TEST)/ring_oscillator_sim.v $(MCU_TEST)/tb_mcu.v" \
	    COCOTB_HDL_TIMEUNIT=1ns COCOTB_HDL_TIMEPRECISION=1ps \
	    COCOTB_RESULTS_FILE=$(MCU_BUILD)/results.xml \
	    SIM_BUILD=$(MCU_BUILD) >$(MCU_BUILD)/mcu.log 2>&1 \
	    || { tail -60 $(MCU_BUILD)/mcu.log >&2; exit 1; }
	@$(PYTHON_BIN) $(ROOT)/tools/check_results.py $(MCU_BUILD)/results.xml --cases $(MCU_CASES) \
	    || { tail -60 $(MCU_BUILD)/mcu.log >&2; exit 1; }

# Negative control: each boot/workload must fail with the byte-111 mismatch.
mcu-negative: core-pin
	@mkdir -p $(MCU_BUILD)-negative
	@rm -f $(MCU_BUILD)-negative/results.xml $(MCU_BUILD)-negative/mcu.log
	@if $(MAKE) mcu MCU_BUILD=$(MCU_BUILD)-negative MCU_CORRUPT_BYTE=111 \
	    >$(MCU_BUILD)-negative/make.log 2>&1; then \
	    echo "mcu-negative: FAIL, the corrupted image passed" >&2; exit 1; fi
	@$(PYTHON_BIN) $(ROOT)/tools/check_results.py $(MCU_BUILD)-negative/results.xml \
	    --cases $(MCU_CASES) --expect-assertion 'RAM image mismatch at byte 111:' \
	    || { tail -60 $(MCU_BUILD)-negative/make.log >&2; exit 1; }
	@echo "mcu-negative: PASS (all six cases rejected byte 111)"

# All wrapper simulations compile the same verified sources and memory model.
CORE_TEST := $(ROOT)/tests/core
SERV := $(ROOT)/sim_build/serv
CORE_RTL = $(addprefix $(SERV)/,$(shell awk '/\.v$$/{print $$2}' $(ROOT)/../rtl/serv.sha256)) $(ROOT)/../rtl/tiny_mcu_core.v
CORE_BENCH = $(CORE_RTL) $(CORE_TEST)/core_tb.sv
ISA_BUILD := $(ROOT)/sim_build/core-isa

.PHONY: core-pin core-smoke core-isa
core-pin:
	@$(ROOT)/../scripts/fetch-core-dep.sh serv >&2

core-smoke: core-pin
	$(CHECK_COCOTB)
	$(CHECK_IVERILOG)
	$(MAKE) -f $(ROOT)/cocotb.mk SIM=icarus \
	    TESTDIR=$(CORE_TEST) TOPLEVEL=core_tb MODULE=test_core \
	    VERILOG_SOURCES="$(CORE_BENCH)" SIM_BUILD=$(ROOT)/sim_build/core-smoke \
	    COCOTB_PLUSARGS="+firmware=$(CORE_TEST)/program.hex +words=7"

core-isa: core-pin
	$(ROOT)/../scripts/fetch-core-dep.sh arch
	mkdir -p $(ISA_BUILD)
	verilator --binary --timing --timescale 1ns/1ps --top-module core_tb -GMEM_BYTES=2097152 \
	    --Mdir $(ISA_BUILD)/obj $(CORE_BENCH)
	$(PYTHON_BIN) -I $(CORE_TEST)/run_isa.py

# klt emits a JSON envelope on stdout and puts each netlist in its own .klt
# run directory. Keep the pin diagnostics on stderr for record capture.
# Use a short temporary path for the Yosys/ABC subprocess in long worktrees.
.PHONY: core-synth
core-synth: core-pin
	@cd $(ROOT)/.. && scripts/setup-env.sh --check-synth >&2 && \
	    klt=$$(scripts/setup-env.sh --klt-bin) && mkdir -p .klt && \
	    TMPDIR=.klt PDK_ROOT="$${PDK_ROOT:-$$HOME/.ciel}" $$klt synthesize --pdk sky130A --format json flow/core/synth.json

.PHONY: memory memory-mapped
memory memory-mapped: core-pin
	$(CHECK_COCOTB)
	$(CHECK_IVERILOG)
	@cd $(ROOT)/.. && bash verification/tests/memory/run.sh $@
