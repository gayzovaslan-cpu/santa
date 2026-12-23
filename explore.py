"""Independent Stitch and archive-based Go-Explore experiments on value DAGs."""
import argparse
import json
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analyze import trace
from graph import schedule
from optimize import load, save
from santa import check, verify


def recipes(task, program):
    values, ops, parents, _, _ = trace(task, program)
    graph = {}
    for i in range(len(task[0]), len(values)):
        a, b = parents[i]
        if values[i] not in task[0]:
            graph.setdefault(values[i], (ops[i], values[a], values[b]))
    return graph


def prune(task, graph):
    seen = set(task[0])
    active = set()
    result = {}

    def visit(v):
        if v in seen:
            return True
        if v in active or v not in graph:
            return False
        active.add(v)
        _, a, b = graph[v]
        if not visit(a) or not visit(b):
            return False
        active.remove(v)
        result[v] = graph[v]
        seen.add(v)
        return True

    if all(visit(v) for v in task[1]):
        return result


def inverse(v, a, limit):
    if v > a:
        yield v-a, ('+', a, v-a)
    if v+a <= limit:
        yield v+a, ('-', v+a, a)
    if a > v:
        yield a-v, ('-', a, a-v)
    if v % a == 0:
        yield v//a, ('*', a, v//a)
    if a % v == 0:
        yield a//v, ('/', a, a//v)
    if v*a <= limit:
        yield v*a, ('/', v*a, a)


def macro(x, pattern, bank, limit):
    plan = {}
    for token in reversed(pattern):
        if token in ('square', 'mul2'):
            op, a, b = '*' if token == 'square' else '+', x, x
        else:
            c = int(token[1:])
            if c not in bank:
                return
            op = dict(zip('asrmdq', '+--*//'))[token[0]]
            a, b = (c, x) if token[0] in 'rq' else (x, c)
        if op == '/' and a % b:
            return
        x = {'+': a+b, '-': a-b, '*': a*b, '/': a//b}[op]
        if not 1 <= x <= limit:
            return
        if x in bank:
            plan.clear()
        else:
            plan[x] = op, a, b
    return x, plan, (op, a, b)


def stitch(task, graph, patterns, stats):
    bank = set(task[0]) | graph.keys()
    limit = task[2]
    plans = {}
    uses = Counter(task[1])
    for _, a, b in graph.values():
        uses.update({a, b})
    roots = {v for v, (_, a, b) in graph.items()
             if any(p in graph and uses[p] == 1 for p in (a, b))}
    for x in sorted(bank):
        for pattern in patterns:
            match = macro(x, pattern, bank, limit)
            if not match:
                continue
            stats['legal'] += 1
            y, plan, last = match
            if y in bank:
                if y in roots and last != graph[y]:
                    # Recompute the prefix to retain fresh intermediate steps.
                    prefix = macro(x, pattern[1:], bank, limit)[1] if len(pattern)>1 else {}
                    yield graph | prefix | {y: last}
            elif y not in plans or len(plan) < len(plans[y]):
                plans[y] = plan
    for v in sorted(roots):
        for a in bank:
            for x, op in inverse(v, a, limit):
                if x in plans:
                    yield graph | plans[x] | {v: op}


def mutate(task, graph, rng):
    """Try alternate factorizations using an existing or one new value."""
    bank = set(task[0]) | graph.keys()
    limit = task[2]
    v = rng.choice(list(graph))
    op, a, b = graph[v]
    local = [p for child in (a, b) if child in graph for p in graph[child][1:]]
    rng.shuffle(local)
    operands = list(bank)
    rng.shuffle(operands)
    for fixed in local + operands[:4]:
        if fixed == v:
            continue
        options = list(inverse(v, fixed, limit))
        rng.shuffle(options)
        for x, last in options:
            if x == v or last == graph[v] or (op in '+*' and last == (op, b, a)):
                continue
            if x in bank:
                yield graph | {v: last}
                continue
            for y in [a, b] + local + operands[:8]:
                if y == v:
                    continue
                for z, first in inverse(x, y, limit):
                    if z != v and z in bank:
                        yield graph | {x: first, v: last}
                        break
                else:
                    continue
                break


def explore(task, graph, rng, steps, stats):
    """Restore a low-visit archive cell, then branch and try to reuse new values."""
    archive = [graph]
    seen = {frozenset(graph.items())}
    visits = Counter()
    for _ in range(steps):
        idx = min(rng.choices(range(len(archive)), k=3), key=lambda i: (visits[i], len(archive[i])))
        visits[idx] += 1
        stats['restored'] += int(idx != 0)
        base = archive[idx]
        for trial in mutate(task, base, rng):
            child = prune(task, trial)
            if child is None or len(child) > len(graph)+3:
                continue
            cell = frozenset(child.items())
            if cell in seen:
                continue
            seen.add(cell)
            archive.append(child)
            stats['new_cells'] += 1
            yield child
            bank = set(task[0]) | child.keys()
            for x in child.keys() - base.keys():
                for v in child:
                    if v == x:
                        continue
                    for y, last in inverse(v, x, task[2]):
                        if y in bank and y != v and x not in child[v][1:]:
                            yield child | {v: last}
            break


def run(item):
    key, task, best, patterns, steps = item
    graph = recipes(task, best)
    stats = Counter()
    candidates = (stitch(task, graph, patterns, stats) if patterns else
                  explore(task, graph, random.Random(key), steps, stats))
    for candidate in candidates:
        stats['attempts'] += 1
        selected = prune(task, candidate)
        if selected is None or len(selected) >= len(best):
            continue
        stats['shorter_graphs'] += 1
        for priority in range(14):
            program = schedule(task, selected, priority)
            if program is not None and check(task, program) < len(best):
                best = program
                break
    return key, best, stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('puzzles')
    parser.add_argument('method', choices=['stitch', 'explore'])
    parser.add_argument('--steps', type=int, default=128)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    tasks = load(args.puzzles)
    programs = verify(Path('public_mix/submission.csv'), tasks)
    patterns = None
    if args.method == 'stitch':
        patterns = json.loads(Path('patterns.json').read_text())['patterns']
        if not patterns:
            raise ValueError('no patterns')
    total = Counter()
    gains = {}
    items = [(k, t, programs[k], patterns, args.steps) for k, t in tasks.items()]
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (k, program, stats) in enumerate(pool.map(run, items), 1):
            total.update(stats)
            if len(program) < len(programs[k]):
                gains[k] = len(programs[k])-len(program)
                programs[k] = program
            if i % 100 == 0:
                print(i, total, gains, flush=True)
    args.out.mkdir(exist_ok=True, parents=True)
    save(args.out/'submission.csv', programs, tasks)
    report = dict(method=args.method, stats=total, gains=gains, score=sum(map(len, programs.values())))
    if not patterns:
        report['steps'] = args.steps
    (args.out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report)


if __name__ == '__main__':
    main()
