# NFL Matchup Tracker

Gathers comprehensive pre-game data for upcoming NFL matchups into an interactive HTML dashboard, an Excel-ready CSV, and structured JSON.

## Data Included per Matchup
- **Schedule & Location:** Date, kickoff time (ET & local), stadium, city/state, roof type (`Outdoor`, `Dome`, `Retractable`)
- **Weather Forecast:** Expected game-time temperature, feels-like, wind speed & gusts, precipitation probability, and condition (via Open-Meteo; indoor games flagged as Dome)
- **Betting Lines:** Current spread from the **Home team's perspective**, Over/Under total, and moneylines (via ESPN / DraftKings)
- **Team Records:** YTD W-L-T record (plus Home/Away splits) and **YTD Against the Spread (ATS)** record (via `nflverse`)
- **Scoring & Turnovers:** Points scored per game (PPG), Points allowed per game (PAPG), Takeaways, Giveaways, Turnover Differential
- **Passing & Rushing:** Total passing yards YTD, passing yards per game, total rushing yards YTD, rushing yards per game
- **Rankings (1–32):** Overall Offense & Defense rankings (plus Passing, Rushing, and Scoring sub-ranks)
- **Key Player Injuries:** Out, Doubtful, Questionable, and IR designations from ESPN's game injury reports
- **Head-to-Head History:** Results from the **last 5 meetings** between the two franchises (dates, scores, winners, and ATS outcomes)

## Quick Start

Double-click `Run-Matchups.bat`, or run from PowerShell:

```powershell
python -m src.main --open
```

### CLI Options
- `--week <N>`: Fetch a specific NFL week (defaults to current/upcoming week on ESPN scoreboard)
- `--season <YYYY>`: Season year (defaults to current season from ESPN)
- `--no-cache`: Bypass local cache for `nflverse` CSV data
- `--open`: Open the generated HTML dashboard in your default browser
- `--output-dir <path>`: Custom output directory (defaults to `output/`)

## Sharing via GitHub Pages (Free Auto-Updating Site)

This repo includes [`.github/workflows/update-matchups.yml`](.github/workflows/update-matchups.yml) to publish the dashboard to GitHub Pages automatically every Thursday, Saturday, Sunday, and Monday morning (plus on-demand via **Actions -> Run workflow**).

1. Create a **public** repository on GitHub (e.g., `nfl-matchup-tracker`).
2. Push this project folder to the `main` branch.
3. In GitHub, open **Settings -> Pages** and set **Build and deployment -> Source** to **GitHub Actions**.
4. Open the **Actions** tab, click **Update NFL Matchups & Deploy Pages**, and click **Run workflow** (or wait for the initial push run to finish).
5. Share the published URL (`https://<your-username>.github.io/nfl-matchup-tracker/`) with your friend. The CSV and JSON exports are also available at `/nfl_matchups.csv` and `/nfl_matchups.json`.

