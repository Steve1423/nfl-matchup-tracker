"""Aggregates ESPN, nflverse, and Open-Meteo data into NFL matchup reports."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any, Optional

from .espn_client import (
    TeamStats,
    fetch_all_team_stats,
    fetch_game_summary,
    fetch_scoreboard,
    parse_home_perspective_odds,
    parse_summary_injuries,
)
from .nflverse_client import (
    compute_ats_records,
    fetch_games,
    get_last_n_h2h,
    normalize_team_abbr,
)
from .stadiums import resolve_stadium
from .weather_client import fetch_game_weather, parse_utc_timestamp


def _get_eastern_tz() -> tzinfo:
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo("America/New_York")
    except Exception:
        # Fallback to EST (UTC-5) if system/tzdata zoneinfo is unavailable
        return timezone(timedelta(hours=-5), name="EST")


EASTERN_TZ = _get_eastern_tz()


def _format_kickoff_et(kickoff_iso: str) -> tuple[str, str]:
    utc_dt = parse_utc_timestamp(kickoff_iso)
    et_dt = utc_dt.astimezone(EASTERN_TZ)
    date_str = et_dt.strftime("%a, %b %d, %Y")
    time_str = et_dt.strftime("%I:%M %p").lstrip("0") + f" {et_dt.tzname() or 'ET'}"
    return date_str, time_str


def _extract_record(competitor: dict[str, Any], rec_type: str = "total") -> str:
    for rec in competitor.get("records") or []:
        if rec.get("type") == rec_type or rec.get("name", "").lower() == rec_type:
            return rec.get("summary") or "0-0"
    return "N/A"


def _build_team_profile(
    competitor: dict[str, Any],
    stats_by_team: dict[str, TeamStats],
    ats_by_team: dict[str, dict[str, Any]],
    injuries_by_team: dict[str, list[dict[str, str]]],
) -> dict[str, Any]:
    team_obj = competitor.get("team") or {}
    abbr = team_obj.get("abbreviation", "").upper()
    norm_abbr = normalize_team_abbr(abbr)
    stats = stats_by_team.get(abbr)
    ats = ats_by_team.get(norm_abbr) or {"record": "0-0", "wins": 0, "losses": 0, "pushes": 0}
    injuries = injuries_by_team.get(abbr, [])

    return {
        "abbreviation": abbr,
        "name": team_obj.get("displayName", abbr),
        "short_name": team_obj.get("shortDisplayName", abbr),
        "logo": team_obj.get("logo", ""),
        "record_ytd": _extract_record(competitor, "total"),
        "home_record": _extract_record(competitor, "home"),
        "road_record": _extract_record(competitor, "road"),
        "ats_record": ats["record"],
        "games_played": stats.games_played if stats else None,
        "ppg": stats.ppg if stats else None,
        "papg": stats.papg if stats else None,
        "points_for": stats.points_for if stats else None,
        "points_against": stats.points_against if stats else None,
        "takeaways": stats.takeaways if stats else None,
        "giveaways": stats.giveaways if stats else None,
        "turnover_diff": stats.turnover_diff if stats else None,
        "passing_yards_ytd": stats.passing_yards_ytd if stats else None,
        "passing_ypg": stats.passing_ypg if stats else None,
        "net_passing_yards_ytd": stats.net_passing_yards_ytd if stats else None,
        "net_passing_ypg": stats.net_passing_ypg if stats else None,
        "rushing_yards_ytd": stats.rushing_yards_ytd if stats else None,
        "rushing_ypg": stats.rushing_ypg if stats else None,
        "total_yards_ytd": stats.total_yards_ytd if stats else None,
        "total_ypg": stats.total_ypg if stats else None,
        "def_passing_ypg_allowed": stats.def_passing_ypg_allowed if stats else None,
        "def_rushing_ypg_allowed": stats.def_rushing_ypg_allowed if stats else None,
        "def_total_ypg_allowed": stats.def_total_ypg_allowed if stats else None,
        "offense_rank": stats.offense_rank if stats else None,
        "offense_pass_rank": stats.offense_pass_rank if stats else None,
        "offense_rush_rank": stats.offense_rush_rank if stats else None,
        "offense_scoring_rank": stats.offense_scoring_rank if stats else None,
        "defense_rank": stats.defense_rank if stats else None,
        "defense_pass_rank": stats.defense_pass_rank if stats else None,
        "defense_rush_rank": stats.defense_rush_rank if stats else None,
        "defense_scoring_rank": stats.defense_scoring_rank if stats else None,
        "injuries": injuries,
    }


def _format_location(venue: dict[str, Any], stadium_info: Any) -> str:
    venue_name = venue.get("fullName") or (stadium_info.name if stadium_info else "TBD")
    addr = venue.get("address") or {}
    city = addr.get("city") or (stadium_info.city if stadium_info else "")
    state = addr.get("state") or (stadium_info.state if stadium_info else "")
    country = addr.get("country") or (stadium_info.country if stadium_info else "")
    loc_parts = [p for p in (city, state) if p]
    if not state and country and country != "USA":
        loc_parts.append(country)
    city_str = ", ".join(loc_parts)
    return f"{venue_name} ({city_str})" if city_str else venue_name


def build_matchup_report(
    season: Optional[int] = None,
    week: Optional[int] = None,
    cache_dir: Optional[Path] = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Gather all upcoming NFL matchup data for the target week."""
    scoreboard = fetch_scoreboard(season=season, week=week)
    resolved_season = int((scoreboard.get("season") or {}).get("year") or season or datetime.now().year)
    resolved_week = int((scoreboard.get("week") or {}).get("number") or week or 1)
    events = scoreboard.get("events") or []

    # Fetch 32-team stats/rankings and nflverse historical/ATS data in parallel
    effective_cache = cache_dir or (Path(__file__).resolve().parent.parent / ".cache")
    with ThreadPoolExecutor(max_workers=4) as pool:
        fut_stats = pool.submit(fetch_all_team_stats, resolved_season)
        fut_games = pool.submit(fetch_games, effective_cache, use_cache)
        stats_by_team = fut_stats.result()
        games_rows = fut_games.result()

    ats_by_team = compute_ats_records(games_rows, resolved_season)

    # Fetch each game's summary (injuries + fallback odds) concurrently
    summaries: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        future_map = {
            pool.submit(fetch_game_summary, str(ev["id"])): str(ev["id"])
            for ev in events
            if ev.get("id")
        }
        for fut in as_completed(future_map):
            eid = future_map[fut]
            try:
                summaries[eid] = fut.result()
            except Exception:
                summaries[eid] = {}

    matchups: list[dict[str, Any]] = []
    # Fetch weather forecasts concurrently
    weather_inputs: list[tuple[str, Any, str]] = []
    for ev in events:
        comp = (ev.get("competitions") or [{}])[0]
        competitors = comp.get("competitors") or []
        home_comp = next((c for c in competitors if c.get("homeAway") == "home"), {})
        home_abbr = (home_comp.get("team") or {}).get("abbreviation", "").upper()
        venue = comp.get("venue") or {}
        stadium = resolve_stadium(
            home_abbr=home_abbr,
            venue_name=venue.get("fullName", ""),
            venue_indoor=venue.get("indoor"),
        )
        weather_inputs.append((str(ev.get("id", "")), stadium, ev.get("date", "")))

    weather_by_event: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        w_futures = {
            pool.submit(fetch_game_weather, stadium, kickoff_iso): eid
            for eid, stadium, kickoff_iso in weather_inputs
        }
        for fut in as_completed(w_futures):
            eid = w_futures[fut]
            try:
                weather_by_event[eid] = fut.result()
            except Exception:
                weather_by_event[eid] = {"roof": "Unknown", "summary": "Weather unavailable"}

    for ev in events:
        eid = str(ev.get("id", ""))
        comp = (ev.get("competitions") or [{}])[0]
        competitors = comp.get("competitors") or []
        home_comp = next((c for c in competitors if c.get("homeAway") == "home"), {})
        away_comp = next((c for c in competitors if c.get("homeAway") == "away"), {})
        if not home_comp or not away_comp:
            continue

        home_abbr = (home_comp.get("team") or {}).get("abbreviation", "").upper()
        away_abbr = (away_comp.get("team") or {}).get("abbreviation", "").upper()
        venue = comp.get("venue") or {}
        stadium = resolve_stadium(
            home_abbr=home_abbr,
            venue_name=venue.get("fullName", ""),
            venue_indoor=venue.get("indoor"),
        )
        summary = summaries.get(eid, {})
        injuries_by_team = parse_summary_injuries(summary)
        odds = parse_home_perspective_odds(comp, summary=summary, home_abbr=home_abbr)
        date_str, time_et = _format_kickoff_et(ev.get("date", ""))
        h2h = get_last_n_h2h(games_rows, away_abbr, home_abbr, limit=5)

        status_obj = ((ev.get("status") or {}).get("type")) or {}
        away_profile = _build_team_profile(away_comp, stats_by_team, ats_by_team, injuries_by_team)
        home_profile = _build_team_profile(home_comp, stats_by_team, ats_by_team, injuries_by_team)

        matchups.append({
            "event_id": eid,
            "name": ev.get("name", f"{away_abbr} at {home_abbr}"),
            "short_name": ev.get("shortName", f"{away_abbr} @ {home_abbr}"),
            "season": resolved_season,
            "week": resolved_week,
            "status": status_obj.get("description", "Scheduled"),
            "status_state": status_obj.get("state", "pre"),
            "kickoff_utc": ev.get("date", ""),
            "date_et": date_str,
            "time_et": time_et,
            "venue": venue.get("fullName") or (stadium.name if stadium else "TBD"),
            "location": _format_location(venue, stadium),
            "weather": weather_by_event.get(eid, {"roof": "Unknown", "summary": "N/A"}),
            "odds": odds,
            "away": away_profile,
            "home": home_profile,
            "away_score": away_comp.get("score"),
            "home_score": home_comp.get("score"),
            "last_5_h2h": h2h,
        })

    return {
        "generated_at": datetime.now(EASTERN_TZ).strftime("%Y-%m-%d %I:%M %p %Z"),
        "season": resolved_season,
        "week": resolved_week,
        "matchup_count": len(matchups),
        "matchups": matchups,
    }
