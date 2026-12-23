"""Replace isolated arithmetic cones, then replay each complete program."""
import argparse
import csv
import json
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analyze import trace
from optimize import load, save
from santa import check, verify


def cones(task, program):
    values, ops, parents, uses, masks = trace(task, program)
    first = len(task[0])
    targets = set(task[1])
    steps = {i: (ops[i], values[a], values[b], values[i])
             for i, (a, b) in enumerate(parents[first:], first)}
    for root in range(first, len(values)):
        if values[root] in targets or uses[root] < 2 or masks[root].bit_count() < 3:
            continue
        removed = {root}
        lost = Counter(set(parents[root]))
        for i in range(root-1, first-1, -1):
            if values[i] not in targets and lost[i] and lost[i] == uses[i]:
                removed.add(i)
                lost.update(set(parents[i]))
        if len(removed) < 3:
            continue
        # A descendant cannot be used to build its own ancestor.
        blocked = removed.copy()
        for i in range(root+1, len(values)):
            if any(j in blocked for j in parents[i]):
                blocked.add(i)
        bank = sorted({v for i, v in enumerate(values) if i not in blocked})
        yield root, removed, bank, steps


def search(exe, limit, target, budget, bank, extra, dump=None):
    args = [limit, target, budget, extra, len(bank), *bank]
    raw = subprocess.check_output([exe, dump] if dump else [exe], input=' '.join(map(str, args)), text=True)
    lines = raw.splitlines()
    size, count = map(int, lines[0].split())
    if count != len(lines)-1:
        raise ValueError('incomplete search output')
    plans = set()
    if target in bank:
        plans.add(())
    for line in lines[1:]:
        n, *tokens = line.split()
        if len(tokens) != 4*int(n) or int(n) > budget:
            raise ValueError('invalid plan length')
        plans.add(tuple((tokens[i], *map(int, tokens[i+1:i+4]))
                        for i in range(0, len(tokens), 4)))
    return size, sorted(plans, key=lambda p: (len(p), p))


def rebuild(task, steps, removed, plan):
    from graph import schedule
    # Retain independent producers; place new recipes before dependent consumers.
    start, goals, _ = task
    recipes = {}
    for i, (op, a, b, v) in steps.items():
        if i not in removed and v not in start:
            recipes.setdefault(v, (op, a, b))
    for op, a, b, v in plan:
        if v not in start:
            recipes[v] = (op, a, b)
    # Trim unreachable nodes and reject cyclic plans (including duplicate values).
    ordered, visiting = {}, set()

    def visit(x):
        if x in ordered or x in start:
            return True
        if x not in recipes or x in visiting:
            return False
        visiting.add(x)
        _, a, b = recipes[x]
        if not visit(a) or not visit(b):
            return False
        visiting.remove(x)
        ordered[x] = recipes[x]
        return True

    if all(visit(x) for x in goals):
        for policy in range(14):
            candidate = schedule(task, ordered, policy)
            if candidate is not None:
                check(task, candidate)
                return candidate
    return None


def solve(job):
    key, task, program, exe, extra, dumpdir = job
    best, rows = program, []
    for root, cut, bank, steps in cones(task, program):
        value = steps[root][-1]
        step = root-len(task[0])+1
        dump = dumpdir / f'{key}_{step}.txt' if dumpdir else None
        size, plans = search(exe, task[2], value, len(cut)-1, bank, extra, dump)
        saving = 0
        for plan in plans:
            candidate = rebuild(task, steps, cut, plan)
            if candidate is not None:
                saving = max(saving, len(program)-len(candidate))
                if len(candidate) < len(best):
                    best = candidate
        rows.append((key, step, value, len(cut), len(bank), size,
                     len(plans), saving, json.dumps([steps[i] for i in sorted(cut)]),
                     json.dumps(bank), json.dumps(plans), task[2]))
    return key, best, rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('puzzles', type=Path)
    parser.add_argument('--input', type=Path, default=Path('public_mix/submission.csv'))
    parser.add_argument('--engine', type=Path, default=Path('resub'))
    parser.add_argument('--out', type=Path, default=Path('resub_results'))
    parser.add_argument('--extra', type=int, default=2)
    parser.add_argument('--dump', action='store_true', help='write one-step values per cone')
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    tasks = load(args.puzzles)
    programs = verify(args.input, tasks)
    args.out.mkdir(exist_ok=True, parents=True)
    output = args.out / 'submission.csv'
    if output.resolve() == args.input.resolve():
        parser.error('choose a separate output directory')
    rows = []
    dumpdir = args.out / 'values' if args.dump else None
    if dumpdir:
        dumpdir.mkdir(exist_ok=True)
    jobs = [(k, tasks[k], p, args.engine.resolve(), args.extra, dumpdir)
            for k, p in programs.items()]
    with ProcessPoolExecutor(args.workers) as pool:
        for key, best, results in pool.map(solve, jobs):
            programs[key] = best
            rows.extend(results)
    with (args.out / 'cones.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['id', 'root_step', 'value', 'steps', 'bank_size', 'new_one_step_values',
                         'plans', 'saved', 'original', 'bank', 'replacements', 'value_limit'])
        writer.writerows(rows)
    print(len(rows), 'cones', Counter(row[3] for row in rows), sum(r[6] for r in rows), 'plans')
    save(output, programs, tasks)


if __name__ == '__main__':
    main()
