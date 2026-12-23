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


class OptimizerTest(unittest.TestCase):
    def test_graph_after_overwrite(self):
        from analyze import trace
        task = ([2, 3], [6, 9], 10)
        values, _, parents, uses, masks = trace(task, [['*', 0, 1, 0], ['+', 0, 1, 0]])
        self.assertEqual(values, [2, 3, 6, 9])
        self.assertEqual(parents[-1], (2, 1))
        self.assertEqual(uses[1], 2)
        self.assertEqual(masks[2], 3)

    def test_repair(self):
        from repair import repair
        task = ([1, 2, 3], [6], 10)
        _, program = repair(('demo', task, [['+', 1, 2, 3], ['+', 3, 0, 3]]))
        self.assertEqual(check(task, program), 1)

    def test_alternatives(self):
        from repair import alternatives
        from analyze import OPS
        memory = [None, 1, 2, 5, 6, 7, 21]
        for target in range(1, 50):
            expected = {(op, i, j) for i, a in enumerate(memory) if a
                        for j, b in enumerate(memory) if b
                        for op, fn in OPS.items() if (op != '/' or a % b == 0)
                        and fn(a, b) == target}
            self.assertEqual(set(alternatives(memory, target)), expected)
