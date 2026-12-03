# 0006 — The size claim: what is measured, against what, reproducibly

- **Status**: proposed — flips to `RATIFIED` in this PR after the two
  independent reviews (engineering and market) required by the repo
  instructions.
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
| Signoff corners shipped by the PDK | at least `tt_025C_1v80`, `ss_100C_1v60`, `ff_n40C_1v95` liberty files | `libs.ref/sky130_fd_sc_hd/lib/` listing, PDK commit `c6d73a35…` (record 0002) |
| Sibling SoC budget for contrast | 3.8 mm² core budget, 16 KB SRAM | sky130-riscv-soc `spec/soc.md`, read 2026-11-19 |

The 256 B estimates in record 0002 include byte decode, read and write
selection, and an indicative minimal SERV core. The plain-flop mapping
uses about 0.09172 mm² of the 0.10 mm² budget before peripherals, boot,
clock distribution or placement whitespace. Even the latch subtotal is
0.05841 mm², which is why the 0.05 mm² stretch was withdrawn. The
full-MCU target remains unmeasured.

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
   supply a missing die measurement.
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
   verifies extraction only. Archive each design's final requests,
   reports, tool and PDK versions, routed GDS and signoff evidence.
4. **Apply the 0.10 mm² target to both area measurements.** The original
   draft sets a physical area budget. A sparse placement can meet a cell
   budget and exceed that footprint. Test the drawn bbox with the
   command below. The former 0.15 mm² fallback had no derivation from a
   mapped design or comparable layout and is withdrawn. The row-5 latch
   fallback must meet the same limits, capacity and interface and pass
   latch timing. Record a miss at its measured value. Changing the budget
   requires a new decision record.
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
   view. Check the latch build's enable and data timing if selected.
   Qualify board I/O and SPI boot separately over 1.65–1.95 V (0003).
7. **Grade layout efficiency on the final GDS.** Follow the digital
   standard-cell floor of 0.70 for drawn utilization. Require tightness
   1.0. Budget one HD row height (2.72 µm) for a dead margin on any
   edge, and at most one third of the allowed 30% whitespace (10% of
   the bbox) for any single empty region. These last two limits are
   proposed for this MCU. The GDS utilization uses drawn geometry across
   layers. The P&R percentage in item 3 uses instance area over the
   placement core. [Area-efficiency convention, accessed 2026-12-03](https://github.com/2AMLogic/klayout-tools/blob/d901bc79596215e90d4f9a702bcc35cc4f38d5da/docs/design-evidence-tiers.md#area-efficiency-spec-convention-area-eff).

   Set `gds` and `top` to the signed-off MCU stream and its top-cell name.
   Record the JSON and the layout economy review of that stream. Row 13
   requires all four numeric checks and a passing economy review.

   **Filler does not count as occupancy.** The four checks measure drawn
   geometry, and filler cells drawn in vacant placement sites satisfy
   them without any logic being there. Two inverters in opposite corners
   of a 20-row, 160-site region fail all four checks. The same placement
   with every vacant site filled with `fill_{1,2,4,8}` passes all four on
   an identical bbox. Therefore the economy review must also run the
   empty-region and utilization checks on the effective placement with
   spacers removed. It uses the same signed-off GDS and the same bbox
   as the footprint source, and it removes only `sky130_fd_sc_hd__fill_*`
   masters. Tap and endcap cells stay because the flow requires them.
   `klt economy --cell-footprint` supplies the fill split by master. The
   record must state the non-filler instance area divided by the bbox
   area, the filler area and count, and the largest empty region
   with fillers removed. The review rejects the layout when that
   effective empty region exceeds the 10% limit or the effective
   utilization falls below the 0.70 floor. Both limits are the item's own,
   applied to the effective placement. A rejection is recorded as a miss
   of row 13. The two-inverter fixture, with and without fillers, is the
   regression case for this method: both variants must be rejected.

   ```sh
   klt economy "$gds" --top "$top" --budget-um2 100000 \
     --area-eff-min-utilization 0.70 --area-eff-require-bbox-tightness \
     --area-eff-max-dead-margin-um 2.72 --area-eff-max-empty-region-fraction 0.10 \
     --format json > economy.json &&
   jq -e '.bbox_area_um2 > 0 and .budget.status == "pass"
          and .area_eff.status == "pass"' economy.json
   ```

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
