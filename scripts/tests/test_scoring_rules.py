"""Unit tests for league 55119 fantasy point math."""

from __future__ import annotations

import unittest

from context_check.scoring_rules import GameStatLine, points_for_game


class PointsForGameTests(unittest.TestCase):
    def test_wr_receiving_line(self) -> None:
        # 55 rec yds, 4 rec, 0 TD → 5.5 + 2.0 = 7.5 (half-PPR)
        line = GameStatLine(rec_yds=55, receptions=4, rec_td=0)
        self.assertAlmostEqual(points_for_game(line), 7.5, places=4)

    def test_wr_with_td(self) -> None:
        # 40 yds, 3 rec, 1 TD → 4.0 + 1.5 + 6.0 = 11.5
        line = GameStatLine(rec_yds=40, receptions=3, rec_td=1)
        self.assertAlmostEqual(points_for_game(line), 11.5, places=4)

    def test_qb_line(self) -> None:
        # 250 pass yds (10), 2 pass TD (8), 1 INT (-1), 20 rush (2), 0 rush TD
        # → 10 + 8 - 1 + 2 = 19
        line = GameStatLine(
            pass_yds=250, pass_td=2, interceptions=1, rush_yds=20, rush_td=0
        )
        self.assertAlmostEqual(points_for_game(line), 19.0, places=4)


if __name__ == "__main__":
    unittest.main()
