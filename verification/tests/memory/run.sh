#!/usr/bin/env bash
# Run from the repository root via verification/Makefile.
set -euo pipefail
sha=$(git rev-parse HEAD)
inputs=(rtl/{mcu_memory,latch_ram}.v flow/memory/synth.json scripts/setup-env.sh
        verification/{Makefile,cocotb.mk,tests/memory})
initial_changes=$(git status --porcelain -- "${inputs[@]}")
scripts/setup-env.sh --check
case ${1:?memory or memory-mapped} in
    memory) ;;
    memory-mapped) scripts/setup-env.sh --check-synth ;;
    *) exit 2 ;;
esac

testdir="$PWD/verification/tests/memory"
build="$PWD/verification/sim_build/memory"
serv="$PWD/verification/sim_build/serv"
pin=f200eb2ed7b69ac1c6b8eddd47654522aeee5ce8
mkdir -p "$build"
# Publish a complete checkout, so a concurrent run or interrupted fetch can retry.
if [[ ! -e "$serv" ]]; then
    checkout=$(mktemp -d "$build/checkout.XXXXXX")
    trap 'rm -rf -- "$checkout"' EXIT
    git init -q "$checkout"
    git -C "$checkout" fetch -q --depth=1 https://github.com/olofk/serv.git "$pin"
    git -C "$checkout" checkout -q --detach "$pin"
    mv -T "$checkout" "$serv" || test -d "$serv/.git"
fi
if [[ ! -d "$serv/.git" || "$(git -C "$serv" rev-parse HEAD)" != "$pin" || -n "$(git -C "$serv" status --porcelain)" ]]; then
    echo "Expected clean SERV at $pin in $serv" >&2
    exit 1
fi
# Each run gets fresh simulator binaries, XML and synthesis outputs. The
# immutable upstream checkout is shared between runs.
run=$(mktemp -d "$build/run.XXXXXX")
summary="$run/checks.txt"
result() { echo "$*" | tee -a "$summary"; }

simulate() {
    local name=$1 top=$2 args=$3
    shift 3
    local dir="$run/$name"
    mkdir "$dir"
    COMPILE_ARGS="$args" make -f verification/cocotb.mk \
            TESTDIR="$testdir" COCOTB_TOPLEVEL="$top" COCOTB_TEST_MODULES="test_$top" \
            VERILOG_SOURCES="$*" SIM_BUILD="$dir" COCOTB_RESULTS_FILE="$dir/results.xml" \
            > "$dir/sim.log" 2>&1 || {
        local status=$?
        tail -20 "$dir/sim.log" >&2
        return "$status"
    }
    result "PASS $name"
}

array=rtl/latch_ram.v
rtl=("$array" rtl/mcu_memory.v "$serv/servile/servile_rf_mem_if.v")
simulate rtl-retention latch_ram "" "$array"
for csr in 0 1; do
    WITH_CSR=$csr simulate "rtl-ports-csr$csr" mcu_memory "-Pmcu_memory.RF_REGS=$((32 + 4*csr))" "${rtl[@]}"
done
iverilog -g2012 -s csr_fetch -o "$run/csr.vvp" -y "$serv/rtl" -y "$serv/servile" \
    "$testdir/csr_fetch.sv" "${rtl[@]}"
vvp "$run/csr.vvp" | tee "$run/csr.log"
grep -F 'fetch stalls=' "$run/csr.log" >> "$summary"

# Let one extra row select on a write to 0x01. Qualify the expected failure
# by the actual victim/data mismatch, so a build or simulator failure fails the run.
sed "s/write_addr == index/(write_addr == index || (index == 0 \&\& write_addr == 1))/" \
    "$array" > "$run/stray.v"
if simulate broken-enable latch_ram "" "$run/stray.v" 2>"$run/negative.log"; then
    echo 'Broken byte enable passed retention' >&2
    exit 1
else
    negative_status=$?
fi
mismatch="write 0x01, read 0x00: got 0xaa, expected 0x55"
grep -Fq "AssertionError: $mismatch" "$run/negative.log" || { cat "$run/negative.log" >&2; exit 1; }
result "PASS broken-enable rejected (exit $negative_status, $mismatch)"
[[ "$1" == memory-mapped ]] || exit 0

export PDK_ROOT="${PDK_ROOT:-$HOME/.ciel}"
libdir="$PDK_ROOT/sky130A/libs.ref/sky130_fd_sc_hd"
liberty="$libdir/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
models=("$libdir/verilog/primitives.v" "$libdir/verilog/sky130_fd_sc_hd.v")
flags="-DFUNCTIONAL -DUNIT_DELAY="
read -ra klt <<< "$(scripts/setup-env.sh --klt-bin)"
for csr in 0 1; do
    request="$run/request-csr$csr.json"
    report="$run/synth-csr$csr.json"
    jq --arg base "$PWD/flow/memory/" --argjson csr "$csr" \
        '.sources |= map($base + .) | .parameters.RF_REGS = (32 + 4*$csr)' flow/memory/synth.json > "$request"
    # The pinned Yosys/ABC needs a short path for its transient command files.
    TMPDIR=/tmp "${klt[@]}" synthesize --pdk sky130A --format json "$request" > "$report" || {
        cat "$report" >&2; exit 1;
    }
    jq -e '.status == "ok" and .area_um2 > 0 and .latch_map.validated
           and .structural.has_critical == false and .structural.latches == 0
           and .cells_without_area == [] and .blackbox_modules == []' "$report" >/dev/null
    netlist=$(jq -er '.netlist_path | select(.scope == "repo").path' "$report")

    # Count the connected storage in the emitted netlist. The wrapper has one
    # physical RAM, 33 staging/read flops, 28 adapter flops and one reject ACK.
    yosys -Q -q -p "
        read_liberty -lib \"$liberty\"
        read_verilog \"$netlist\"
        hierarchy -check -top mcu_memory
        select -assert-count 1 t:latch_ram
        flatten
        select -assert-count 2048 t:sky130_fd_sc_hd__dlxtp_1
        select -assert-max 62 t:sky130_fd_sc_hd__*df*
        select -assert-none p:* m:* t:\$*DLATCH* t:\$dlatch*
        check -assert"
    flops=$(jq '[.instance_counts_by_type | to_entries[] | select(.key | contains("df")).value] | add' "$report")
    ram_area=$(jq -er '.modules["\\latch_ram"].area' "$(dirname "$netlist")/mcu_memory_stats.json")
    result "PASS csr=$csr: 1 array, 2048 dlxtp_1, $flops flip-flops; RAM $ram_area um2, wrapper total $(jq .area_um2 "$report") um2"
    simulate "mapped-retention-csr$csr" latch_ram "$flags" "$netlist" "${models[@]}"
    WITH_CSR=$csr simulate "mapped-ports-csr$csr" mcu_memory "$flags" "$netlist" "${models[@]}"
done

record="verification/records/memory/$(date -u +%Y%m%dT%H%M%SZ)-$sha"
iverilog_version=$(iverilog -V 2>/dev/null)
jq -n --slurpfile synth "$run/synth-csr0.json" --arg sha "$sha" --arg pin "$pin" \
    --arg iverilog "${iverilog_version%%$'\n'*}" --arg yosys "$(yosys -V)" \
    --arg cocotb "$(python3 -c 'import cocotb; print(cocotb.__version__)')" \
    '{commit:$sha, serv:$pin, pdk_revision:$synth[0].provenance.pdk.version,
      tool_versions:{iverilog:$iverilog, cocotb:$cocotb, yosys:$yosys,
                     klt:$synth[0].provenance.klt_version, klayout:$synth[0].provenance.klayout_version},
      command:"make -C verification memory-mapped"}' > "$run/provenance.json"
if [[ -n "$initial_changes" || "$(git rev-parse HEAD)" != "$sha" ||
      -n "$(git status --porcelain -- "${inputs[@]}")" ]]; then
    echo "Inputs differ from $sha. Results are in $run."
    exit 0
fi
mkdir "$run/record"
cp "$summary" "$run"/synth-csr{0,1}.json "$run/provenance.json" "$run/record/"
mkdir -p verification/records/memory
mv -T "$run/record" "$record"
echo "record: $record"
