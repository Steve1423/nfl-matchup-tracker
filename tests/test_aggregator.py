"""Unit tests for NFL Matchup Tracker logic."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.espn_client import TeamStats, _compute_league_ranks, _extract_stat_map, parse_home_perspective_odds
from src.exporters import export_csv, export_html, export_json
from src.nflverse_client import compute_ats_records, get_last_n_h2h, normalize_team_abbr
from src.stadiums import resolve_stadium


class NflMatchupTests(unittest.TestCase):
    def test_normalize_team_abbr(self) -> None:
        self.assertEqual(normalize_team_abbr("LAR"), "LA")
        self.assertEqual(normalize_team_abbr("STL"), "LA")
        self.assertEqual(normalize_team_abbr("WSH"), "WAS")
        self.assertEqual(normalize_team_abbr("OAK"), "LV")
        self.assertEqual(normalize_team_abbr("BUF"), "BUF")

    def test_ats_records_nflverse_sign_convention(self) -> None:
        # In nflverse: spread_line > 0 means HOME team is favored; result = home - away
        games = [
            # CHI favored by 3 (spread_line=3), won by 18 => CHI ATS W, JAX ATS L
            {"season": "2026", "game_type": "REG", "home_team": "CHI", "away_team": "JAX", "home_score": "27", "away_score": "9", "spread_line": "3"},
            # ATL underdog by 6.5 (spread_line=-6.5), lost by 8 (result=-8 < -6.5) => DET ATS W, ATL ATS L
            {"season": "2026", "game_type": "REG", "home_team": "ATL", "away_team": "DET", "home_score": "12", "away_score": "20", "spread_line": "-6.5"},
            # Exact push: home favored by 7, won by 7 => both Push
            {"season": "2026", "game_type": "REG", "home_team": "BUF", "away_team": "MIA", "home_score": "24", "away_score": "17", "spread_line": "7"},
        ]
        ats = compute_ats_records(games, 2026)
        self.assertEqual(ats["CHI"]["record"], "1-0")
        self.assertEqual(ats["JAX"]["record"], "0-1")
        self.assertEqual(ats["DET"]["record"], "1-0")
        self.assertEqual(ats["ATL"]["record"], "0-1")
        self.assertEqual(ats["BUF"]["record"], "0-0-1")
        self.assertEqual(ats["MIA"]["record"], "0-0-1")

    def test_last_5_h2h_with_franchise_aliases(self) -> None:
        games = [
            {"season": "2014", "week": "12", "game_type": "REG", "gameday": "2014-11-23", "home_team": "STL", "away_team": "OAK", "home_score": "52", "away_score": "0", "spread_line": "7", "total_line": "44"},
            {"season": "2018", "week": "1", "game_type": "REG", "gameday": "2018-09-10", "home_team": "OAK", "away_team": "LA", "home_score": "13", "away_score": "33", "spread_line": "-6", "total_line": "48"},
            {"season": "2022", "week": "14", "game_type": "REG", "gameday": "2022-12-08", "home_team": "LA", "away_team": "LV", "home_score": "17", "away_score": "16", "spread_line": "-6.5", "total_line": "44.5"},
            {"season": "2024", "week": "7", "game_type": "REG", "gameday": "2024-10-20", "home_team": "LA", "away_team": "LV", "home_score": "20", "away_score": "15", "spread_line": "7", "total_line": "43.5"},
        ]
        h2h = get_last_n_h2h(games, "LAR", "LV", limit=5)
        self.assertEqual(len(h2h), 4)
        self.assertEqual(h2h[0]["gameday"], "2024-10-20")
        self.assertEqual(h2h[0]["winner"], "LA")
        self.assertEqual(h2h[0]["ats_winner"], "LV")  # result +5 < spread_line +7
        self.assertEqual(h2h[1]["ats_winner"], "LA")  # result +1 > spread_line -6.5
        self.assertEqual(h2h[-1]["home_team"], "STL")

    def test_home_perspective_odds_parsing(self) -> None:
        comp_with_pointspread = {
            "odds": [{
                "provider": {"displayName": "DraftKings"},
                "overUnder": 39.5,
                "spread": 4.5,
                "homeTeamOdds": {"favorite": False},
                "awayTeamOdds": {"favorite": True},
                "pointSpread": {"home": {"close": {"line": "+4.5"}}},
                "moneyline": {"home": {"close": {"odds": "+199"}}, "away": {"close": {"odds": "-240"}}},
            }]
        }
        parsed = parse_home_perspective_odds(comp_with_pointspread, home_abbr="NE")
        self.assertEqual(parsed["home_spread"], 4.5)
        self.assertEqual(parsed["home_spread_label"], "NE +4.5")
        self.assertEqual(parsed["over_under"], 39.5)

        comp_fallback = {
            "odds": [{
                "provider": {"name": "ESPN BET"},
                "overUnder": 47.0,
                "spread": 3.5,
                "homeTeamOdds": {"favorite": True},
                "awayTeamOdds": {"favorite": False},
            }]
        }
        parsed2 = parse_home_perspective_odds(comp_fallback, home_abbr="BUF")
        self.assertEqual(parsed2["home_spread"], -3.5)
        self.assertEqual(parsed2["home_spread_label"], "BUF -3.5")

    def test_extract_stat_map_handles_dash_ranks(self) -> None:
        meta = {"passing": ["totalYards", "netYardsPerGame"]}
        cats = [{"name": "passing", "splitId": "0", "values": [4000, 350.5], "ranks": ["-", "12"]}]
        m = _extract_stat_map(meta, cats, "0")
        self.assertEqual(m["passing.totalYards"], (4000.0, None))
        self.assertEqual(m["passing.netYardsPerGame"], (350.5, 12))

    def test_compute_league_ranks_direction(self) -> None:
        t_good_def = TeamStats(
            abbreviation="MIN", display_name="Vikings", games_played=12,
            points_for=244, points_against=192, ppg=20.3, papg=16.0,
            takeaways=21, giveaways=13, turnover_diff=8,
            passing_yards_ytd=2476, passing_ypg=206.3, net_passing_yards_ytd=2300, net_passing_ypg=191.7,
            rushing_yards_ytd=1290, rushing_ypg=107.5, total_yards_ytd=3560, total_ypg=296.7,
            def_passing_ypg_allowed=180.0, def_rushing_ypg_allowed=106.7, def_total_ypg_allowed=286.7,
            offense_rank=None, offense_pass_rank=None, offense_rush_rank=None, offense_scoring_rank=None,
            defense_rank=None, defense_pass_rank=None, defense_rush_rank=None, defense_scoring_rank=None,
        )
        t_good_off = TeamStats(
            abbreviation="DET", display_name="Lions", games_played=12,
            points_for=343, points_against=271, ppg=28.6, papg=22.6,
            takeaways=12, giveaways=8, turnover_diff=4,
            passing_yards_ytd=3305, passing_ypg=275.4, net_passing_yards_ytd=3140, net_passing_ypg=261.7,
            rushing_yards_ytd=1658, rushing_ypg=138.2, total_yards_ytd=4802, total_ypg=400.2,
            def_passing_ypg_allowed=230.0, def_rushing_ypg_allowed=103.8, def_total_ypg_allowed=333.8,
            offense_rank=None, offense_pass_rank=None, offense_rush_rank=None, offense_scoring_rank=None,
            defense_rank=None, defense_pass_rank=None, defense_rush_rank=None, defense_scoring_rank=None,
        )
        teams = {"MIN": t_good_def, "DET": t_good_off}
        _compute_league_ranks(teams)
        self.assertEqual(teams["DET"].offense_rank, 1)
        self.assertEqual(teams["MIN"].offense_rank, 2)
        self.assertEqual(teams["MIN"].defense_rank, 1)
        self.assertEqual(teams["DET"].defense_rank, 2)

    def test_stadium_resolution(self) -> None:
        self.assertEqual(resolve_stadium("DET").roof, "Dome")
        self.assertEqual(resolve_stadium("BUF").roof, "Outdoor")
        intl = resolve_stadium("JAX", venue_name="Wembley Stadium")
        self.assertEqual(intl.city, "London")

    def test_exporters(self) -> None:
        sample = {
            "generated_at": "2026-12-10 09:00 AM EST",
            "season": 2026,
            "week": 14,
            "matchup_count": 1,
            "matchups": [{
                "event_id": "1",
                "name": "Minnesota Vikings at New England Patriots",
                "short_name": "MIN @ NE",
                "season": 2026,
                "week": 14,
                "status": "Scheduled",
                "status_state": "pre",
                "kickoff_utc": "2026-12-11T01:15Z",
                "date_et": "Thu, Dec 10, 2026",
                "time_et": "8:15 PM EST",
                "venue": "Gillette Stadium",
                "location": "Gillette Stadium (Foxborough, MA)",
                "weather": {"roof": "Outdoor", "summary": "34°F, Clear, Wind 9 mph", "temp_f": 34.0, "wind_mph": 9.0, "precip_prob_pct": 5},
                "odds": {"provider": "DraftKings", "home_spread": 4.5, "home_spread_label": "NE +4.5", "over_under": 39.5, "home_moneyline": "+199", "away_moneyline": "-240"},
                "away": {
                    "abbreviation": "MIN", "name": "Minnesota Vikings", "short_name": "Vikings", "logo": "",
                    "record_ytd": "9-3", "home_record": "5-1", "road_record": "4-2", "ats_record": "8-4",
                    "ppg": 26.2, "papg": 18.4, "takeaways": 20, "giveaways": 14, "turnover_diff": 6,
                    "passing_yards_ytd": 3100, "passing_ypg": 258.3, "rushing_yards_ytd": 1450, "rushing_ypg": 120.8,
                    "offense_rank": 6, "offense_pass_rank": 7, "offense_rush_rank": 12, "offense_scoring_rank": 8,
                    "defense_rank": 5, "defense_pass_rank": 9, "defense_rush_rank": 4, "defense_scoring_rank": 4,
                    "injuries": [{"name": "A. Van Ginkel", "position": "LB", "status": "Out", "short_status": "O", "injury": "Shoulder"}],
                },
                "home": {
                    "abbreviation": "NE", "name": "New England Patriots", "short_name": "Patriots", "logo": "",
                    "record_ytd": "7-5", "home_record": "4-1", "road_record": "3-4", "ats_record": "7-5",
                    "ppg": 23.5, "papg": 21.0, "takeaways": 14, "giveaways": 21, "turnover_diff": -7,
                    "passing_yards_ytd": 2931, "passing_ypg": 244.3, "rushing_yards_ytd": 1431, "rushing_ypg": 119.3,
                    "offense_rank": 12, "offense_pass_rank": 13, "offense_rush_rank": 13, "offense_scoring_rank": 14,
                    "defense_rank": 15, "defense_pass_rank": 18, "defense_rush_rank": 11, "defense_scoring_rank": 12,
                    "injuries": [],
                },
                "last_5_h2h": [{"gameday": "2022-11-24", "week": 12, "summary": "NE 26 @ MIN 33", "winner": "MIN", "home_team": "MIN", "home_spread": -2.5, "ats_winner": "MIN"}],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            jp = export_json(sample, out / "m.json")
            cp = export_csv(sample, out / "m.csv")
            hp = export_html(sample, out / "m.html")
            self.assertEqual(json.loads(jp.read_text(encoding="utf-8"))["week"], 14)
            with cp.open("r", encoding="utf-8-sig") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["home_spread_line"], "NE +4.5")
            html_txt = hp.read_text(encoding="utf-8")
            self.assertIn("Minnesota Vikings", html_txt)
            self.assertIn("NE +4.5", html_txt)


if __name__ == "__main__":
    unittest.main()
