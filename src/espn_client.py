"""Client for ESPN's public NFL API endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional
import requests

TIMEOUT_SECONDS = 20
HEADERS = {"User-Agent": "nfl-matchup-tracker/1.0"}

SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary"
BYTEAM_STATS_URL = "https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/statistics/byteam"

# Position priority for sorting key injuries (lower = more prominent)
POSITION_PRIORITY = {
    "QB": 0,
    "RB": 1,
    "WR": 2,
    "TE": 3,
    "OT": 4,
    "LT": 4,
    "RT": 4,
    "OG": 5,
    "LG": 5,
    "RG": 5,
    "C": 5,
    "OL": 5,
    "DE": 6,
    "EDGE": 6,
    "DT": 7,
    "NT": 7,
    "DL": 7,
    "LB": 8,
    "MLB": 8,
    "OLB": 8,
    "CB": 9,
    "S": 10,
    "FS": 10,
    "SS": 10,
    "DB": 10,
    "K": 11,
    "P": 12,
    "LS": 13,
}

STATUS_PRIORITY = {
    "Out": 0,
    "Doubtful": 1,
    "Questionable": 2,
    "Suspension": 3,
    "Injured Reserve": 4,
    "Physically Unable to Perform": 5,
}


@dataclass
class TeamStats:
    abbreviation: str
    display_name: str
    games_played: int
    points_for: int
    points_against: int
    ppg: float
    papg: float
    takeaways: int
    giveaways: int
    turnover_diff: int
    passing_yards_ytd: int
    passing_ypg: float
    net_passing_yards_ytd: int
    net_passing_ypg: float
    rushing_yards_ytd: int
    rushing_ypg: float
    total_yards_ytd: int
    total_ypg: float
    def_passing_ypg_allowed: float
    def_rushing_ypg_allowed: float
    def_total_ypg_allowed: float
    offense_rank: Optional[int]
    offense_pass_rank: Optional[int]
    offense_rush_rank: Optional[int]
    offense_scoring_rank: Optional[int]
    defense_rank: Optional[int]
    defense_pass_rank: Optional[int]
    defense_rush_rank: Optional[int]
    defense_scoring_rank: Optional[int]


def _get_json(url: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    return resp.json()


def fetch_scoreboard(season: Optional[int] = None, week: Optional[int] = None) -> dict[str, Any]:
    """Fetch NFL scoreboard for current/upcoming week or a specific season/week."""
    params: dict[str, Any] = {}
    if week is not None:
        params["seasontype"] = 2
        params["week"] = week
    if season is not None and week is not None:
        params["dates"] = str(season)
    return _get_json(SCOREBOARD_URL, params=params or None)


def fetch_game_summary(event_id: str) -> dict[str, Any]:
    """Fetch full game summary (injuries, pickcenter odds, etc.) for one event."""
    return _get_json(SUMMARY_URL, params={"event": event_id})


def _extract_stat_map(
    category_meta: dict[str, list[str]],
    team_categories: list[dict[str, Any]],
    target_split_id: str,
) -> dict[str, tuple[float, Optional[int]]]:
    """Build {cat.statName: (value, rank)} for either Own ('0') or Opponent ('900')."""
    result: dict[str, tuple[float, Optional[int]]] = {}
    for cat in team_categories:
        if str(cat.get("splitId", "")) != target_split_id:
            continue
        cat_name = cat.get("name", "")
        names = category_meta.get(cat_name, [])
        values = cat.get("values") or []
        ranks = cat.get("ranks") or []
        for idx, stat_name in enumerate(names):
            if idx >= len(values):
                continue
            try:
                val = float(values[idx])
            except (TypeError, ValueError):
                continue
            rk: Optional[int] = None
            if idx < len(ranks) and ranks[idx] is not None:
                try:
                    rk = int(ranks[idx])
                except (TypeError, ValueError):
                    rk = None
            # Preserve first occurrence if ESPN repeats a stat name within a category
            key = f"{cat_name}.{stat_name}"
            if key not in result:
                result[key] = (val, rk)
    return result


def fetch_all_team_stats(season: int) -> dict[str, TeamStats]:
    """Fetch offense & defense stats and 1-32 league rankings for all 32 teams."""
    data = _get_json(
        BYTEAM_STATS_URL,
        params={"season": season, "seasontype": 2, "category": "defense"},
    )
    category_meta: dict[str, list[str]] = {
        c["name"]: c.get("names", []) for c in data.get("categories", [])
    }

    teams_out: dict[str, TeamStats] = {}
    for entry in data.get("teams", []):
        team_info = entry.get("team", {})
        abbr = team_info.get("abbreviation", "").upper()
        if not abbr:
            continue
        cats = entry.get("categories", [])
        own = _extract_stat_map(category_meta, cats, "0")
        opp = _extract_stat_map(category_meta, cats, "900")

        def val(m: dict[str, tuple[float, Optional[int]]], key: str, default: float = 0.0) -> float:
            return m[key][0] if key in m else default

        def rk(m: dict[str, tuple[float, Optional[int]]], key: str) -> Optional[int]:
            return m[key][1] if key in m else None

        teams_out[abbr] = TeamStats(
            abbreviation=abbr,
            display_name=team_info.get("displayName", abbr),
            games_played=int(round(val(own, "general.gamesPlayed"))),
            points_for=int(round(val(own, "passing.totalPoints"))),
            points_against=int(round(val(opp, "passing.totalPoints"))),
            ppg=round(val(own, "passing.totalPointsPerGame"), 1),
            papg=round(val(opp, "passing.totalPointsPerGame"), 1),
            takeaways=int(round(val(own, "miscellaneous.totalTakeaways"))),
            giveaways=int(round(val(own, "miscellaneous.totalGiveaways"))),
            turnover_diff=int(round(val(own, "miscellaneous.turnOverDifferential"))),
            passing_yards_ytd=int(round(val(own, "passing.passingYards"))),
            passing_ypg=round(val(own, "passing.passingYardsPerGame"), 1),
            net_passing_yards_ytd=int(round(val(own, "passing.netPassingYards"))),
            net_passing_ypg=round(val(own, "passing.netPassingYardsPerGame"), 1),
            rushing_yards_ytd=int(round(val(own, "rushing.rushingYards"))),
            rushing_ypg=round(val(own, "rushing.rushingYardsPerGame"), 1),
            total_yards_ytd=int(round(val(own, "passing.netTotalYards"))),
            total_ypg=round(val(own, "passing.netYardsPerGame"), 1),
            def_passing_ypg_allowed=round(val(opp, "passing.netPassingYardsPerGame"), 1),
            def_rushing_ypg_allowed=round(val(opp, "rushing.rushingYardsPerGame"), 1),
            def_total_ypg_allowed=round(val(opp, "passing.netYardsPerGame"), 1),
            offense_rank=None,
            offense_pass_rank=None,
            offense_rush_rank=None,
            offense_scoring_rank=None,
            defense_rank=None,
            defense_pass_rank=None,
            defense_rush_rank=None,
            defense_scoring_rank=None,
        )

    # Compute consistent 1-32 league rankings (1 = best offense, 1 = fewest allowed on defense)
    _compute_league_ranks(teams_out)
    return teams_out


def _compute_league_ranks(teams: dict[str, TeamStats]) -> None:
    """Assign 1-32 league ranks: higher is better on offense, lower allowed is better on defense."""
    if not teams:
        return
    all_teams = list(teams.values())

    def assign_rank(attr_val: str, attr_rank: str, reverse: bool) -> None:
        ordered = sorted(all_teams, key=lambda t: getattr(t, attr_val), reverse=reverse)
        prev_val = None
        prev_rank = 0
        for idx, team in enumerate(ordered, start=1):
            cur_val = getattr(team, attr_val)
            rank = prev_rank if cur_val == prev_val else idx
            setattr(team, attr_rank, rank)
            prev_val = cur_val
            prev_rank = rank

    assign_rank("total_ypg", "offense_rank", reverse=True)
    assign_rank("net_passing_ypg", "offense_pass_rank", reverse=True)
    assign_rank("rushing_ypg", "offense_rush_rank", reverse=True)
    assign_rank("ppg", "offense_scoring_rank", reverse=True)
    assign_rank("def_total_ypg_allowed", "defense_rank", reverse=False)
    assign_rank("def_passing_ypg_allowed", "defense_pass_rank", reverse=False)
    assign_rank("def_rushing_ypg_allowed", "defense_rush_rank", reverse=False)
    assign_rank("papg", "defense_scoring_rank", reverse=False)


def parse_summary_injuries(summary: dict[str, Any]) -> dict[str, list[dict[str, str]]]:
    """Extract sorted player injury reports per team abbreviation from summary JSON."""
    by_team: dict[str, list[dict[str, str]]] = {}
    for team_block in summary.get("injuries", []):
        abbr = (team_block.get("team") or {}).get("abbreviation", "").upper()
        if not abbr:
            continue
        parsed: list[dict[str, str]] = []
        for item in team_block.get("injuries", []):
            athlete = item.get("athlete") or {}
            pos = ((athlete.get("position") or {}).get("abbreviation") or "").upper()
            status = item.get("status") or ""
            short_status = ((item.get("type") or {}).get("abbreviation") or status).upper()
            details = item.get("details") or {}
            injury_type = details.get("type") or ""
            detail_note = details.get("detail") or ""
            injury_desc = injury_type
            if detail_note and detail_note.lower() != "not specified":
                injury_desc = f"{injury_type} ({detail_note})" if injury_type else detail_note
            parsed.append({
                "name": athlete.get("displayName") or athlete.get("shortName") or "Unknown",
                "position": pos,
                "status": status,
                "short_status": short_status,
                "injury": injury_desc or "Undisclosed",
                "return_date": details.get("returnDate") or "",
            })
        parsed.sort(
            key=lambda p: (
                STATUS_PRIORITY.get(p["status"], 9),
                POSITION_PRIORITY.get(p["position"], 99),
                p["name"],
            )
        )
        by_team[abbr] = parsed
    return by_team


def parse_home_perspective_odds(
    competition: dict[str, Any],
    summary: Optional[dict[str, Any]] = None,
    home_abbr: str = "",
) -> dict[str, Any]:
    """Extract betting line from the Home team's perspective and Over/Under."""
    odds_list = competition.get("odds") or []
    if not odds_list and summary:
        odds_list = summary.get("pickcenter") or []

    if not odds_list:
        return {
            "provider": None,
            "home_spread": None,
            "home_spread_label": "N/A",
            "over_under": None,
            "home_moneyline": None,
            "away_moneyline": None,
            "raw_details": None,
        }

    odds = odds_list[0]
    provider = (odds.get("provider") or {}).get("displayName") or (odds.get("provider") or {}).get("name")
    over_under = odds.get("overUnder")
    home_ml = ((((odds.get("moneyline") or {}).get("home") or {}).get("close")) or {}).get("odds")
    away_ml = ((((odds.get("moneyline") or {}).get("away") or {}).get("close")) or {}).get("odds")

    # Prefer explicit pointSpread.home.close.line when present (e.g. "+4.5", "-3.5", "PK")
    home_line_str = ((((odds.get("pointSpread") or {}).get("home") or {}).get("close")) or {}).get("line")
    home_spread: Optional[float] = None
    if home_line_str is not None:
        cleaned = str(home_line_str).strip().upper()
        if cleaned in ("PK", "EVEN", "0", "+0", "-0"):
            home_spread = 0.0
        else:
            try:
                home_spread = float(cleaned)
            except ValueError:
                home_spread = None

    # Fallback: ESPN `spread` is magnitude or signed value; homeTeamOdds.favorite tells direction
    if home_spread is None and odds.get("spread") is not None:
        try:
            raw_spread = float(odds["spread"])
            home_fav = bool((odds.get("homeTeamOdds") or {}).get("favorite"))
            away_fav = bool((odds.get("awayTeamOdds") or {}).get("favorite"))
            if raw_spread == 0:
                home_spread = 0.0
            elif home_fav and not away_fav:
                home_spread = -abs(raw_spread)
            elif away_fav and not home_fav:
                home_spread = abs(raw_spread)
            else:
                home_spread = raw_spread
        except (TypeError, ValueError):
            home_spread = None

    home_spread_label = format_home_spread(home_abbr, home_spread)
    return {
        "provider": provider,
        "home_spread": home_spread,
        "home_spread_label": home_spread_label,
        "over_under": over_under,
        "home_moneyline": home_ml,
        "away_moneyline": away_ml,
        "raw_details": odds.get("details"),
    }


def format_home_spread(home_abbr: str, home_spread: Optional[float]) -> str:
    """Format spread explicitly from the Home team's perspective (e.g., 'NE +4.5', 'BUF -3.5')."""
    if home_spread is None:
        return "N/A"
    if home_spread == 0:
        return f"{home_abbr} PK" if home_abbr else "PK"
    formatted = f"{home_spread:+.1f}".rstrip("0").rstrip(".")
    if "." not in formatted:
        formatted = f"{formatted}.0" if abs(home_spread) % 1 != 0 else formatted
    return f"{home_abbr} {formatted}".strip()
