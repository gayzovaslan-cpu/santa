"""Replace two private branches with a jointly constructed intermediate."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, combinations_with_replacement
from pathlib import Path

from explore import inverse, prune, recipes
from graph import schedule
from optimize import load, save
from santa import check, verify


def improve(job):
    key, task, best = job
    graph = recipes(task, best)
    bank = set(task[0]) | graph.keys()
    limit = task[2]
    uses = Counter(task[1])
    for _, a, b in graph.values():
        uses.update({a, b})
    roots = [v for v, (_, a, b) in graph.items()
             if any(x in graph and uses[x] == 1 for x in {a, b})]
    # For each missing number x, list the outputs reachable with x and a known operand.
    links = defaultdict(list)
    for v in roots:
        for a in bank:
            if a != v:
                for x, op in inverse(v, a, limit):
                    if x not in bank:
                        links[x].append((v, op))
    attempts = 0
    shared = {x for x, ops in links.items() if ops[0][0] != ops[-1][0]}
    for a, b in combinations_with_replacement(sorted(bank), 2):
        ways = [(a+b, ('+', a, b)), (b-a, ('-', b, a)), (a*b, ('*', a, b))]
        if b % a == 0:
            ways.append((b//a, ('/', b, a)))
        for x, first in ways:
            if x not in shared:
                continue
            options = links[x]
            for (u, left), (v, right) in combinations(options, 2):
                if u == v or a in (u, v) or b in (u, v):
                    continue
                attempts += 1
                selected = prune(task, graph | {x: first, u: left, v: right})
                if selected is None or len(selected) >= len(best):
                    continue
                for priority in range(14):
                    result = schedule(task, selected, priority)
                    if result is not None and check(task, result) < len(best):
                        best = result
                        break
    return key, best, attempts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('puzzles')
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--passes', type=int, default=1)
    args = parser.parse_args()
    if args.passes < 1:
        parser.error('passes must be positive')
    if args.output.exists():
        parser.error('choose a new output file')
    tasks = load(args.puzzles)
    programs = verify(args.source, tasks)
    attempts = 0
    with ProcessPoolExecutor(args.workers) as pool:
        jobs = [(k, tasks[k], p) for k, p in programs.items()]
        for _ in range(args.passes):
            pending = []
            for k, program, count in pool.map(improve, jobs):
                attempts += count
                if len(program) < len(programs[k]):
                    print(k, len(programs[k]), len(program), flush=True)
                    programs[k] = program
                    pending.append((k, tasks[k], program))
            if not pending:
                break
            jobs = pending
    print('candidate pairs', attempts)
    save(args.output, programs, tasks)


if __name__ == '__main__':
    main()
