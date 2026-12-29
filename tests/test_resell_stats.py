import unittest

from resell import stats


class StatsTests(unittest.TestCase):
    def test_clopper_pearson_matches_published_values(self):
        # The pre-study in the design doc: 39/42 and 1/13. Plus the closed forms at 0 and n.
        self.assertEqual(stats.clopper_pearson(39, 42), [0.8052, 0.985])
        self.assertEqual(stats.clopper_pearson(1, 13), [0.0019, 0.3603])
        self.assertAlmostEqual(stats.clopper_pearson(0, 10)[1], 1 - 0.025 ** 0.1, places=4)
        self.assertAlmostEqual(stats.clopper_pearson(10, 10)[0], 0.025 ** 0.1, places=4)
        self.assertIsNone(stats.clopper_pearson(0, 0))

    def test_rate_keeps_numerator_and_denominator(self):
        self.assertEqual(stats.rate(1, 4)["value"], 0.25)
        self.assertEqual((stats.rate(0, 0)["value"], stats.rate(0, 0)["ci95"]), (None, None))

    def test_metrics(self):
        rows = [(True, True)] * 3 + [(True, False)] + [(False, True)] + [(False, False)] * 5
        self.assertEqual(stats.confusion(rows), (3, 1, 1, 5))
        self.assertAlmostEqual(stats.balanced_accuracy(rows), (3 / 4 + 5 / 6) / 2)
        self.assertAlmostEqual(stats.mcc(rows), (15 - 1) / (4 * 4 * 6 * 6) ** 0.5)
        self.assertIsNone(stats.mcc([(True, True), (False, True)]))
        self.assertIsNone(stats.balanced_accuracy([(True, True)]))

    def test_bootstrap_is_repeatable_and_moves_whole_families(self):
        families = {f"F{i}": [(i % 2 == 0, i % 3 == 0)] for i in range(20)}
        first = stats.cluster_bootstrap(families, stats.balanced_accuracy, draws=300)
        self.assertEqual(first, stats.cluster_bootstrap(families, stats.balanced_accuracy, draws=300))
        self.assertLess(first["low"], first["high"])
        # 100 rows but only two tickers: resampling would claim 0.99 to 0.99, so no interval is given.
        copies = {"SAME": [(True, True)] * 50, "OTHER": [(False, False)] * 49 + [(False, True)]}
        self.assertIsNone(stats.cluster_bootstrap(copies, stats.balanced_accuracy, draws=301))


if __name__ == "__main__":
    unittest.main()
