"""Summarize the CSV emitted by run.sh. Percentiles use nearest ranks."""
import csv
import math
import sys
from collections import defaultdict

groups = defaultdict(list)
with open(sys.argv[1] if len(sys.argv)>1 else 'samples.csv') as f:
    for row in csv.DictReader(f):
        groups[int(row['devices']), row['selector']].append(int(row['elapsed_ns']))
print('Devices  Request     Trials   p50 (us)   p95 (us)   p99 (us)')
for (devices, slot), values in sorted(groups.items()):
    values.sort()
    stats = [values[math.ceil(len(values)*p/100)-1]/1000 for p in (50,95,99)]
    print(f'{devices:7}  {slot:9} {len(values):7}', *(f'{s:10.2f}' for s in stats))
