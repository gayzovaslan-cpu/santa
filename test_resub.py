import subprocess
import tempfile
import unittest
from pathlib import Path

from analyze import OPS
from resub import cones, rebuild, search
from santa import check


def expand(values, limit):
    for a in values:
        for b in values:
            for op, fn in OPS.items():
                if op == '/' and a % b:
                    continue
                v = fn(a, b)
                if 0 < v <= limit and v not in values:
                    yield v


class ResubTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = Path(cls.tmp.name) / 'resub'
        subprocess.run(['g++', '-std=c++17', 'resub.cpp', '-o', cls.exe], check=True)

    def test_brute_force(self):
        for bank in ([2, 5], [3], [4, 7, 11]):
            states = {frozenset(bank)}
            distances = dict.fromkeys(bank, 0)
            for depth in (1, 2, 3):
                states = {state | {v} for state in states for v in expand(state, 34)}
                for s in states:
                    for x in s:
                        distances.setdefault(x, depth)
            for x in range(1, 35):
                _, plans = search(self.exe, 34, x, 3, bank, 0)
                self.assertEqual(len(plans[0]) if plans else None, distances.get(x), (bank, x))
                for plan in plans:
                    available = set(bank)
                    for op, a, b, v in plan:
                        self.assertTrue({a, b} <= available)
                        self.assertTrue(op != '/' or a % b == 0)
                        self.assertEqual(OPS[op](a, b), v)
                        self.assertTrue(1 <= v <= 34)
                        available.add(v)
                    self.assertIn(x, available)

    def test_replace(self):
        task = ([2, 3], [8, 9, 12], 12)
        program = [['+', 0, 0, 2], ['+', 2, 1, 2], ['-', 2, 0, 2],
                   ['+', 2, 1, 3], ['+', 2, 2, 4], ['+', 4, 0, 5],
                   ['-', 5, 1, 6]]
        # Three different targets depend on 5, which can be made in one step.
        root, cut, bank, steps = next(cones(task, program))
        self.assertEqual(bank, [2, 3])
        self.assertEqual(len(cut), 3)
        _, plans = search(self.exe, 12, steps[root][-1], 2, bank, 0)
        self.assertEqual(check(task, rebuild(task, steps, cut, plans[0])), 5)

    def test_maximum(self):
        _, plans = search(self.exe, 10**18, 10**18, 2, [10**9, 10**18-1], 0)
        self.assertEqual(len(plans[0]), 1)
