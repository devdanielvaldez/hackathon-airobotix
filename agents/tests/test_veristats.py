# VeriPaper — tests for the stats library
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>
# Reference values computed with scipy 1.13.
import unittest

from veripaper.stats import veristats as vs
from veripaper.stats.statcheck import scan_text


class Distributions(unittest.TestCase):
    def test_reference_values(self):
        cases = [
            (vs.norm_ppf(0.975), 1.959963985),
            (vs.p_from_z(1.96), 0.049995790),
            (vs.p_from_t(2.0, 10), 0.073388034),
            (vs.p_from_chi2(3.84, 1), 0.050043521),
            (vs.p_from_chi2(10.0, 4), 0.040427682),
            (vs.p_from_f(4.0, 2, 20), 0.034571613),
            (vs.p_from_r(0.5, 20), 0.0247695590),
            (vs.fisher_exact(8, 2, 1, 5)["p"], 0.034965035),
        ]
        for got, want in cases:
            self.assertAlmostEqual(got, want, places=6)

    def test_rounding(self):
        self.assertTrue(vs.rounds_to(0.0147, "0.015"))
        self.assertFalse(vs.rounds_to(0.0147, "0.014"))

    def test_grim(self):
        self.assertTrue(vs.grim(3.50, 10))
        self.assertFalse(vs.grim(3.47, 10))


class Statcheck(unittest.TestCase):
    def test_consistent_t(self):
        r = scan_text("the effect was large, t(10) = 2.00, P = 0.073, as expected")
        self.assertTrue(r and r[0]["consistent"])

    def test_inconsistent_t(self):
        r = scan_text("we found t(10) = 2.00, P = 0.09 in the treated group")
        self.assertTrue(r and not r[0]["consistent"] and r[0]["decision_error"] is False)

    def test_decision_error(self):
        r = scan_text("difference t(10) = 1.50, P = 0.03")
        self.assertTrue(r and not r[0]["consistent"] and r[0]["decision_error"])

    def test_ratio_ci(self):
        ok = scan_text("odds ratio 2.00 (95% CI 1.00 to 4.00)")
        bad = scan_text("odds ratio 2.00 (95% CI 1.90 to 9.00)")
        self.assertTrue(ok[0]["consistent"])
        self.assertFalse(bad[0]["consistent"])

    def test_diff_z(self):
        r = scan_text("frequency was 0.50 ± 0.06; in controls it was 0.16 ± 0.03 (Z = 2.44, P = 0.014).")
        d = [x for x in r if x["test"] == "diff_z"][0]
        self.assertFalse(d["consistent"])
        self.assertAlmostEqual(d["recomputed_z"], 5.07, places=1)


if __name__ == "__main__":
    unittest.main()
