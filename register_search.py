"""Merge repeated results, then beam-search valid schedules under 48 slots."""
import argparse
from heapq import nsmallest
from pathlib import Path

from explore import recipes, prune
from graph import schedule
from optimize import load, save
from santa import check, verify


def reorder(task, graph, width, window):
    start = task[0]
    values = start + list(graph)
    index = {x: i for i, x in enumerate(values)}
    parents = [()] * len(start)
    children = [0] * len(values)
    required = [0] * len(start)
    for v, (_, a, b) in graph.items():
        deps = {index[a], index[b]}
        parents.append(deps)
        required.append(sum(1 << p for p in deps))
        for p in deps:
            children[p] |= 1 << index[v]
    # Identical sets of computed values have the same remaining consumers.
    initial = (1 << len(start)) - 1
    live = sum(bool(children[i]) for i in range(len(start)))
    beam = {initial: (0, live, ())}
    for depth in range(len(start), len(values)):
        candidates = {}
        cutoff = (1 << min(depth + window, len(values))) - 1
        for done, (cost, live, order) in beam.items():
            ready = cutoff & ~done
            while ready:
                bit = ready & -ready
                ready -= bit
                i = bit.bit_length() - 1
                if required[i] & ~done:
                    continue
                new = done | bit
                if new in candidates:
                    continue
                remaining = live - sum(not (children[p] & ~new) for p in parents[i])
                if remaining >= 48:
                    continue
                count = remaining + bool(children[i])
                drift = cost + i - depth
                candidates[new] = (drift, count, (order, i))
        if not candidates:
            return None
        keep = nsmallest(width, candidates, key=lambda x: candidates[x][0] + 8*candidates[x][1])
        beam = {x: candidates[x] for x in keep}
    order = next(iter(beam.values()))[2]
    sequence = []
    while order:
        order, i = order
        sequence.append(values[i])
    return schedule(task, {v: graph[v] for v in reversed(sequence)}, 0)


def improve(task, program, width, window):
    graph = recipes(task, program)
    if len(graph) == len(program):
        return program
    selected = prune(task, graph)
    graph = {v: graph[v] for v in graph if v in selected}
    result = reorder(task, graph, width, window)
    if result is not None and check(task, result) < len(program):
        return result
    return program


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('puzzles')
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--width', type=int, default=512)
    parser.add_argument('--window', type=int, default=16)
    args = parser.parse_args()
    if args.output.exists() or min(args.width, args.window) < 1:
        parser.error('use a new output file and positive search parameters')
    tasks = load(args.puzzles)
    programs = verify(args.source, tasks)
    for k, task in tasks.items():
        old = programs[k]
        programs[k] = improve(task, old, args.width, args.window)
        if len(programs[k]) < len(old):
            print(k, len(old), len(programs[k]))
    save(args.output, programs, tasks)


if __name__ == '__main__':
    main()
