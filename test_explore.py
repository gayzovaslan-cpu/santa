import unittest

from explore import inverse, macro, prune, run
from santa import check


class SearchTests(unittest.TestCase):
    def test_shortcut(self):
        task = ([1, 2, 3], [8], 100)
        program = [['+', 1, 2, 3], ['+', 3, 1, 4], ['+', 4, 0, 5]]
        for patterns in ([['mul2', 'mul2']], None):
            with self.subTest(patterns=patterns):
                _, result, stats = run(('toy', task, program, patterns, 128))
                self.assertEqual(check(task, result), 2)
                if patterns is None:
                    self.assertGreater(stats['restored'], 0)

    def test_reject_cycle(self):
        self.assertIsNone(prune(([1], [3], 10), {2: ('-', 3, 1), 3: ('+', 2, 1)}))

    def test_limits(self):
        self.assertIsNone(macro(7, ['d2'], {2, 7}, 20))
        self.assertIsNone(macro(7, ['square'], {7}, 20))
        self.assertEqual(macro(3, ['q12'], {3, 12}, 20)[0], 4)

    def test_inverse(self):
        for v in range(1, 21):
            for a in range(1, 21):
                for x, (op, left, right) in inverse(v, a, 20):
                    self.assertTrue(1 <= x <= 20)
                    check(([left, right], [v], 20), [[op, 0, 1, 2]])
