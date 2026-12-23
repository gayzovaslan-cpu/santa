"""Reproduce the exact one-operation candidate values from the compact report."""
import argparse
import csv
import json
from itertools import combinations_with_replacement
from pathlib import Path


def one_step(bank, limit):
    values = set()
    for b, a in combinations_with_replacement(sorted(bank), 2):
        if a + b <= limit:
            values.add(a + b)
        if a > b:
            values.add(a - b)
        if a*b <= limit:
            values.add(a*b)
        if a % b == 0:
            values.add(a//b)
    return values.difference(bank)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, default=Path('resub_results/cones.csv'))
    parser.add_argument('--id', help='for example scored_0265')
    parser.add_argument('--step', type=int)
    parser.add_argument('--out', type=Path, default=Path('resub_results/values'))
    parser.add_argument('--compare', type=Path, help='check existing dumps instead of writing')
    args = parser.parse_args()
    count = total = 0
    if not args.compare:
        args.out.mkdir(parents=True, exist_ok=True)
    with args.report.open() as f:
        for row in csv.DictReader(f):
            key, step = row['id'], int(row['root_step'])
            if args.id and args.id != key or args.step and args.step != step:
                continue
            if len(key) != 11 or not key.startswith('scored_') or not key[7:].isdigit():
                raise ValueError('bad puzzle ID')
            values = one_step(json.loads(row['bank']), int(row['value_limit']))
            name = f'{key}_{step}.txt'
            if len(values) != int(row['new_one_step_values']):
                raise ValueError(f'wrong size for {name}')
            if args.compare:
                with (args.compare / name).open() as dump:
                    if set(map(int, dump)) != values:
                        raise ValueError(f'mismatch in {name}')
            else:
                with (args.out / name).open('w') as dump:
                    dump.writelines(f'{v}\n' for v in sorted(values))
            count += 1
            total += len(values)
    if not count:
        parser.error('no matching cones')
    print(count, 'cones,', total, 'one-step values summed over cones')


if __name__ == '__main__':
    main()
