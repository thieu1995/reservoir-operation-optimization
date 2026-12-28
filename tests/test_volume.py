import unittest

from examples.pareto_comparison import hypervolume


class HypervolumeTests(unittest.TestCase):
    def test_overlap_duplicates_and_dominated_boxes(self):
        points = [[1, 2], [2, 1], [1, 2], [2, 2], [5, 0]]
        self.assertEqual(hypervolume(points, [3, 3]), 3.)
        self.assertEqual(hypervolume([p + [1] for p in points], [3, 3, 3]), 6.)
        self.assertEqual(hypervolume([], [3, 3]), 0.)
