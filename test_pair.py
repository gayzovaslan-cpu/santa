import unittest
from register_search import improve as reorder
from shared_pair import improve
from santa import check


class PairTest(unittest.TestCase):
    def test_pair(self):
        task = ([3, 7, 11, 13], [21, 23], 50)
        program = [['+', 0, 2, 4], ['+', 4, 1, 5], ['+', 0, 3, 6], ['+', 6, 1, 7]]
        _, result, attempts = improve(('toy', task, program))
        self.assertGreater(attempts, 0)
        self.assertEqual(check(task, result), 3)

    def test_repeat(self):
        task = ([3, 7, 11, 13], [21, 23], 50)
        program = [['+', 0, 1, 4], ['+', 4, 2, 4], ['+', 0, 1, 4], ['+', 4, 3, 4]]
        self.assertEqual(check(task, reorder(task, program, 8, 8)), 3)
