"""Turn the raw replay output into the archived ISA index and signature table.

Run from the replay scratch directory after replay.sh (needs cases/, diag-cases/,
all.tsv and diag.tsv). Writes isa.tsv and signatures.tsv.gz there.
A signature is `timeout` when the simulator log reports a timeout, `match` when
every word equals SAIL's, and `mismatch` otherwise. SERV signature files are empty on timeout.
"""
import gzip, re, subprocess
from pathlib import Path

root = Path.cwd()
privileged = {p.stem for p in (root / 'arch/riscv-test-suite/rv32i_m/privilege/src').glob('*.S')}


def bounds(elf):
    syms = subprocess.run(['riscv64-unknown-elf-nm', '-n', str(elf)], check=True,
                          capture_output=True, text=True).stdout
    return tuple(re.search(r'^(\w+) \w ' + s + '$', syms, re.M)[1] for s in ('begin_signature', 'end_signature'))


def outcome(case, csr, ref):
    sig = (case / f'dut{csr}.sig').read_text().split()
    log = (case / f'dut{csr}.log').read_text()
    if 'Timeout' in log:
        return 'timeout', sig
    return ('match' if sig == ref and 'Test complete' in log else 'mismatch'), sig


isa, sigs = [], []
for env, table, cases in (('stock', 'all.tsv', 'cases'), ('diagnostic', 'diag.tsv', 'diag-cases')):
    for line in sorted((root / table).read_text().splitlines()):
        name = line.split('\t')[0]
        case = root / cases / name
        ref = (case / 'ref.sig').read_text().split()
        sb, se = bounds(case / 'dut.elf')
        rb, re_ = bounds(case / 'sail.elf')
        row = [env, name, sb, se, rb, re_, str(len(ref))]
        sigs.append([env, name, 'SAIL', ' '.join(ref)])
        for csr in (0, 1):
            if name in privileged and csr == 0:
                row.append('n/a')
                continue
            result, sig = outcome(case, csr, ref)
            row.append(result)
            sigs.append([env, name, f'SERV-CSR{csr}', ' '.join(sig)])
        isa.append(row)

head = ['environment', 'test', 'serv_begin', 'serv_end', 'sail_begin', 'sail_end', 'sail_words', 'csr_off', 'csr_on']
Path('isa.tsv').write_text('\n'.join('\t'.join(r) for r in [head] + isa) + '\n')
with gzip.GzipFile('signatures.tsv.gz', 'wb', mtime=0) as f:
    f.write(('\n'.join('\t'.join(r) for r in [['environment', 'test', 'model', 'signature_words_in_file_order']] + sigs) + '\n').encode())
