"""Deterministic parallel portfolio search, starting from a verified CSV."""
import argparse
import csv
import json
import math
import random
import subprocess
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from santa import check, prune, verify


def improve(job):
    key, task, best, rounds, seed, mode = job
    rng = random.Random(f'{seed}-{key}')
    start, goals, limit = task
    order = goals.copy()
    rng.shuffle(order)
    current = len(best)
    for step in range(rounds):
        candidate = order.copy()
        if len(order) > 1:
            i, j = sorted(rng.sample(range(len(order)), 2))
            candidate[i:j+1] = reversed(candidate[i:j+1])
        base = rng.choice([3, 4, 6, 8])
        width = rng.choice([6, 10, 16, 24])
        weight = rng.choice([0.32, 0.41, 0.52, 0.65])
        args = [limit, len(start), len(goals), base, width, mode, 1, *start,
                *candidate, weight]
        raw = subprocess.check_output(['./solver'], text=True, timeout=30,
                                      input=' '.join(map(str, args)))
        program = prune(task, json.loads(raw))
        score = check(task, program)
        temperature = 6 * 0.5**step
        if score <= current or rng.random() < math.exp((current-score)/temperature):
            current, order = score, candidate
        if score < len(best):
            best = program
    return key, best


def save(path, programs, tasks):
    temp = path.with_suffix('.csv.tmp')
    with temp.open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['id', 'program'])
        for key in tasks:
            writer.writerow([key, json.dumps(programs[key], separators=(',', ':'))])
    verify(temp, tasks)
    temp.replace(path)


def load(path):
    with open(path, encoding='utf-8-sig') as f:
        tasks = {r['id']: (json.loads(r['starting_values']), json.loads(r['targets']),
                           int(r['value_limit'])) for r in csv.DictReader(f)}
    if set(tasks) != {f'scored_{i:04d}' for i in range(1, 1001)}:
        raise ValueError('incomplete input')
    return tasks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('puzzles')
    parser.add_argument('--output', type=Path, default=Path('submission.csv'))
    parser.add_argument('--seed', type=int, default=26)
    parser.add_argument('--rounds', type=int, default=2)
    parser.add_argument('--mode', type=int, choices=[2, 3, 4], default=3)
    args = parser.parse_args()
    tasks = load(args.puzzles)
    programs = verify(args.output, tasks)
    # Spend more time on rows with the most instructions beyond mandatory hits.
    priority = sorted(tasks, key=lambda k: len(programs[k])-len(tasks[k][1]), reverse=True)
    with ProcessPoolExecutor(4) as pool:
        futures = [pool.submit(improve, (k, tasks[k], programs[k], args.rounds +
                                         (i < 200), args.seed, args.mode))
                   for i, k in enumerate(priority)]
        for count, future in enumerate(as_completed(futures), 1):
            key, program = future.result()
            programs[key] = program
            if count % 250 == 0:
                save(args.output, programs, tasks)


if __name__ == '__main__':
    main()
