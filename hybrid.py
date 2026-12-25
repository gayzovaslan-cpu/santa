"""Run independent C++ annealing searches in parallel and replay all winners."""
import argparse
import csv
import json
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from explore import recipes, prune
from graph import schedule
from optimize import load, save
from santa import check, verify


def search(job):
    key, task, best, parents, exe, seed, rounds, chains = job
    start, goals, limit = task
    graphs = []
    for p in parents:
        graph = prune(task, recipes(task, p))
        if graph is not None and graph not in graphs:
            graphs.append(graph)
    lines = [f'{seed} {rounds} {chains} {limit} {len(best)} {len(start)} {len(goals)} {len(graphs)}',
             ' '.join(map(str, start)), ' '.join(map(str, goals))]
    for graph in graphs:
        lines.append(str(len(graph)))
        lines.extend(f'{v} {op} {a} {b}' for v, (op, a, b) in graph.items())
    out = subprocess.run([exe], input='\n'.join(lines)+'\n', text=True,
                         stdout=subprocess.PIPE, check=True)
    rows = iter(out.stdout.splitlines())
    fields = 'lns cross mutate lns_changed cross_changed mutate_changed uphill candidates'
    stats = Counter(dict(zip(fields.split(), map(int, next(rows).split()), strict=True)))
    stats['multiple_parents'] = int(len(graphs) > 1)
    for _ in range(stats['candidates']):
        graph = {}
        for _ in range(int(next(rows))):
            v, op, a, b = next(rows).split()
            graph[int(v)] = (op, int(a), int(b))
        if len(graph) >= len(best):
            continue
        selected = prune(task, graph)
        if selected is None or len(selected) != len(graph):
            raise ValueError(key)
        for priority in range(14):
            program = schedule(task, selected, priority)
            if program is not None and check(task, program) < len(best):
                best = program
                break
    return key, best, stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('puzzles')
    parser.add_argument('output', type=Path)
    parser.add_argument('--base', type=Path, default=Path('public_v992/submission.csv'))
    parser.add_argument('--bank', type=Path)
    parser.add_argument('--engine', type=Path, default=Path('hybrid'))
    parser.add_argument('--rounds', type=int, default=512)
    parser.add_argument('--chains', type=int, default=4)
    parser.add_argument('--seed', type=int, default=12026)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if args.output.exists() or min(args.rounds, args.chains, args.workers) < 1:
        parser.error('choose a new output directory and positive search parameters')
    tasks = load(args.puzzles)
    programs = verify(args.base, tasks)
    pool = {k: [p] for k, p in programs.items()}
    if args.bank:
        with args.bank.open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                k = row['id']
                p = json.loads(row['program'])
                check(tasks[k], p)
                if p != programs[k]:
                    pool[k].append(p)
    jobs = [(k, t, programs[k], pool[k], args.engine.resolve(), (args.seed+i) % 2147483647,
             args.rounds, args.chains) for i, (k, t) in enumerate(tasks.items())]
    stats, gains = Counter(), {}
    with ProcessPoolExecutor(args.workers) as workers:
        for i, (k, p, counts) in enumerate(workers.map(search, jobs), 1):
            stats.update(counts)
            if len(p) < len(programs[k]):
                gains[k] = len(programs[k])-len(p)
                programs[k] = p
            if i % 100 == 0:
                print(i, stats, sum(gains.values()), flush=True)
    args.output.mkdir(parents=True)
    save(args.output/'submission.csv', programs, tasks)
    report = dict(rounds=args.rounds, chains=args.chains, seed=args.seed, stats=stats,
                  gains=gains, score=sum(map(len, programs.values())))
    (args.output/'report.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
