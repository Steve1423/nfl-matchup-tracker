"""CLI entry point for the NFL Matchup Tracker."""

from __future__ import annotations

import argparse
from pathlib import Path
import webbrowser

from .aggregator import build_matchup_report
from .exporters import export_csv, export_html, export_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Gather upcoming NFL matchup stats, odds, weather, injuries, ATS, and H2H history.")
    parser.add_argument("--season", type=int, default=None, help="NFL season year (defaults to current ESPN season)")
    parser.add_argument("--week", type=int, default=None, help="NFL week number (defaults to current/upcoming ESPN week)")
    parser.add_argument("--no-cache", action="store_true", help="Force fresh download of nflverse games.csv")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="Directory for HTML/CSV/JSON outputs")
    parser.add_argument("--open", action="store_true", help="Open generated HTML dashboard in default browser")
    args = parser.parse_args()

    print("Fetching upcoming NFL matchups, stats, odds, weather, injuries, and H2H history...")
    report = build_matchup_report(
        season=args.season,
        week=args.week,
        use_cache=not args.no_cache,
    )

    out_dir = args.output_dir.resolve()
    json_path = export_json(report, out_dir / "nfl_matchups.json")
    csv_path = export_csv(report, out_dir / "nfl_matchups.csv")
    html_path = export_html(report, out_dir / "nfl_matchups.html")

    print(f"Season {report['season']} Week {report['week']} ({report['matchup_count']} matchups)")
    print(f"  HTML: {html_path}")
    print(f"  CSV : {csv_path}")
    print(f"  JSON: {json_path}")

    if args.open:
        webbrowser.open(html_path.as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
