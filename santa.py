"""Generate and independently replay Santa 2026 CSV programs."""
import argparse
import csv
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def check(task, program):
    start, targets, limit = task
    memory = start + [None] * (48 - len(start))
    missing = set(targets).difference(start)
    if type(program) is not list or len(program) > 4096:
        raise ValueError("invalid program length")
    for step, instruction in enumerate(program):
        if type(instruction) is not list or len(instruction) != 4:
            raise ValueError(f"invalid instruction {step}")
        op, i, j, d = instruction
        if any(type(x) is not int or not 0 <= x < 48 for x in (i, j, d)):
            raise ValueError(f"invalid register at {step}")
        a, b = memory[i], memory[j]
        if a is None or b is None:
            raise ValueError(f"empty register at {step}")
        if op == '+':
            value = a + b
        elif op == '-':
            value = a - b
        elif op == '*':
            value = a * b
        elif op == '/' and a % b == 0:
            value = a // b
        else:
            raise ValueError(f"invalid operation at {step}")
        if not 1 <= value <= limit:
            raise ValueError(f"out of range at {step}")
        memory[d] = value
        missing.discard(value)
    if missing:
        raise ValueError(f"missing targets {missing}")
    return len(program)


def prune(task, program):
    # Mark the first production of each goal, then trace live operands backwards.
    start, targets, _ = task
    memory = start + [None] * (48 - len(start))
    missing = set(targets).difference(start)
    needed = set()
    for pos, (op, i, j, d) in enumerate(program):
        a, b = memory[i], memory[j]
        memory[d] = {'+': a+b, '-': a-b, '*': a*b, '/': a//b}[op]
        if memory[d] in missing:
            needed.add(pos)
            missing.remove(memory[d])
    live = set()
    result = []
    for pos in reversed(range(len(program))):
        op, i, j, d = program[pos]
        if pos in needed or d in live:
            live.discard(d)
            live.update((i, j))
            result.append(program[pos])
    return result[::-1]


def solve(item):
    key, task, exe, width, two_step = item
    start, targets, limit = task
    candidates = []
    for base, descending in [(12, 0), (16, 1)]:
        args = [limit, len(start), len(targets), base, width, descending, int(two_step), *start, *targets]
        raw = subprocess.check_output([exe], input=' '.join(map(str, args)), text=True)
        program = prune(task, json.loads(raw))
        check(task, program)
        candidates.append(program)
    return key, min(candidates, key=len)


def verify(path, tasks):
    csv.field_size_limit(131073)
    programs = {}
    with path.open(encoding='utf-8', newline='') as f:
        rows = csv.reader(f)
        if next(rows) != ['id', 'program']:
            raise ValueError('invalid header')
        for key, raw in rows:
            if key in programs or len(raw.encode()) > 131072:
                raise ValueError(key)
            program = json.loads(raw)
            try:
                check(tasks[key], program)
            except ValueError as exc:
                raise ValueError(key) from exc
            programs[key] = program
    if programs.keys() != tasks.keys():
        raise ValueError('incomplete CSV')
    print(path, len(programs), 'puzzles, instructions:', sum(map(len, programs.values())))
    return programs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('puzzles', type=Path)
    parser.add_argument('--output', type=Path, default=Path('submission.csv'))
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--solver', type=Path, default=Path('solver'))
    parser.add_argument('--width', type=int, default=12)
    parser.add_argument("--simple", action="store_true")
    args = parser.parse_args()
    tasks = {}
    with args.puzzles.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            key = row['id']
            if key in tasks or int(row['registers']) != 48:
                raise ValueError(key)
            tasks[key] = (json.loads(row['starting_values']), json.loads(row['targets']),
                          int(row['value_limit']))
    if set(tasks) != {f'scored_{i:04d}' for i in range(1, 1001)}:
        raise ValueError('expected 1000 scored puzzles')
    out = args.output
    if args.verify:
        verify(out, tasks)
        return
    old = verify(out, tasks) if out.exists() else {}
    tmp = out.with_suffix('.csv.tmp')
    jobs = ((key, task, str(args.solver.resolve()), args.width, not args.simple) for key, task in tasks.items())
    with ProcessPoolExecutor(4) as pool, tmp.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['id', 'program'])
        for key, program in pool.map(solve, jobs):
            if key in old and len(old[key]) <= len(program):
                program = old[key]
            writer.writerow([key, json.dumps(program, separators=(',', ':'))])
    verify(tmp, tasks)
    tmp.replace(out)


if __name__ == '__main__':
    main()
