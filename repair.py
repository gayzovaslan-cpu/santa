"""Exact one-operation replacements at a fixed point in the program."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analyze import OPS
from optimize import load, save
from santa import check, prune, verify


def alternatives(reg, target):
    # Invert each of the four operations for a fixed first operand.
    slots = {v: i for i, v in enumerate(reg) if v is not None}
    for i, a in enumerate(reg):
        if a is None:
            continue
        if target-a in slots:
            yield '+', i, slots[target-a]
        if a-target in slots:
            yield '-', i, slots[a-target]
        if target % a == 0 and target//a in slots:
            yield '*', i, slots[target//a]
        if a % target == 0 and a//target in slots:
            yield '/', i, slots[a//target]


def repair(job):
    key, task, program = job
    start, goals, _ = task
    # After each successful sweep, recompute use counts on the shorter DAG.
    while True:
        reg = start + [None]*(48-len(start))
        producer = [None]*48
        deps, values = [], []
        consumers = [0]*len(program)
        for pos, (op, i, j, d) in enumerate(program):
            deps.append({producer[i], producer[j]} - {None})
            for parent in deps[-1]:
                consumers[parent] += 1
            reg[d] = OPS[op](reg[i], reg[j])
            values.append(reg[d])
            producer[d] = pos
        reg = start + [None]*(48-len(start))
        producer = [None]*48
        candidate = program.copy()
        for pos, (_, i, j, d) in enumerate(program):
            removable = {x for x in deps[pos] if consumers[x] == 1 and values[x] not in goals}
            if removable:
                for op, a, b in alternatives(reg, values[pos]):
                    if removable - {producer[a], producer[b]}:
                        candidate[pos] = [op, a, b, d]
                        break
            reg[d], producer[d] = values[pos], pos
        candidate = prune(task, candidate)
        if len(candidate) >= len(program):
            check(task, program)
            return key, program
        program = candidate


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('puzzles')
    parser.add_argument('--output', type=Path, default=Path('submission.csv'))
    args = parser.parse_args()
    tasks = load(args.puzzles)
    programs = verify(args.output, tasks)
    with ProcessPoolExecutor(4) as pool:
        repaired = dict(pool.map(repair, ((k, tasks[k], p) for k, p in programs.items())))
    save(args.output, repaired, tasks)
