import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from subprocess import PIPE, STDOUT, run


def measure(config):
    image, edge, phase, drift = config
    command = [
        'train-1/Vtraining_probe', f'+hex={image}.hex', '+ticks=1600',
        f'+edge={edge}', f'+phase={phase}', f'+drift={drift}',
    ]
    if args.paired:
        command.append('+host_timed')
    probe = run(command, stdout=PIPE, stderr=STDOUT, text=True)
    if probe.returncode:
        raise RuntimeError(f"{' '.join(command)} failed:\n{probe.stdout}")
    result = dict(field.split('=') for field in probe.stdout.splitlines()[0].split())
    if image == 'fixed' and result['div'] != '1600':
        raise ValueError(f'fixed control programmed divisor {result["div"]}')
    row = [edge, phase, *(result[key] for key in fields)]
    return [image, *row] if args.paired else row


parser = argparse.ArgumentParser()
parser.add_argument('--paired', action='store_true',
                    help='run trained and fixed firmware against the same host stream')
args = parser.parse_args()
images = ['train', 'fixed'] if args.paired else ['train']
configs = product(images, [1000, 1043, 1086, 1129], [0, 2048, 4096, 6144], [-2, 0, 2])
fields = ['div', 'drift', 'IRQ', 'received', 'errors', 'dropped',
          'arrival_to_read', 'poll_gap', 'data_gap']
header = 'edge phase divisor drift_pct IRQ frames errors drops arrival_to_read poll_gap data_gap'
print(*(['image'] if args.paired else []), *header.split(), sep='\t')
with ThreadPoolExecutor(int(os.environ.get('JOBS', '2'))) as pool:
    for row in pool.map(measure, configs):
        print(*row, sep='\t')
