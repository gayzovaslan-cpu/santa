"""Trace register writes as a DAG. Only aggregate statistics leave the analyzer."""
import argparse
import csv
import json
from collections import Counter
from operator import add, sub, mul, floordiv
from santa import check

OPS = {'+': add, '-': sub, '*': mul, '/': floordiv}


def trace(task, program):
    check(task, program)
    start, goals, _ = task
    values = start.copy()
    slots = list(range(len(start))) + [None] * (48-len(start))
    parents = [()] * len(start)
    labels = ['input'] * len(start)
    uses = Counter()
    for op, i, j, d in program:
        a, b = slots[i], slots[j]
        slots[d] = len(values)
        values.append(OPS[op](values[a], values[b]))
        labels.append(op)
        parents.append((a, b))
        uses.update({a, b})
    masks = [1 << goals.index(v) if v in goals else 0 for v in values]
    for n in reversed(range(len(values))):
        for p in parents[n]:
            masks[p] |= masks[n]
    return values, labels, parents, uses, masks


def summarize(puzzles, submission):
    with open(submission) as f:
        programs = {r['id']: json.loads(r['program']) for r in csv.DictReader(f)}
    stats, hubs, patterns = Counter(), Counter(), Counter()
    with open(puzzles) as f:
        for row in csv.DictReader(f):
            task = (json.loads(row['starting_values']), json.loads(row['targets']),
                    int(row['value_limit']))
            program = programs.pop(row['id'])
            values, labels, parents, uses, masks = trace(task, program)
            group = 'large' if len(task[1]) >= 28 else 'small'
            stats[group] += len(program)
            for i, v in enumerate(values):
                if not parents[i]:
                    continue
                if uses[i] >= 2:
                    stats['shared'] += 1
                if masks[i].bit_count() >= 5:
                    hubs[v] += 1
                if v in task[1]:
                    patterns[labels[i], *sorted(labels[p] for p in parents[i])] += 1
    if programs:
        raise ValueError('extra programs')
    print(submission, stats, hubs.most_common(10), patterns.most_common(5))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('puzzles')
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()
    for path in args.files:
        summarize(args.puzzles, path)
