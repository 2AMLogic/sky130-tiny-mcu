# 0006 — The size claim: what is measured, against what, reproducibly

- **Status**: proposed — **deferred from ratification** (operator ruling
  2026-12-05, PR #6). It stays `proposed` until the MCU implementation and
  routed measurements it depends on exist; a later PR then re-reviews it
  with fresh engineering and market keys. No target value changed.
- **Supersedes**: the README draft row "AREA: ≤ 0.10 mm² core, RAM included
  / Stretch: ≤ 0.05 mm²" in its method-free form.
- **Superseded by**: none.
- **Spec rows**: `spec/target-spec.md` rows 3 (supply), 12 (AREA) and 13 (Area-Eff).

## Context

The repo instructions are explicit: never write "smallest" in this repo
without a measured area and the comparison it rests on, and never claim a
figure that a committed measurement does not back. The draft carries an
AREA row with no method, so nothing could later test the design against it.
This record fixes the three things a size claim needs: the measured object,
the comparison set, and the command path that reproduces the number.

Reference points, all read **2026-11-19**:

| Fact | Value | Source |
|---|---|---|
| SERV published size | 2.1kGE / 164 FF, "minimal configuration", "excluding register file", on "a typical CMOS process"; 198 LUT / 164 FF on iCE40 | olofk/serv `doc/overview.rst` at the pinned commit (record 0001) |
| GE on this PDK | `sky130_fd_sc_hd__nand2_1` = 3.7536 µm², so SERV's 2.1kGE re-reads to ≈ 0.0079 mm² of raw cells — an **indicative re-read, not our measurement** | PDK liberty, record 0002 sources |
| Mapped configured core | Servile top, `width 1`, `rf_width 8`, C and MDU off: **8,087.76 µm²** (`WITH_CSR=0`), **9,217.59 µm²** (`WITH_CSR=1`) on `sky130_fd_sc_hd__tt_025C_1v80`; reproduce with the script in item 2 | this repo, Yosys 0.67+post (`b8e7da6f`), 2026-12-04 |
| Signoff corners shipped by the PDK | at least `tt_025C_1v80`, `ss_100C_1v60`, `ff_n40C_1v95` liberty files | `libs.ref/sky130_fd_sc_hd/lib/` listing, PDK commit `c6d73a35…` (record 0002) |
| Sibling SoC budget for contrast | 3.8 mm² core budget, 16 KB SRAM | sky130-riscv-soc `spec/soc.md`, read 2026-11-19 |

The 256 B estimates in record 0002 include byte decode, read and write
selection and the **mapped** configured SERV core (9,217.59 µm² with
`WITH_CSR=1`; 8,087.76 µm² with it off). At the maximum 100,000 µm² bbox
and 70% non-spacer occupancy, 70,000 µm² is available for cells. The
latch subtotal of 59,746 µm² leaves 10,254 µm². The illustrative ring in
0005 uses 3,810 µm² of that, leaving 6,444 µm² for the remaining logic.
The hand estimate of record 0002 for the timer, UART, GPIO, boot, bus and
buffers is 8,400 µm², so the latch design needs about 72% occupancy
(67.8–76.2% over the estimate's uncertainty). The latch subtotal
exceeds the former 0.05 mm² stretch. The plain-flop, enable-flop and
byte-gated flop subtotals alone require 93.06%, 90.50% and 74.48%
occupancy respectively in that bbox. Row 13 sets a floor on occupancy.
Whether a denser complete design can route and pass timing remains open.
The full-MCU target is unmeasured.

## Decision

1. **Measure the full, padless MCU, including the 256 B shared RAM.**
   Grade both the routed non-filler instance area and the area of the
   final GDS top-cell bounding box. The first sums the placed logic,
   sequential, buffer, clock-tree, tap and endcap instances that the
   design and flow require, and excludes filler instances, as the pinned
   OpenROAD utilization metric does. The second includes filler, spacing,
   clock and signal routing, power grid and pin extents. Report the
   filler instance count and area beside the first measure so the two
   can be reconciled. Use the same DRC-clean,
   LVS-matched layout for both. Report the requested die and snapped core
   alongside them so the reader can reconstruct the floorplan.
2. **Compare like quantities.** Route minimal SERV from the pinned tree
   in the same flow and report both measurements beside the full MCU.
   Preserve the exclusion of the RF on the upstream 2.1 kGE estimate.
   For commercial 8-pin MCUs, require a primary source for measured die
   dimensions. Compare against our padless GDS footprint, label the pad
   and memory content on both sides and disclose the external flash and
   board reset source. A package outline or the requested die box cannot
   supply a missing die measurement. TI does give a die-size ball-grid
   array outline for the eight-ball MSPM0C1104 (YCJ0008-C01). Its body
   measures 1.580–1.620 by 0.841–0.881 mm including I/O and on-chip
   memory. This dimensioned outline is a commercial reference. The
   proposed padless MCU still needs its own routed measurement.
   [TI drawing 4231152/A, p. 68, read 2026-12-04](https://www.ti.com/lit/ds/symlink/mspm0c1104.pdf#page=68)
   Reproduce the mapped core-only areas of record 0002 from the pinned SERV
   checkout with Yosys 0.67+post (`b8e7da6f`). Set `lib` to the absolute path
   of `sky130_fd_sc_hd__tt_025C_1v80.lib` (SHA-256
   `8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135`).
   The `Chip area` lines read 8,087.76 and 9,217.59 µm².

   ```sh
   for csr in 0 1; do
     yosys -p "read_verilog -defer rtl/*.v servile/*.v;
       hierarchy -check -top servile -chparam width 1 -chparam rf_width 8 -chparam with_csr $csr -chparam with_c 0 -chparam with_mdu 0;
       synth -flatten -top servile -noabc;
       dfflibmap -liberty $lib; abc -exe $(command -v yosys-abc) -liberty $lib;
       clean; stat -liberty $lib"
   done
   ```
3. **Extract routed non-filler cell area.** The final P&R report supplies the
   snapped core area and the route-stage utilization percentage. From the
   repo root, this example grades the [committed smoke counter](../../verification/records/flow-smoke/20261122T213813Z-7fb324c8f0fe6f3159a1d3e87b6e3875cf537620/place-and-route.json).
   For the MCU and SERV, set `report` to each build's final report.

   ```sh
   report=verification/records/flow-smoke/20261122T213813Z-7fb324c8f0fe6f3159a1d3e87b6e3875cf537620/place-and-route.json
   jq -e '
     select(.status == "ok" and .stage_reached == "route")
     | [.stages[] | select(.name == "route")] as $route
     | select(($route | length) == 1)
     | ($route[0].utilization_pct | numbers) as $u
     | (.core_area_um2 | numbers) as $core
     | {core_area_um2: $core, die_area_um2, utilization_pct: $u,
        cell_area_um2: ($core * $u / 100)}
     | select(.utilization_pct > 0 and .utilization_pct <= 100
              and .cell_area_um2 > 0 and .cell_area_um2 <= 100000)
   ' "$report"
   ```

   On that counter, 1506.44 µm² × 22.3422% gives 336.57 µm² of routed
   non-filler instance area. The same report records 170 filler
   instances among 211 placed components. At the 0.46 × 2.72 µm smallest
   filler master they add at least 212.70 µm², which this figure does not
   include. Its 3600 µm² requested die is a separate quantity. This example
   verifies extraction only. The smoke run records KLayout 0.30.13 in
   its [provenance](../../verification/records/flow-smoke/20261122T213813Z-7fb324c8f0fe6f3159a1d3e87b6e3875cf537620/provenance.json).
   Archive each design's final requests,
   reports, tool and PDK versions, routed GDS and signoff evidence.
4. **Apply the 0.10 mm² target to both area measurements.** The original
   draft sets a physical area budget. A sparse placement can meet a cell
   budget and exceed that footprint. Test the drawn bbox with the
   command below. The former 0.15 mm² fallback had no derivation from a
   mapped design or comparable layout and is withdrawn. The row-5 latch
   target must also pass the latch checks in 0002. Flops are an
   unverified candidate until the full implementation meets the same
   capacity, map and interface, closes timing, and passes both area limits
   and row 13 on the signed-off layout. Record a miss at its
   measured value. Changing the budget requires a new decision record.
5. **Publish comparative claims only with evidence.** Publish the routed non-filler
   cell area, measured padless footprint, Area-Eff result and comparison
   set together. Until then the README status stays `not yet measured`.
6. **PDK and timing corners.** Use sky130A, `sky130_fd_sc_hd`, open_pdks
   `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` for MCU and reference
   builds, as pinned by [setup-env.sh](../../scripts/setup-env.sh).
   Use `tt_025C_1v80` for the area arithmetic. Its Liberty SHA-256 is
   `8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135`
   at both this pin and the earlier budget source in 0002, checked
   2026-12-03. Record the revision and Liberty names with each run.
   A PDK revision change requires a new decision and re-verification.
   [Flow PDK revision](https://github.com/fossi-foundation/open-pdks/commit/f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7)
   · [Original budget release](https://github.com/chipfoundry/volare/releases/tag/sky130-c6d73a35f524070e85faff4a6a9eef49553ebc2b).

   Run post-route setup, hold and pulse-width checks at every distinct
   characterized HD Liberty point within the internal qualification
   envelope (−40 to 100 °C, 1.60 to 1.95 V). The pinned filenames under
   `libs.ref/sky130_fd_sc_hd/lib/` use the prefix `sky130_fd_sc_hd__`
   and suffix `.lib`. The ten required timing views are:

   | Process | Corner names |
   |---|---|
   | TT | `tt_025C_1v80`, `tt_100C_1v80` |
   | SS | `ss_n40C_1v60`, `ss_n40C_1v76`, `ss_100C_1v60` |
   | FF | `ff_n40C_1v65`, `ff_n40C_1v76`, `ff_n40C_1v95`, `ff_100C_1v65`, `ff_100C_1v95` |

   Use the ring characterization and clock uncertainty in 0005 for each
   view. Archive the latch data and gate-pulse reports and the
   unselected-byte waveforms specified in 0002 for each view.
   For board I/O and SPI boot over 1.65–1.95 V, archive the loaded
   active CS# edges and pin-6 release timing. Include both 0003
   qualification runs for factory and GPIO programming, pairing 1.782 V
   erase/write with 1.95 V boot and 1.818 V erase/write with 1.65 V boot.
7. **Grade layout efficiency on the final GDS.** Follow the digital
   standard-cell floor of 0.70 for drawn utilization. Require tightness
   1.0. Budget one HD row height (2.72 µm) for a dead margin on any
   edge, and at most one third of the allowed 30% whitespace (10% of
   the bbox) for any single empty region. These last two limits are
   proposed budgets pending calibration against the first routed MCU.
   The grading fixtures below exercise the checks. The GDS utilization
   uses drawn geometry across layers. The P&R percentage in item 3 uses
   instance area over the placement core. [Area-efficiency convention, accessed 2026-12-03](https://github.com/2AMLogic/klayout-tools/blob/d901bc79596215e90d4f9a702bcc35cc4f38d5da/docs/design-evidence-tiers.md#area-efficiency-spec-convention-area-eff).

   Use the repo's pinned `klt` and Python environment (klayout-tools
   0.9.2, KLayout 0.30.12). The grading procedure below has been exercised by a reviewer on
   placement fixtures whose inputs are not retained in this repo, so those
   results are not measurement evidence here; the first routed MCU or
   a committed fixture set is the evidence. Set `gds` and `top` to the signed-off stream
   and its top-cell name. Grade the original GDS first and keep its bbox,
   including routing. Supply the HD LEF so instance area comes from each
   master's abutment dimensions. The GDS bbox of `inv_1` includes well
   overhang and gives 5.632 µm² for a 3.7536 µm² cell.

   ```sh
   set -eu
   lef="${PDK_ROOT:-$HOME/.ciel}/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef"
   out=$(mktemp -d)
   klt economy "$gds" --top "$top" --cell-footprint --lef "$lef" \
     --budget-um2 100000 --area-eff-min-utilization 0.70 \
     --area-eff-require-bbox-tightness --area-eff-max-dead-margin-um 2.72 \
     --area-eff-max-empty-region-fraction 0.10 --format json > "$out/economy.json"
   ```

   **Grade the placement inside the original bbox.** For this flat HD
   standard-cell flow, reconcile the GDS report's per-master instance
   counts with the matching routed DEF COMPONENTS before accepting it.
   Count each array member. Require a LEF footprint for every master.
   Remove exactly the row-12 filler class, LEF `CLASS CORE SPACER`. At
   the pinned revision this comprises `fill_{1,2,4,8}` and
   `decap_{3,4,6,8,12}`. Keep taps, endcaps and antenna diodes.
   [OpenROAD filler classification](https://github.com/The-OpenROAD-Project/OpenROAD/blob/6cb3f2b704604a8961573218e1c8adaae9fe9937/src/odb/src/db/dbMaster.cpp#L739).

   In the same shell, make an analysis copy containing just the retained
   placements. Top-level routing and power shapes could otherwise span
   empty sites. KLT excludes the reserved annotation layer 994/0 from
   drawn geometry. A box on that layer preserves all four original bbox
   coordinates even when a removed spacer was the only cell on an edge.

   ```sh
   python - "$gds" "$top" "$lef" "$out/placement.gds" <<'PY'
   import sys
   import klayout.db as db

   gds, name, lef, output = sys.argv[1:]
   spacers = set()
   with open(lef) as definitions:
       for line in definitions:
           fields = line.split()
           if fields[:1] == ["MACRO"]:
               master = fields[1]
           elif fields == ["CLASS", "CORE", "SPACER", ";"]:
               spacers.add(master)
   if len(spacers) != 9:
       sys.exit("Expected nine CORE SPACER masters in the pinned HD LEF")

   layout = db.Layout()
   layout.read(gds)
   top = layout.cell(name)
   bbox = top.bbox()
   for layer in layout.layer_indexes():
       top.shapes(layer).clear()
   for inst in list(top.each_inst()):
       if inst.cell.name in spacers:
           inst.delete()
   top.shapes(layout.layer(994, 0)).insert(bbox)
   top.write(output)
   PY
   klt economy "$out/placement.gds" --top "$top" --cell-footprint --lef "$lef" \
     --area-eff-max-empty-region-fraction 0.10 --format json > "$out/placement.json"
   jq -es '
     .[0] as $g | .[1] as $p
     | select($g.bbox_area_um2 > 0 and $g.bbox_um == $p.bbox_um)
     | select(all(.[]; all(.cell_footprint.masters[]; .source == "lef")))
     | ($p.cell_footprint.total_footprint_um2 / $g.bbox_area_um2) as $occupancy
     | {bbox_um2: $g.bbox_area_um2, non_filler_um2: $p.cell_footprint.total_footprint_um2,
        spacer_count: ($g.cell_footprint.instance_count - $p.cell_footprint.instance_count),
        spacer_um2: ($g.cell_footprint.total_footprint_um2 - $p.cell_footprint.total_footprint_um2),
        occupancy: $occupancy,
        largest_empty_fraction: $p.area_eff.checks.largest_empty_region_fraction.actual_fraction,
        footprint_budget: $g.budget.status,
        area_eff_pass: ($g.area_eff.status == "pass" and $occupancy >= 0.70
                        and $p.area_eff.status == "pass")}
   ' "$out/economy.json" "$out/placement.json" > "$out/grade.json"
   cat "$out/grade.json"
   jq -e '.footprint_budget == "pass" and .area_eff_pass' "$out/grade.json"
   ```

   Archive both reports, the placement view and the grade with the layout
   economy review. Row 13 requires the four original checks, effective
   occupancy ≥0.70, largest effective empty region ≤10% of the original
   bbox, and a passing review. The proposed placement budget allows at
   most 30% of the padless footprint outside non-spacer abutment areas,
   or 30,000 µm² at the maximum footprint. Its 70% complement is graded
   on LEF area. The original drawn-utilization gate uses KLT's separate
   digital-layout convention. Exercise the procedure on 20 rows of 160
   HD sites (4,060.0224 µm² drawn bbox) with the pinned GDS masters.

   | Placement | What the original checks see | What must reject it |
   |---|---|---|
   | Two `inv_1` in opposite corners, first bare, then with vacant sites filled | Bare fails margins, utilization and largest empty region. Tightness passes at 1.0. Filled passes all four. | Both have just 7.5072 µm² of non-filler cells (0.18%) and a 99.74% effective empty region. |
   | Alternate one `inv_1` and one `fill_2` every five sites, reversing order on alternate rows | All four pass. Summing inverter GDS bboxes would give 88.78% occupancy. | 640 × 3.7536 / 4,060.0224 = 59.17%, below 70%. |
   | Place 40 `inv_1` at the left of every row and one at the far top-right. Pack the remaining sites with HD decaps. | All four pass. Counting the decaps as occupied leaves a largest empty region of 0.0072%. | The 801 inverters occupy 74.05%, but removing the decaps exposes a 24.85% empty region, above 10%. |

## Alternatives considered

- **Grading `core_area_um2` directly.** Rejected: measured to be the
  requested floorplan snapped to the site grid, so the author of the
  request would choose the number the claim rests on. Grading utilization
  of a fixed core, or a shrink-to-fit procedure, would also work but adds
  a tuning loop; the routed non-filler cell area needs neither.
- **Claiming core-only area** (SERV alone, RAM excluded — what SERV's own
  2.1kGE does). Rejected as *the* claim: the block's whole point is the
  paid-for total, RAM included; core-only is still published as the
  comparison line, clearly labelled.
- **Claiming die area with pads.** Rejected: no pad ring is in scope
  (README); a pad-ring figure would be a different, unbuildable claim
  here. Named explicitly so a later pad-ring variant needs this record
  superseded, not silent reinterpretation.
- **FPGA-equivalent claims (LUT counts).** Rejected: this repo's claim is
  ASIC post-route area; LUT counts are SERV's ecosystem context only.
- **Benchmark-based claims (CoreScore-style).** Rejected: not an area
  method.

## Consequences

- The first synthesis/P&R runs exist to *populate* this method, not to
  tune toward the row; a missed target is recorded and the row is changed
  by a new decision record — never relaxed to make a result pass.
- The first MCU measurement requires its own routed build and signoff.
  The README Status block stays `not yet measured` / `spec` until then.
- The ngspice ROSC measurement of record 0005 and any timing claim follow
  the same append-only command-path rule.
