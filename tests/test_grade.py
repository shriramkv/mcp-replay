import unittest

from mcp_replay.grade import grade
from mcp_replay.replay import Comparison, ReplayResult


def _result(*comparisons):
    return ReplayResult(comparisons=list(comparisons))


class TestGrade(unittest.TestCase):
    def test_all_match_is_A(self):
        r = _result(
            Comparison(0, "m", "match"),
            Comparison(1, "m", "match"),
            Comparison(2, "m", "match"),
        )
        g = grade(r)
        self.assertEqual(g.letter, "A")
        self.assertEqual(g.score, 100.0)

    def test_empty_is_F(self):
        g = grade(_result())
        self.assertEqual(g.letter, "F")

    def test_missing_caps_at_D(self):
        # 9 matches + 1 missing would otherwise score high.
        comps = [Comparison(i, "m", "match") for i in range(9)]
        comps.append(Comparison(9, "m", "missing", ["missing-response"]))
        g = grade(_result(*comps))
        self.assertEqual(g.letter, "D")
        self.assertTrue(g.capped)

    def test_value_regressions_lower_match_rate(self):
        comps = [Comparison(i, "m", "match") for i in range(8)]
        comps += [
            Comparison(8, "m", "regression", ["value-change"]),
            Comparison(9, "m", "regression", ["value-change"]),
        ]
        g = grade(_result(*comps))
        # match_rate 0.8 -> loses 0.45*0.2*100 = 9 points -> 91? no: only match
        # weight affected. responsiveness 1.0, error_parity 1.0, structural 1.0.
        self.assertLess(g.score, 100.0)
        self.assertFalse(g.capped)

    def test_dimensions_present(self):
        g = grade(_result(Comparison(0, "m", "match")))
        self.assertEqual(
            set(g.dimensions),
            {"responsiveness", "match_rate", "error_parity", "structural_stability"},
        )


if __name__ == "__main__":
    unittest.main()
