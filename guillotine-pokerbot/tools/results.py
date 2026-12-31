"""Summarize the archived local final panel from either seat."""
import csv
import math
from pathlib import Path
from statistics import mean

source = Path(__file__).resolve().parents[1] / 'results' / 'final_confirmation.csv'
with source.open(newline='', encoding='utf-8') as stream:
    matches = list(csv.DictReader(stream))
for player in ['arena_a13_cap500', 'arena_e13_cap500', 'arena_b13_cap500_sacguard']:
    chips = []
    for row in matches:
        if player in (row['a'], row['b']):
            value = int(row['net_a'])
            chips.append(value if row['a'] == player else -value)
    scores = [1 / (1 + math.exp(-net / 7000)) for net in chips]
    print(f'{player:28} {sum(n > 0 for n in chips)}/{len(chips)} wins  '
          f'{sum(chips):+,} chips  {mean(scores):.4f} mean score')
