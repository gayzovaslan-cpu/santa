"""Recombine validated value graphs with CP-SAT and bounded register scheduling."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from math import gcd
from pathlib import Path

from ortools.sat.python import cp_model

from analyze import trace
from optimize import load, save
from santa import check, verify


def structure(goals, limit):
    """Infer candidate shared offsets and scales from pairs, without assuming generation labels."""
    offsets, scales = Counter(), Counter()
    for a, b in combinations(sorted(goals), 2):
        offsets[b-a] += 1
        if a+b <= limit:
            offsets[a+b] += 1
        g = gcd(a, b)
        if g > 1:
            scales[g] += 1
            if b % a == 0:
                scales[b//a] += 1
    common = [x for x, n in offsets.most_common(8) if n >= 2]
    factors = [x for x, n in scales.most_common(8) if n >= 2 and x > 3]
    if common:
        return 'offset', common + factors
    if factors:
        return 'scale', factors
    return 'mixed', [2, 4, 16, 256, 65536]


def graph(task, pool, weave=False):
    start, goals, limit = task
    kind, hubs = structure(goals, limit)
    edges = defaultdict(list)
    depth = dict.fromkeys(start, 0)
    # Minimum witnessed depth gives a common acyclic ordering across programs.
    for program in pool:
        values, ops, parents, _, _ = trace(task, program)
        levels = [0]*len(start)
        for i in range(len(start), len(values)):
            a, b = parents[i]
            v = values[i]
            levels.append(max(levels[a], levels[b])+1)
            depth[v] = min(depth.get(v, levels[i]), levels[i])
            edges[v].append((ops[i], values[a], values[b]))
    # Include the incumbent's own order so it is always feasible.
    first = trace(task, pool[0])[0]
    order = list(dict.fromkeys(first))
    bank = set(order)
    for h in hubs:
        if 1 < h <= limit and h not in bank:
            depth.setdefault(h, 2)
    extra = sorted(depth.keys()-bank, key=lambda x: (depth[x], x))
    # Insert alternatives before targets, preserving the incumbent's relative order.
    if weave:
        # Keep the incumbent order and interleave other trees at comparable depths.
        merged = list(dict.fromkeys(start))
        cursor = 0
        for v in order[len(merged):]:
            while cursor < len(extra) and depth[extra[cursor]] <= depth[v]:
                merged.append(extra[cursor])
                cursor += 1
            merged.append(v)
        order = merged
    else:
        order = order[:len(set(start))] + extra + order[len(set(start)):]
    available = set()
    recipes = {}
    for v in order:
        if v in start:
            available.add(v)
            continue
        options = [e for e in edges[v] if e[1] in available and e[2] in available]
        def add(op, a, b):
            if b in available:
                options.append((op, a, b))
        for a in sorted(available):
            if a <= v//2:
                add('+', a, v-a)
            add('-', a, a-v)
            if a <= v//a and v % a == 0:
                add('*', a, v//a)
            if a >= v and a % v == 0:
                add('/', a, a//v)
        if options:
            recipes[v] = list(dict.fromkeys(options))
            available.add(v)
    return kind, recipes


def select(recipes, goals, budget):
    # Shared spine: charge each intermediate once regardless of fanout.
    model = cp_model.CpModel()
    used = {v: model.new_bool_var('') for v in recipes}
    choices = {}
    for v, options in recipes.items():
        flags = [model.new_bool_var('') for _ in options] if len(options)>1 else [used[v]]
        if len(options)>1:
            model.add(sum(flags) == used[v])
        for flag, (_, a, b) in zip(flags, options):
            for x in {a, b}:
                if x in used:
                    model.add_implication(flag, used[x])
        choices[v] = flags
    for v in goals:
        if v in used:
            model.add(used[v] == 1)
    model.minimize(sum(used.values()))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.max_deterministic_time = budget
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return {v: op for v, options in recipes.items()
            for op, flag in zip(options, choices[v]) if solver.value(flag)}


def schedule(task, selected, priority):
    start, goals, _ = task
    slots = {v: i for i, v in enumerate(start)}
    uses = Counter(x for _, a, b in selected.values() for x in {a, b})
    pending = dict(selected)
    result = []
    position = {v: i for i, v in enumerate(selected)}
    # Depth-first scheduling completes branches before opening more live ranges.
    if 2 <= priority < 6:
        position = {}
        def visit(v):
            if v in position or v not in selected:
                return
            _, a, b = selected[v]
            for x in ((a, b) if priority % 2 else (b, a)):
                visit(x)
            position[v] = len(position)
        for v in (goals if priority < 4 else reversed(goals)):
            visit(v)
        for v in selected:
            visit(v)
    while pending:
        ready = [v for v, (_, a, b) in pending.items() if a in slots and b in slots]
        if not ready:
            return None
        def rank(v):
            _, a, b = pending[v]
            freed = sum(uses[x] == 1 for x in {a, b}) + (not uses[v])
            if priority >= 6:
                # Vary how strongly early scheduling competes with freeing slots.
                return (position[v] - (1 << (priority - 6))*freed, position[v])
            return (-freed, position[v]) if priority == 1 else (position[v],)
        v = min(ready, key=rank)
        op, a, b = pending.pop(v)
        i, j = slots[a], slots[b]
        for x in {a, b}:
            uses[x] -= 1
        slots = {x: s for x, s in slots.items() if uses[x]}
        free = set(range(48))-set(slots.values())
        if not free:
            return None
        slots[v] = min(free)
        result.append([op, i, j, slots[v]])
    check(task, result)
    return result


def optimize(job):
    key, task, pool, budget, weave = job
    best = pool[0]
    kind, recipes = graph(task, pool, weave)
    selected = select(recipes, task[1], budget)
    status = 'timeout'
    if selected is not None:
        status = 'unchanged'
        if len(selected) < len(best):
            status = 'capacity'
            for policy in range(14):
                result = schedule(task, selected, policy)
                if result is not None:
                    best, status = result, 'improved'
                    break
    return key, best, kind, status


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('puzzles')
    parser.add_argument('output', type=Path)
    parser.add_argument('sources', type=Path, nargs='+')
    parser.add_argument('--budget', type=float, default=0.04)
    parser.add_argument('--weave', action='store_true')
    args = parser.parse_args()
    tasks = load(args.puzzles)
    pools = [verify(path, tasks) for path in args.sources]
    jobs = ((key, task, sorted([p[key] for p in pools], key=len), args.budget, args.weave)
            for key, task in tasks.items())
    programs, stats = {}, Counter()
    with ProcessPoolExecutor(4) as pool:
        for key, program, kind, status in pool.map(optimize, jobs, chunksize=4):
            programs[key] = program
            stats[kind, status] += 1
    print(stats)
    save(args.output, programs, tasks)


if __name__ == '__main__':
    main()
