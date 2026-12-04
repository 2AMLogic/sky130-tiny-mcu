from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from subprocess import run,PIPE,STDOUT
configs=product([1000,1043,1086,1129],[0,2048,4096,6144],[-2,0,2])
def measure(config):
    edge,phase,drift=config
    p=run(['train-1/Vtraining_probe','+hex=train.hex','+ticks=1600',f'+edge={edge}',f'+phase={phase}',f'+drift={drift}'],stdout=PIPE,stderr=STDOUT,text=True)
    if p.returncode: raise RuntimeError(p.stdout)
    result=p.stdout.splitlines()[0].split()
    return [edge,phase]+[r.split('=')[1] for r in result]
with ThreadPoolExecutor(int(os.environ.get("JOBS","2"))) as ex:
    print('edge phase divisor drift_pct IRQ frames errors drops arrival_to_read poll_gap data_gap'.replace(' ','\t'))
    for row in ex.map(measure,configs): print(*row,sep='\t')
