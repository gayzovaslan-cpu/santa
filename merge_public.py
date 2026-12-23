"""Keep the first shortest verified program per ID across CSVs and optional banks."""
import argparse
import csv
import json
from pathlib import Path

from optimize import load, save
from santa import check, verify


def merge(tasks, inputs, banks=()):
    best, origins = {}, {}

    def consider(key, program, source):
        if key not in best or len(program) < len(best[key]):
            best[key] = program
            origins[key] = source

    for source in inputs:
        for key, program in verify(source, tasks).items():
            consider(key, program, source.name)
    for source in banks:
        with source.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                key = row['id']
                if len(row['program'].encode()) > 131072:
                    raise ValueError(f'{source}: oversized program for {key}')
                program = json.loads(row['program'])
                check(tasks[key], program)
                consider(key, program, source.name)
    return best, origins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('puzzles', type=Path)
    parser.add_argument('outdir', type=Path)
    parser.add_argument('inputs', type=Path, nargs='+')
    parser.add_argument('--bank', type=Path, action='append', default=[])
    args = parser.parse_args()
    sources = args.inputs + args.bank
    output = args.outdir / 'submission.csv'
    if len(set(p.name for p in sources)) != len(sources):
        parser.error('use distinct input file names for attribution')
    if any(p.resolve() == output.resolve() for p in sources + [Path('submission.csv')]):
        parser.error('use a separate output directory')
    tasks = load(args.puzzles)
    best, origins = merge(tasks, args.inputs, args.bank)
    args.outdir.mkdir(parents=True, exist_ok=True)
    save(output, best, tasks)
    with (args.outdir / 'sources.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['id', 'instructions', 'source'])
        for key in tasks:
            writer.writerow([key, len(best[key]), origins[key]])


if __name__ == '__main__':
    main()
