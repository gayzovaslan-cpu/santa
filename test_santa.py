import unittest

from santa import check, prune


class CalculatorTest(unittest.TestCase):
    def test_overwrite_and_prune(self):
        task = ([1, 2, 3], [35, 36, 37], 37)
        program = [['+', 1, 2, 4], ['*', 2, 1, 3], ['*', 3, 3, 3],
                   ['-', 3, 0, 4], ['+', 3, 0, 3]]
        self.assertEqual(check(task, prune(task, program)), 4)

    def test_exact_division(self):
        self.assertEqual(check(([6, 3], [2], 6), [['/', 0, 1, 0]]), 1)

    def test_invalid(self):
        for p in ([], [['/', 1, 0, 2]], [['-', 0, 0, 2]], [['+', 1, 1, 0]],
                  [['+', 2, 0, 1]], [['+', 0, 0, 48]], [['+', 0, 0, 2]]*4097):
            with self.subTest(p=p[:1]), self.assertRaises(ValueError):
                check(([2, 3], [4], 5), p)
