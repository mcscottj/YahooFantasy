"""Unit tests for haircut scoring (no network)."""

from __future__ import annotations

import unittest

from context_check.scoring import (
    FORM_TAGS,
    HAIRCUTS,
    SEASON_FLOORS_PPG,
    FormInputs,
    apply_haircuts,
    cold_last_3,
    season_underperform,
    suggest_tags,
    weather_tags_for,
)


class HaircutTableTests(unittest.TestCase):
    def test_locked_haircut_values(self) -> None:
        self.assertEqual(HAIRCUTS["first_game_back"], 20)
        self.assertEqual(HAIRCUTS["season_underperform"], 15)
        self.assertEqual(HAIRCUTS["cold_last_3"], 10)
        self.assertEqual(HAIRCUTS["weather_pass_game"], 10)
        self.assertEqual(HAIRCUTS["weather_kick"], 15)


class SeasonUnderperformTests(unittest.TestCase):
    def test_below_floor_tags(self) -> None:
        self.assertTrue(season_underperform(ppg=12.0, position="QB"))
        self.assertTrue(season_underperform(ppg=8.0, position="RB"))
        self.assertTrue(season_underperform(ppg=8.5, position="WR"))

    def test_at_or_above_floor_no_tag(self) -> None:
        self.assertFalse(season_underperform(ppg=15.0, position="QB"))
        self.assertFalse(season_underperform(ppg=10.0, position="RB"))
        self.assertFalse(season_underperform(ppg=9.0, position="WR"))

    def test_floors_match_design(self) -> None:
        self.assertEqual(
            SEASON_FLOORS_PPG,
            {"QB": 15, "RB": 10, "WR": 9, "TE": 7, "K": 7, "DEF": 7},
        )


class ColdLast3Tests(unittest.TestCase):
    def test_cold_when_last3_at_or_below_70_pct(self) -> None:
        # 70% of 20 = 14 → cold
        self.assertTrue(cold_last_3(season_ppg=20.0, last3_ppg=14.0, games_in_last3=3))
        self.assertTrue(cold_last_3(season_ppg=20.0, last3_ppg=10.0, games_in_last3=3))

    def test_not_cold_when_above_70_pct(self) -> None:
        self.assertFalse(cold_last_3(season_ppg=20.0, last3_ppg=14.1, games_in_last3=3))

    def test_requires_min_two_games(self) -> None:
        self.assertFalse(cold_last_3(season_ppg=20.0, last3_ppg=5.0, games_in_last3=1))
        self.assertTrue(cold_last_3(season_ppg=20.0, last3_ppg=5.0, games_in_last3=2))

    def test_zero_season_ppg_not_cold(self) -> None:
        self.assertFalse(cold_last_3(season_ppg=0.0, last3_ppg=0.0, games_in_last3=3))


class WeatherTagTests(unittest.TestCase):
    def test_dome_never_weather_tags(self) -> None:
        self.assertEqual(
            weather_tags_for(position="QB", dome=True, wind_mph=25, precip_pct=90),
            [],
        )

    def test_pass_game_on_wind_or_precip(self) -> None:
        self.assertEqual(
            weather_tags_for(position="WR", dome=False, wind_mph=15, precip_pct=0),
            ["weather_pass_game"],
        )
        self.assertEqual(
            weather_tags_for(position="TE", dome=False, wind_mph=10, precip_pct=50),
            ["weather_pass_game"],
        )

    def test_pass_game_positions_only(self) -> None:
        self.assertEqual(
            weather_tags_for(position="RB", dome=False, wind_mph=20, precip_pct=80),
            [],
        )
        self.assertEqual(
            weather_tags_for(position="DEF", dome=False, wind_mph=20, precip_pct=80),
            [],
        )

    def test_kicker_gets_pass_and_kick_in_high_wind(self) -> None:
        tags = weather_tags_for(position="K", dome=False, wind_mph=20, precip_pct=0)
        self.assertEqual(tags, ["weather_pass_game", "weather_kick"])

    def test_kicker_kick_only_at_20_without_pass_threshold_met_via_wind(self) -> None:
        # wind 20 satisfies both ≥15 pass and ≥20 kick
        tags = weather_tags_for(position="K", dome=False, wind_mph=20, precip_pct=0)
        self.assertIn("weather_kick", tags)

    def test_no_weather_below_thresholds(self) -> None:
        self.assertEqual(
            weather_tags_for(position="QB", dome=False, wind_mph=14, precip_pct=49),
            [],
        )


class ApplyHaircutsTests(unittest.TestCase):
    def test_single_tag(self) -> None:
        result = apply_haircuts(["first_game_back"])
        self.assertEqual(result.tags, ["first_game_back"])
        self.assertEqual(result.suggested_haircut_pct, 20)

    def test_form_combo_capped_at_25(self) -> None:
        # 15 + 10 = 25 exactly
        result = apply_haircuts(["season_underperform", "cold_last_3"])
        self.assertEqual(result.suggested_haircut_pct, 25)
        self.assertEqual(set(FORM_TAGS), {"season_underperform", "cold_last_3"})

    def test_stack_with_weather_and_overall_cap(self) -> None:
        # form 25 + first_game 20 + weather_pass 10 + weather_kick 15 = 70 → cap 40
        result = apply_haircuts(
            [
                "season_underperform",
                "cold_last_3",
                "first_game_back",
                "weather_pass_game",
                "weather_kick",
            ]
        )
        self.assertEqual(result.suggested_haircut_pct, 40)

    def test_never_boost_empty_tags(self) -> None:
        result = apply_haircuts([])
        self.assertEqual(result.suggested_haircut_pct, 0)
        self.assertEqual(result.tags, [])

    def test_unknown_tags_ignored(self) -> None:
        result = apply_haircuts(["not_a_real_tag", "cold_last_3"])
        self.assertEqual(result.suggested_haircut_pct, 10)
        self.assertEqual(result.tags, ["cold_last_3"])

    def test_form_cap_then_add_non_form(self) -> None:
        # form capped 25 + first_game_back 20 = 45 → overall cap 40
        result = apply_haircuts(
            ["season_underperform", "cold_last_3", "first_game_back"]
        )
        self.assertEqual(result.suggested_haircut_pct, 40)


class SuggestTagsTests(unittest.TestCase):
    def test_combines_form_injury_weather(self) -> None:
        tags = suggest_tags(
            form=FormInputs(
                position="WR",
                season_ppg=8.0,
                last3_ppg=4.0,
                games_in_last3=3,
            ),
            first_game_back=True,
            dome=False,
            wind_mph=16,
            precip_pct=10,
        )
        self.assertEqual(
            tags,
            [
                "first_game_back",
                "season_underperform",
                "cold_last_3",
                "weather_pass_game",
            ],
        )

    def test_data_gap_yields_no_invented_tags(self) -> None:
        tags = suggest_tags(
            form=None,
            first_game_back=None,
            dome=False,
            wind_mph=20,
            precip_pct=80,
            data_gap=True,
            position="WR",
        )
        # Weather can still apply when weather facts are known; form/injury skipped.
        self.assertEqual(tags, ["weather_pass_game"])

    def test_no_data_gap_weather_for_qb(self) -> None:
        tags = suggest_tags(
            form=FormInputs(
                position="QB",
                season_ppg=18.0,
                last3_ppg=17.0,
                games_in_last3=3,
            ),
            first_game_back=False,
            dome=False,
            wind_mph=10,
            precip_pct=10,
        )
        self.assertEqual(tags, [])


if __name__ == "__main__":
    unittest.main()
