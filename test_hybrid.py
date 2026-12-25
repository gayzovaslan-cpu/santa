import subprocess
import tempfile
import unittest
from pathlib import Path

from hybrid import search
from santa import check


class HybridTest(unittest.TestCase):
    def test_search(self):
        task = ([3, 7, 11, 13], [21, 23], 50)
        first = [['+', 0, 2, 4], ['+', 4, 1, 5], ['+', 0, 3, 6], ['+', 6, 1, 7]]
        other = [['+', 1, 2, 4], ['+', 4, 0, 5], ['+', 1, 3, 6], ['+', 6, 0, 7]]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'hybrid'
            subprocess.run(['g++', '-std=c++17', 'hybrid.cpp', '-o', exe], check=True)
            job = ('toy', task, first, [first, other], exe, 42, 512, 4)
            key, result, stats = search(job)
            self.assertEqual(search(job), (key, result, stats))
            self.assertLess(check(task, result), len(first))
            for field in ('lns_changed', 'cross_changed', 'mutate_changed', 'uphill'):
                self.assertGreater(stats[field], 0)
            minimal = [['+', 0, 1, 0]]
            self.assertEqual(search(('short', ([1, 2], [3], 3), minimal,
                                     [minimal], exe, 1, 32, 1))[1], minimal)
