"""Learn unary calculation chains on exact constants with Stitch."""
from collections import Counter
import json
import re
from pathlib import Path
from analyze import trace
from optimize import load
from santa import verify


def chains(task, program):
    values, ops, parents, _, _ = trace(task, program)
    def walk(i, path):
        if not parents[i] or len(path) == 5:
            return
        a, b = parents[i]
        if a == b:
            if ops[i] in ('*', '+'):
                token = 'square' if ops[i] == '*' else 'mul2'
                yield from extend(a, path + (token,))
            return
        for child, c, codes in [(a, b, 'asmd'), (b, a, 'armq')]:
            if values[c] <= 65536:
                token = codes['+-*/'.index(ops[i])] + str(values[c])
                yield from extend(child, path + (token,))

    def extend(i, path):
        if len(path) >= 2:
            yield path
        yield from walk(i, path)

    for i in range(len(task[0]), len(values)):
        yield from walk(i, ())


def learn(tasks, programs):
    import stitch_core
    counts = Counter(path for k in tasks for path in chains(tasks[k], programs[k]))
    corpus = []
    for path, count in counts.most_common(500):
        for j in range(min(count, 8)):
            corpus.append(''.join('('+s+' ' for s in path)+f'x{len(corpus)}'+')'*len(path))
    learned = stitch_core.compress(corpus, iterations=32, max_arity=1, threads=1)
    definitions = {}
    for fn in learned.abstractions:
        tokens = re.findall(r'[^() ]+', fn.body)
        if fn.arity != 1 or tokens[-1] != '#0':
            continue
        definitions[fn.name] = [op for t in tokens[:-1] for op in definitions.get(t, [t])]
    return {'examples': len(corpus), 'abstractions': [str(a) for a in learned.abstractions],
            'patterns': list(definitions.values())}


if __name__ == '__main__':
    import sys
    tasks = load(sys.argv[1])
    programs = verify(Path('public_mix/submission.csv'), tasks)
    result = learn(tasks, programs)
    print(result['examples'], result['patterns'])
    Path('patterns.json').write_text(json.dumps(result, indent=2)+'\n')
