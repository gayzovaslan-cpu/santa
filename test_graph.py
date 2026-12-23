import unittest
from importlib.util import find_spec

if find_spec('ortools'):
    from graph import optimize, schedule, structure
    from santa import check


@unittest.skipUnless(find_spec('ortools'), 'install requirements.txt for CP-SAT')
class GraphTest(unittest.TestCase):
    def test_share(self):
        task = ([1, 2, 3], [6, 7], 10)
        program = [['+', 1, 2, 3], ['+', 3, 0, 4], ['+', 4, 0, 5]]
        for weave in (True, False):
            _, best, _, status = optimize(('toy', task, [program], 0.1, weave))
            self.assertEqual(status, 'improved')
            self.assertEqual(check(task, best), 2)

    def test_schedule(self):
        task = ([1, 2], [4, 5, 6], 6)
        recipes = {4: ('*', 2, 2), 5: ('+', 4, 1), 6: ('+', 4, 2)}
        for policy in range(14):
            self.assertEqual(check(task, schedule(task, recipes, policy)), 3)

    def test_groups(self):
        self.assertEqual(structure([3, 6, 9], 12)[0], 'offset')
        self.assertEqual(structure([10, 15, 55], 55)[0], 'scale')
        self.assertEqual(structure([7, 11], 12)[0], 'mixed')
