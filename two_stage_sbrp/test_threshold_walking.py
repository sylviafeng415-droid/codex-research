import unittest
from report_threshold_walking import walking_statistics


class WalkingStatisticsTests(unittest.TestCase):
    def test_zero_denominator_is_not_applicable(self):
        r=walking_statistics([{'走行距离_m':0.,'走行时间_min':0.} for _ in range(3)])
        self.assertEqual(r['全体平均_m'],0)
        self.assertEqual(r['实际走行人数'],0)
        self.assertIsNone(r['走行者平均_m']);self.assertIsNone(r['走行者P95_m'])

    def test_denominators_quantiles_and_strict_cutoff(self):
        r=walking_statistics([{'走行距离_m':d,'走行时间_min':d/60} for d in [0.,100.,500.,600.]])
        self.assertEqual(r['实际走行人数'],3);self.assertEqual(r['零距离人数'],1)
        self.assertAlmostEqual(r['全体平均_m'],300)
        self.assertAlmostEqual(r['走行者平均_m'],400)
        self.assertEqual(r['超过500m人数'],1);self.assertEqual(r['超过600m人数'],0)
        self.assertAlmostEqual(r['全体P95_m'],585)
        self.assertAlmostEqual(r['总走行_人km'],1.2)

    def test_all_population_p95_can_hide_small_walking_subgroup(self):
        rows=[{'走行距离_m':0.,'走行时间_min':0.} for _ in range(96)]+[{'走行距离_m':600.,'走行时间_min':10.} for _ in range(4)]
        r=walking_statistics(rows);self.assertEqual(r['全体P95_m'],0)
        self.assertEqual(r['走行者P95_m'],600);self.assertEqual(r['超过500m人数'],4)


if __name__=='__main__':unittest.main()
