import unittest

from schedkit import merge_intervals, overlap_minutes, parse_duration, round_to_slot


class BasicTests(unittest.TestCase):
    def test_merge_overlapping(self):
        self.assertEqual(merge_intervals([(1, 5), (4, 8)]), [(1, 8)])

    def test_merge_touching(self):
        self.assertEqual(merge_intervals([(5, 8), (1, 3), (3, 4)]), [(1, 4), (5, 8)])

    def test_overlap(self):
        self.assertEqual(overlap_minutes((0, 10), (5, 20)), 5)

    def test_no_overlap(self):
        self.assertEqual(overlap_minutes((0, 10), (20, 30)), 0)

    def test_duration(self):
        self.assertEqual(parse_duration("1h30m"), 5400)

    def test_round_down(self):
        self.assertEqual(round_to_slot(29, mode="down"), 15)


if __name__ == "__main__":
    unittest.main()
