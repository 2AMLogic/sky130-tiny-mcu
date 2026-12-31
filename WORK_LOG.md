# Work Log

Chronological record of merged PRs and closed issues, maintained by the Guide role.
Older months rotate into `work_log/` (see the `## Archives` index).

## Archives

_None yet._

## Entries

### 2026-12-31

- **PR #102**: Integrate tiny_mcu top with a boot-to-firmware bench
- **Issue #101** (closed): Integrate core, memory, peripherals and boot into one tiny_mcu top with a boot-to-firmware bench

### 2026-12-29

- **PR #99**: Record the full boot-clock ring grid and pick the 739-stage candidate
- **PR #95**: Add the reset sequence and SPI/UART boot loaders
- **PR #96**: feat: share one sky130 latch RAM between firmware and registers
- **PR #98**: feat: add a SKY130 boot-clock ring and nominal SPICE evidence
- **PR #97**: Build the timer, UART and GPIO registers with tests
- **PR #94**: feat: integrate and verify the pinned SERV core wrapper
- **Issue #92** (closed): Design the ring oscillator and simulate its start-up and speed
- **Issue #91** (closed): Build the reset sequence and the SPI and UART boot loaders
- **Issue #89** (closed): Build the 256-byte latch memory shared by firmware and registers
- **Issue #90** (closed): Build the timer, UART and GPIO registers with tests
- **Issue #88** (closed): Bring in the pinned SERV core and run its tests from this repo

### 2026-12-28

- **PR #6**: spec: draft target table and seven decision records
- **Issue #70** (closed): README and spec index still describe the target spec as proposed after row 1/2-base ratification
- **Issue #1** (closed): Draft and ratify the target spec

### 2026-12-26

- **PR #86**: chore: remove unread klt_install and klayout_package_min from layout/toolchain.json
- **Issue #85** (closed): Remove two unread duplicate pin keys from layout/toolchain.json

### 2026-12-21

- **PR #79**: docs: write the roadmap

### 2026-12-17

- **PR #77**: Bump Repo Skills 0.27.8 -> 0.29.20

### 2026-12-07

- **PR #74**: fix: make package.json scripts run the smoke test and records linter
- **Issue #12** (closed): Remove or make honest the package.json stub: scripts exit 0 without checking anything

### 2026-12-05

- **PR #68**: fix: run verification tool tests in CI via unittest discovery
- **Issue #67** (closed): Use unittest discovery for verification tool tests in CI

### 2026-12-04

- **PR #66**: Install Repo Skills 0.27.8
- **PR #63**: test: record SERV privilege-harness signatures and CSR alias causes
- **Issue #59** (closed): Resolve the pinned privilege-test harness's mip write on SERV

### 2026-11-30

- **PR #55**: test: stage test-setup-env's subject copy; drop the live .venv stash
- **Issue #54** (closed): Simplify scripts/tests/test-setup-env.sh: stage subject in $work and drop live .venv stash + dead branches

### 2026-11-25

- **PR #48**: fix: derive run_flow_smoke PDK variant from setup-env.sh pin
- **PR #46**: refactor: delegate run_flow_smoke's pin checks to setup-env.sh --check-flow
- **Issue #47** (closed): Nothing ties run_flow_smoke.py's PDK_VARIANT to setup-env.sh's PIN_PDK_VARIANT
- **Issue #45** (closed): Remove duplicate flow-pin check from verification/tools/run_flow_smoke.py: delegate preflight to scripts/setup-env.sh --check-flow

### 2026-11-24

- **PR #44**: fix: fail --check-flow on an empty klt_required_commands list
- **PR #42**: fix: read klt_required_commands once and fail when the field is missing
- **Issue #43** (closed): An empty klt_required_commands list still passes the flow preflight with an empty success line
- **Issue #40** (closed): Read the required KLT command list once in the flow preflight

### 2026-11-22

- **PR #33**: flow-smoke: pair netlist_sha256 with a banner-normalised hash; record the banner-cause finding
- **Issue #34** (closed): flow-smoke: netlist_sha256_banner_normalised is only in the run log, not in a structured record field
- **Issue #32** (closed): flow-smoke's recorded netlist_sha256 is not reproducible across two runs at the same pinned Yosys version
- **PR #29**: fix: pin the klayout engine exactly and fail --check-flow when it drifts
- **PR #27**: fix: reject legacy YYYY-MM-DD record dirs in records linter
- **Issue #26** (closed): Pin the klayout engine version exactly, not just a floor: flow-smoke ran 0.30.13 against a klt build tested on 0.30.12
- **Issue #23** (closed): Remove legacy YYYY-MM-DD record branch from verification/tools/lint_records.py: dead sibling carryover that bypasses provenance.json
- **PR #28**: fix: fail flow-smoke LVS gate on unchecked power-connectivity pins
- **PR #24**: feat: run the smoke DUT through klt synthesize/P&R/STA/DRC/LVS/ERC, recorded
- **PR #22**: chore(loom): resync installed Loom to v0.20.8 (clears the dispatch hold)
- **Issue #25** (closed): flow-smoke LVS gate passes while a declared power-connectivity expectation goes unverified (unchecked_expected_pins)
- **Issue #21** (closed): Bootstrap the implementation-flow harness: run the smoke DUT through klt synthesize, place-and-route, STA, DRC, LVS and ERC, and record it

### 2026-11-19

- **Issue #14** (closed): CI: the smoke job now verifies the PR head, not the merge result — decide that deliberately and fix the stale rationale
- **PR #19**: ci: verify the merge result in the smoke job again
- **Issue #15** (closed): WORK_PLAN stamp guard: malformed/duplicate-stamp checks ignore the judged range, and main still carries a violating stamp
- **PR #16**: fix: judge WORK_PLAN stamp range gate before well-formedness checks
- **Issue #18** (closed): main's WORK_PLAN.md stamp postdates its commit, so a range reaching past a24004f reds an unrelated PR
- **PR #13**: ci: guard WORK_PLAN stamp against postdating its commit
- **Issue #11** (closed): WORK_PLAN `_Generated:` stamp is not tied to generation time (postdates its own commit)
- **PR #8**: fix: probe tool versions before any smoke record write; README pins point at setup-env.sh
- **Issue #7** (closed): verification harness: two remaining pin/record drift surfaces (half-written record on probe failure; duplicated pin literals in README)
- **PR #5**: harness: add cocotb+Icarus smoke runner with recorded evidence and CI
- **Issue #2** (closed): Bootstrap the verification harness
