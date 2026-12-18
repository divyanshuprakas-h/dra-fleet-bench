"""Exact expectations for uniform occupancy without replacement."""
from math import comb
from fractions import Fraction
import csv

def probability(j):
    # Number of free devices in a specified eight-device node.
    return Fraction(comb(5000,j)*comb(5000,8-j),comb(10000,8))

assert sum(probability(j) for j in range(9))==1
with open("fragmentation.csv") as f:
    rows = [r for r in csv.DictReader(f) if r["layout"].startswith("random-")]
for k in (1,2,4,5,8):
    expected = 1250*sum((j//k)*probability(j) for j in range(9))
    sample = [int(r["placed_claims"]) for r in rows if int(r["width"])==k]
    print(f'{k} GPUs: theoretical mean {float(expected):.3f}, observed {sum(sample)/len(sample):.2f}')
print(f'Layouts with room for eight 8-device claims: {sum(x>=8 for x in sample)}/{len(sample)}')
