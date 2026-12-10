"""Client for nflverse games.csv providing YTD ATS records and head-to-head history."""

from __future__ import annotations

import csv
import io
import time
from pathlib import Path
from typing import Any, Optional
import requests

GAMES_CSV_URL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
CACHE_TTL_SECONDS = 6 * 3600  # 6 hours

# Map ESPN / relocated franchise abbreviations to canonical nflverse codes
TEAM_ALIASES = {
    "LAR": "LA",
    "STL": "LA",
    "SD": "LAC",
    "OAK": "LV",
    "WSH": "WAS",
    "JAC": "JAX",
}


def normalize_team_abbr(abbr: str) -> str:
    """Normalize ESPN and historical team abbreviations to canonical franchise codes."""
    upper = (abbr or "").strip().upper()
    return TEAM_ALIASES.get(upper, upper)


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.upper() == "NA":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _to_int(val: Any) -> Optional[int]:
    f = _to_float(val)
    return int(round(f)) if f is not None else None


def fetch_games(cache_dir: Path, use_cache: bool = True) -> list[dict[str, str]]:
    """Fetch and parse nflverse games.csv, caching locally to avoid repeated downloads."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / "nflverse_games.csv"

    if use_cache and cache_path.exists():
        age = time.time() - cache_path.stat().st_mtime
        if age < CACHE_TTL_SECONDS:
            text = cache_path.read_text(encoding="utf-8")
            return list(csv.DictReader(io.StringIO(text)))

    resp = requests.get(GAMES_CSV_URL, timeout=30)
    resp.raise_for_status()
    text = resp.text
    cache_path.write_text(text, encoding="utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def compute_ats_records(games: list[dict[str, str]], season: int) -> dict[str, dict[str, Any]]:
    """Compute YTD Against-the-Spread (ATS) W-L-P records for a season.

    In nflverse games.csv:
      - result = home_score - away_score
      - spread_line > 0 means HOME team is favored (e.g. +3.0 => sportsbook HOME -3.0)
      - Home covers ATS iff result > spread_line
    """
    records: dict[str, dict[str, int]] = {}

    def ensure(team: str) -> dict[str, int]:
        if team not in records:
            records[team] = {"wins": 0, "losses": 0, "pushes": 0}
        return records[team]

    for row in games:
        row_season = _to_int(row.get("season"))
        if row_season != season:
            continue
        if row.get("game_type") not in ("REG", "POST"):
            continue
        home_score = _to_float(row.get("home_score"))
        away_score = _to_float(row.get("away_score"))
        spread_line = _to_float(row.get("spread_line"))
        if home_score is None or away_score is None or spread_line is None:
            continue

        home = normalize_team_abbr(row.get("home_team", ""))
        away = normalize_team_abbr(row.get("away_team", ""))
        if not home or not away:
            continue

        result = home_score - away_score
        home_rec = ensure(home)
        away_rec = ensure(away)

        if result > spread_line:
            home_rec["wins"] += 1
            away_rec["losses"] += 1
        elif result < spread_line:
            home_rec["losses"] += 1
            away_rec["wins"] += 1
        else:
            home_rec["pushes"] += 1
            away_rec["pushes"] += 1

    formatted: dict[str, dict[str, Any]] = {}
    for team, counts in records.items():
        w, l, p = counts["wins"], counts["losses"], counts["pushes"]
        formatted[team] = {
            "wins": w,
            "losses": l,
            "pushes": p,
            "record": f"{w}-{l}-{p}" if p > 0 else f"{w}-{l}",
        }
    return formatted


def get_last_n_h2h(
    games: list[dict[str, str]],
    team_a: str,
    team_b: str,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Return the last N completed meetings between two franchises (most recent first)."""
    norm_a = normalize_team_abbr(team_a)
    norm_b = normalize_team_abbr(team_b)
    pair = {norm_a, norm_b}

    meetings: list[dict[str, Any]] = []
    for row in games:
        home_raw = (row.get("home_team") or "").strip().upper()
        away_raw = (row.get("away_team") or "").strip().upper()
        home_norm = normalize_team_abbr(home_raw)
        away_norm = normalize_team_abbr(away_raw)
        if {home_norm, away_norm} != pair:
            continue

        home_score = _to_int(row.get("home_score"))
        away_score = _to_int(row.get("away_score"))
        if home_score is None or away_score is None:
            continue

        spread_line = _to_float(row.get("spread_line"))
        total_line = _to_float(row.get("total_line"))
        result = home_score - away_score

        if result > 0:
            winner = home_raw
        elif result < 0:
            winner = away_raw
        else:
            winner = "TIE"

        ats_winner = None
        home_sportsbook_spread = None
        if spread_line is not None:
            home_sportsbook_spread = -spread_line
            if result > spread_line:
                ats_winner = home_raw
            elif result < spread_line:
                ats_winner = away_raw
            else:
                ats_winner = "PUSH"

        meetings.append({
            "gameday": row.get("gameday", ""),
            "season": _to_int(row.get("season")),
            "week": _to_int(row.get("week")),
            "game_type": row.get("game_type", ""),
            "away_team": away_raw,
            "away_score": away_score,
            "home_team": home_raw,
            "home_score": home_score,
            "winner": winner,
            "summary": f"{away_raw} {away_score} @ {home_raw} {home_score}",
            "home_spread": home_sportsbook_spread,
            "total_line": total_line,
            "ats_winner": ats_winner,
        })

    meetings.sort(key=lambda m: (m["gameday"], m["season"] or 0, m["week"] or 0), reverse=True)
    return meetings[:limit]
