import datetime
import unittest

from schedkit import (free_slots, merge_intervals, next_occurrence, overlap_minutes,
                      parse_duration, round_to_slot, split_by_day, total_busy)

D = datetime.date


class Hidden(unittest.TestCase):
    # merge_intervals
    def test_m1_touching(self):
        self.assertEqual(merge_intervals([(1, 3), (3, 4)]), [(1, 4)])
    def test_m2_contained(self):
        self.assertEqual(merge_intervals([(0, 100), (10, 20), (30, 40)]), [(0, 100)])
    def test_m3_unsorted_chain(self):
        self.assertEqual(merge_intervals([(8, 10), (1, 4), (3, 6), (6, 8)]), [(1, 10)])
    def test_m4_input_untouched(self):
        data = [(5, 6), (1, 2)]
        merge_intervals(data)
        self.assertEqual(data, [(5, 6), (1, 2)])
    # total_busy
    def test_t1_overlap_once(self):
        self.assertEqual(total_busy([(0, 10), (5, 15)]), 15)
    def test_t2_contained(self):
        self.assertEqual(total_busy([(0, 60), (10, 20), (100, 110)]), 70)
    def test_t3_empty(self):
        self.assertEqual(total_busy([]), 0)
    # overlap_minutes
    def test_o1_none(self):
        self.assertEqual(overlap_minutes((0, 10), (20, 30)), 0)
    def test_o2_touching(self):
        self.assertEqual(overlap_minutes((0, 10), (10, 30)), 0)
    def test_o3_contained(self):
        self.assertEqual(overlap_minutes((0, 100), (40, 50)), 10)
    # free_slots
    def test_f1_basic(self):
        self.assertEqual(free_slots([(60, 120)], 0, 180), [(0, 60), (120, 180)])
    def test_f2_outside_day(self):
        self.assertEqual(free_slots([(-30, 30), (150, 400)], 0, 180), [(30, 150)])
    def test_f3_trailing_exact_min_len(self):
        self.assertEqual(free_slots([(0, 150)], 0, 180, min_len=30), [(150, 180)])
    def test_f4_busy_entirely_outside(self):
        self.assertEqual(free_slots([(300, 400)], 0, 180), [(0, 180)])
    def test_f5_min_len_filters(self):
        self.assertEqual(free_slots([(10, 50), (55, 100)], 0, 120, min_len=10), [(0, 10), (100, 120)])
    def test_f6_overlapping_busy(self):
        self.assertEqual(free_slots([(10, 50), (20, 30), (40, 70)], 0, 100), [(0, 10), (70, 100)])
    def test_f7_no_busy(self):
        self.assertEqual(free_slots([], 0, 60), [(0, 60)])
    # parse_duration
    def test_p1_combo(self):
        self.assertEqual(parse_duration("1h 5m 30s"), 3930)
    def test_p2_upper(self):
        self.assertEqual(parse_duration("2H"), 7200)
    def test_p3_seconds(self):
        self.assertEqual(parse_duration(" 90s "), 90)
    def test_p4_empty(self):
        with self.assertRaises(ValueError):
            parse_duration("")
    def test_p5_blank(self):
        with self.assertRaises(ValueError):
            parse_duration("   ")
    def test_p6_wrong_order(self):
        with self.assertRaises(ValueError):
            parse_duration("30m1h")
    def test_p7_garbage(self):
        with self.assertRaises(ValueError):
            parse_duration("1h30")
    # round_to_slot
    def test_r1_half_up(self):
        self.assertEqual(round_to_slot(30, slot=20), 40)
    def test_r2_nearest_down(self):
        self.assertEqual(round_to_slot(22), 15)
    def test_r3_up_exact(self):
        self.assertEqual(round_to_slot(45, mode="up"), 45)
    def test_r4_up(self):
        self.assertEqual(round_to_slot(46, mode="up"), 60)
    def test_r5_bad_mode(self):
        with self.assertRaises(ValueError):
            round_to_slot(15, mode="sideways")
    def test_r6_half_up_default(self):
        self.assertEqual(round_to_slot(10, slot=20), 20)
    # next_occurrence
    def test_n1_on_occurrence(self):
        self.assertEqual(next_occurrence(D(2026, 1, 1), 7, D(2026, 1, 8)), D(2026, 1, 15))
    def test_n2_on_first(self):
        self.assertEqual(next_occurrence(D(2026, 1, 1), 7, D(2026, 1, 1)), D(2026, 1, 8))
    def test_n3_between(self):
        self.assertEqual(next_occurrence(D(2026, 1, 1), 7, D(2026, 1, 10)), D(2026, 1, 15))
    def test_n4_before(self):
        self.assertEqual(next_occurrence(D(2026, 1, 10), 3, D(2025, 12, 1)), D(2026, 1, 10))
    def test_n5_invalid(self):
        with self.assertRaises(ValueError):
            next_occurrence(D(2026, 1, 1), 0, D(2026, 1, 2))
    def test_n6_daily(self):
        self.assertEqual(next_occurrence(D(2026, 2, 27), 1, D(2026, 2, 28)), D(2026, 3, 1))
    # split_by_day
    def test_s1_cross_midnight(self):
        self.assertEqual(split_by_day(1400, 1500), [(0, 1400, 1440), (1, 0, 60)])
    def test_s2_exact_midnight_end(self):
        self.assertEqual(split_by_day(1000, 1440), [(0, 1000, 1440)])
    def test_s3_three_days(self):
        self.assertEqual(split_by_day(1430, 2890), [(0, 1430, 1440), (1, 0, 1440), (2, 0, 10)])
    def test_s4_empty(self):
        self.assertEqual(split_by_day(50, 50), [])


if __name__ == "__main__":
    unittest.main()
