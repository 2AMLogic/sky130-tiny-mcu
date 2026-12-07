from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import run, PIPE, STDOUT
import struct, re, hashlib, os
from collections import Counter
root=Path.cwd()
os.environ['TMPDIR']=str(root/'tmp')
tests=root/'arch/riscv-test-suite'
def cmd(args):
    p=run(args,stdout=PIPE,stderr=STDOUT,timeout=30)
    if p.returncode:
        raise RuntimeError(p.stdout.decode(errors='replace')[-600:])
    return p.stdout.decode(errors='replace')
def evaluate(src):
    name=src.stem
    out=root/'cases'/name
    out.mkdir(parents=True,exist_ok=True)
    privileged=src.parent.parent.name=='privilege'
    results=[name]
    try:
        for design,plugin in [('dut','serv'),('sail','sail_cSim')]:
            env=root/f'serv/verif/plugin-{plugin}/env'
            elf=out/(design+'.elf')
            march='rv32i' if src.parent.parent.name=='I' else ('rv32i_zicsr' if privileged else 'rv32i_zifencei')
            cmd(['riscv64-unknown-elf-gcc','-march='+march,'-mabi=ilp32','-mno-relax','-static','-mcmodel=medany','-nostdlib','-nostartfiles','-T',env/'link.ld','-I',env,'-I',tests/'env','-DXLEN=32','-DTEST_CASE_1=True',*(['-Drvtest_mtrap_routine=True'] if privileged else []),src,'-o',elf])
            syms=cmd(['riscv64-unknown-elf-nm','-n',elf])
            begin,end=(int(re.search('^(\\w+) \\w '+sym+'$',syms,re.M)[1],16) for sym in ['begin_signature','end_signature'])
            if design=='dut':
                cmd(['riscv64-unknown-elf-objcopy','-O','binary',elf,out/'dut.bin'])
                buf=(out/'dut.bin').read_bytes()
                assert begin<end<=len(buf)<=2**21
                sigsize=end-begin
                (out/'dut.hex').write_text(''.join('%08x\n'%word for word, in struct.iter_unpack('<I',buf+b'\0'*(-len(buf)%4))))
            else:
                assert end-begin==sigsize
                log=cmd([root/'sail-riscv/riscv_sim_RV32','-C','-V','-l','500000',f'--test-signature={out}/ref.sig',elf])
                assert 'SUCCESS' in log,log[-300:]
        ref=(out/'ref.sig').read_text().splitlines()
        assert len(ref)*4==sigsize and all(re.fullmatch(r'[0-9a-fA-F]{8}',s) for s in ref)
        results.extend([str(sigsize),hashlib.sha256((out/'ref.sig').read_bytes()).hexdigest()])
        # The pinned Verilog model stores file names in 1024-bit registers.
        # Pass names relative to the replay directory so long checkouts fit.
        case_dir = out.relative_to(root)
        for csr in ([int(c) for c in os.environ['CSRS'].split(',')] if 'CSRS' in os.environ else [1] if privileged else [0,1]):
            log=cmd([root/f'v-isa-{csr}/Vservant_sim','+timeout=1000000000',f'+firmware={case_dir}/dut.hex',f'+signature={case_dir}/dut{csr}.sig'])
            s=(out/f'dut{csr}.sig').read_text().splitlines()
            (out/f'dut{csr}.log').write_text(log)
            results.append(('match' if s==ref and 'Test complete' in log else f'MISMATCH({len(s)} words)'))
    except Exception as e:
        results.append('ERROR '+str(e).replace('\n',' ')[:550])
    print('\t'.join(results),flush=True)
paths=sorted(p for p in (tests/'rv32i_m').glob('*/src/*.S') if p.parent.parent.name in os.environ.get('SUITES','I,Zifencei,privilege').split(',') and 'envcfg' not in p.stem and '-cj' not in p.stem)
with ThreadPoolExecutor(int(os.environ.get("JOBS","2"))) as pool:
    list(pool.map(evaluate,paths))
