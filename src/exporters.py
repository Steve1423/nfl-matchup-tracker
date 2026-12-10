"""Export matchup reports to JSON, Excel-ready CSV, and an interactive HTML dashboard."""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any


def export_json(report: dict[str, Any], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return out_path


def _format_injuries_flat(injuries: list[dict[str, str]], limit: int = 10) -> str:
    if not injuries:
        return "None reported"
    active = [i for i in injuries if i.get("status") != "Injured Reserve"]
    chosen = (active or injuries)[:limit]
    parts = [f"{i['name']} ({i['position']}) - {i['short_status']}: {i['injury']}" for i in chosen]
    if len(injuries) > len(chosen):
        parts.append(f"+{len(injuries) - len(chosen)} more")
    return " | ".join(parts)


def _format_h2h_flat(h2h: list[dict[str, Any]]) -> str:
    if not h2h:
        return "No recent meetings"
    parts = []
    for g in h2h:
        ats = f" (ATS: {g['ats_winner']})" if g.get("ats_winner") else ""
        parts.append(f"{g['gameday']}: {g['summary']}{ats}")
    return " | ".join(parts)


def export_csv(report: dict[str, Any], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "season", "week", "date_et", "time_et", "location", "roof", "weather_summary",
        "temp_f", "wind_mph", "precip_prob_pct",
        "away_team", "home_team", "home_spread_line", "over_under", "odds_provider",
        "away_moneyline", "home_moneyline",
        "away_record", "away_ats_record", "home_record", "home_ats_record",
        "away_ppg", "away_papg", "home_ppg", "home_papg",
        "away_takeaways", "away_giveaways", "away_to_diff",
        "home_takeaways", "home_giveaways", "home_to_diff",
        "away_pass_yds_ytd", "away_pass_ypg", "home_pass_yds_ytd", "home_pass_ypg",
        "away_rush_yds_ytd", "away_rush_ypg", "home_rush_yds_ytd", "home_rush_ypg",
        "away_offense_rank", "away_defense_rank", "home_offense_rank", "home_defense_rank",
        "away_key_injuries", "home_key_injuries", "last_5_h2h",
    ]
    with out_path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for m in report.get("matchups", []):
            a, h, w, o = m["away"], m["home"], m["weather"], m["odds"]
            writer.writerow({
                "season": m["season"],
                "week": m["week"],
                "date_et": m["date_et"],
                "time_et": m["time_et"],
                "location": m["location"],
                "roof": w.get("roof"),
                "weather_summary": w.get("summary"),
                "temp_f": w.get("temp_f"),
                "wind_mph": w.get("wind_mph"),
                "precip_prob_pct": w.get("precip_prob_pct"),
                "away_team": a["abbreviation"],
                "home_team": h["abbreviation"],
                "home_spread_line": o.get("home_spread_label"),
                "over_under": o.get("over_under"),
                "odds_provider": o.get("provider"),
                "away_moneyline": o.get("away_moneyline"),
                "home_moneyline": o.get("home_moneyline"),
                "away_record": a["record_ytd"],
                "away_ats_record": a["ats_record"],
                "home_record": h["record_ytd"],
                "home_ats_record": h["ats_record"],
                "away_ppg": a["ppg"],
                "away_papg": a["papg"],
                "home_ppg": h["ppg"],
                "home_papg": h["papg"],
                "away_takeaways": a["takeaways"],
                "away_giveaways": a["giveaways"],
                "away_to_diff": a["turnover_diff"],
                "home_takeaways": h["takeaways"],
                "home_giveaways": h["giveaways"],
                "home_to_diff": h["turnover_diff"],
                "away_pass_yds_ytd": a["passing_yards_ytd"],
                "away_pass_ypg": a["passing_ypg"],
                "home_pass_yds_ytd": h["passing_yards_ytd"],
                "home_pass_ypg": h["passing_ypg"],
                "away_rush_yds_ytd": a["rushing_yards_ytd"],
                "away_rush_ypg": a["rushing_ypg"],
                "home_rush_yds_ytd": h["rushing_yards_ytd"],
                "home_rush_ypg": h["rushing_ypg"],
                "away_offense_rank": a["offense_rank"],
                "away_defense_rank": a["defense_rank"],
                "home_offense_rank": h["offense_rank"],
                "home_defense_rank": h["defense_rank"],
                "away_key_injuries": _format_injuries_flat(a["injuries"]),
                "home_key_injuries": _format_injuries_flat(h["injuries"]),
                "last_5_h2h": _format_h2h_flat(m["last_5_h2h"]),
            })
    return out_path


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def _fmt_num(val: Any, suffix: str = "") -> str:
    if val is None:
        return "—"
    if isinstance(val, int):
        return f"{val:,}{suffix}"
    return f"{val}{suffix}"


def _fmt_rank(val: Optional[int]) -> str:
    if val is None:
        return "—"
    return f"#{val}"


def _rank_class(val: Optional[int]) -> str:
    if val is None:
        return ""
    if val <= 10:
        return "rank-good"
    if val >= 23:
        return "rank-bad"
    return "rank-mid"


def _render_injury_list(injuries: list[dict[str, str]]) -> str:
    if not injuries:
        return '<div class="empty-note">No injuries reported</div>'
    active = [i for i in injuries if i.get("status") != "Injured Reserve"]
    ir_list = [i for i in injuries if i.get("status") == "Injured Reserve"]
    display = active[:8]
    if len(display) < 8 and ir_list:
        display.extend(ir_list[: 8 - len(display)])

    rows = []
    for inj in display:
        status_cls = {
            "Out": "st-out",
            "Doubtful": "st-doubtful",
            "Questionable": "st-questionable",
            "Injured Reserve": "st-ir",
        }.get(inj.get("status", ""), "st-other")
        rows.append(
            f'<div class="inj-item">'
            f'<span class="inj-badge {status_cls}">{_esc(inj["short_status"])}</span>'
            f'<span class="inj-name">{_esc(inj["name"])} <small>({_esc(inj["position"])})</small></span>'
            f'<span class="inj-detail">{_esc(inj["injury"])}</span>'
            f'</div>'
        )
    extra = len(injuries) - len(display)
    if extra > 0:
        rows.append(f'<div class="empty-note">+{extra} additional IR / reserve entries</div>')
    return "".join(rows)


def _render_h2h(h2h: list[dict[str, Any]]) -> str:
    if not h2h:
        return '<div class="empty-note">No prior meetings found in dataset</div>'
    items = []
    for g in h2h:
        spread_str = ""
        if g.get("home_spread") is not None:
            sp = f"{g['home_spread']:+.1f}".rstrip("0").rstrip(".")
            spread_str = f"Line: {g['home_team']} {sp}"
        ats = f"ATS: <strong>{_esc(g['ats_winner'])}</strong>" if g.get("ats_winner") else ""
        items.append(
            f'<div class="h2h-row">'
            f'<span class="h2h-date">{_esc(g["gameday"])} <small>(Wk {g.get("week")})</small></span>'
            f'<span class="h2h-score">{_esc(g["summary"])}</span>'
            f'<span class="h2h-meta">Win: <strong>{_esc(g["winner"])}</strong></span>'
            f'<span class="h2h-meta">{_esc(spread_str)} {ats}</span>'
            f'</div>'
        )
    return "".join(items)


def _render_card(m: dict[str, Any]) -> str:
    a, h, w, o = m["away"], m["home"], m["weather"], m["odds"]
    to_a = f"{a['turnover_diff']:+d}" if a["turnover_diff"] is not None else "—"
    to_h = f"{h['turnover_diff']:+d}" if h["turnover_diff"] is not None else "—"

    spread_val = o.get("home_spread")
    ou_val = o.get("over_under")
    search_blob = f"{a['abbreviation']} {a['name']} {h['abbreviation']} {h['name']} {m['location']} {w.get('roof','')}".lower()

    return f"""
    <article class="card" data-search="{_esc(search_blob)}" data-roof="{_esc(w.get('roof', ''))}" data-spread="{spread_val if spread_val is not None else 999}" data-ou="{ou_val if ou_val is not None else 0}">
      <header class="card-head">
        <div class="head-left">
          <div class="kickoff">{_esc(m['date_et'])} &bull; {_esc(m['time_et'])}</div>
          <div class="venue">{_esc(m['location'])}</div>
        </div>
        <div class="head-right">
          <span class="pill pill-weather">{_esc(w.get('summary', 'N/A'))}</span>
          <span class="pill pill-line">Line: <strong>{_esc(o.get('home_spread_label', 'N/A'))}</strong></span>
          <span class="pill pill-ou">O/U: <strong>{_esc(ou_val if ou_val is not None else 'N/A')}</strong></span>
        </div>
      </header>

      <div class="matchup-banner">
        <div class="team-head away">
          <img src="{_esc(a['logo'])}" alt="{_esc(a['abbreviation'])}" onerror="this.style.display='none'">
          <div>
            <div class="team-title"><span class="tag">AWAY</span> {_esc(a['name'])}</div>
            <div class="team-sub">Record: <strong>{_esc(a['record_ytd'])}</strong> (Road {_esc(a['road_record'])}) &bull; ATS: <strong>{_esc(a['ats_record'])}</strong> &bull; ML: {_esc(o.get('away_moneyline') or '—')}</div>
          </div>
        </div>
        <div class="vs-badge">@</div>
        <div class="team-head home">
          <img src="{_esc(h['logo'])}" alt="{_esc(h['abbreviation'])}" onerror="this.style.display='none'">
          <div>
            <div class="team-title"><span class="tag tag-home">HOME</span> {_esc(h['name'])}</div>
            <div class="team-sub">Record: <strong>{_esc(h['record_ytd'])}</strong> (Home {_esc(h['home_record'])}) &bull; ATS: <strong>{_esc(h['ats_record'])}</strong> &bull; ML: {_esc(o.get('home_moneyline') or '—')}</div>
          </div>
        </div>
      </div>

      <table class="stats-table">
        <thead>
          <tr>
            <th>{_esc(a['abbreviation'])}</th>
            <th>Metric</th>
            <th>{_esc(h['abbreviation'])}</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><span class="rank-pill {_rank_class(a['offense_rank'])}">{_fmt_rank(a['offense_rank'])}</span> <small>(Pass #{_esc(a['offense_pass_rank'])}, Rush #{_esc(a['offense_rush_rank'])}, Pts #{_esc(a['offense_scoring_rank'])})</small></td>
            <td class="metric-lbl">Offense Rank (1–32)</td>
            <td><span class="rank-pill {_rank_class(h['offense_rank'])}">{_fmt_rank(h['offense_rank'])}</span> <small>(Pass #{_esc(h['offense_pass_rank'])}, Rush #{_esc(h['offense_rush_rank'])}, Pts #{_esc(h['offense_scoring_rank'])})</small></td>
          </tr>
          <tr>
            <td><span class="rank-pill {_rank_class(a['defense_rank'])}">{_fmt_rank(a['defense_rank'])}</span> <small>(Pass #{_esc(a['defense_pass_rank'])}, Rush #{_esc(a['defense_rush_rank'])}, Pts #{_esc(a['defense_scoring_rank'])})</small></td>
            <td class="metric-lbl">Defense Rank (1–32)</td>
            <td><span class="rank-pill {_rank_class(h['defense_rank'])}">{_fmt_rank(h['defense_rank'])}</span> <small>(Pass #{_esc(h['defense_pass_rank'])}, Rush #{_esc(h['defense_rush_rank'])}, Pts #{_esc(h['defense_scoring_rank'])})</small></td>
          </tr>
          <tr>
            <td><strong>{_fmt_num(a['ppg'])}</strong> / {_fmt_num(a['papg'])}</td>
            <td class="metric-lbl">PPG Scored / Allowed</td>
            <td><strong>{_fmt_num(h['ppg'])}</strong> / {_fmt_num(h['papg'])}</td>
          </tr>
          <tr>
            <td>{_fmt_num(a['takeaways'])} / {_fmt_num(a['giveaways'])} <small>({to_a})</small></td>
            <td class="metric-lbl">Takeaways / Giveaways (Diff)</td>
            <td>{_fmt_num(h['takeaways'])} / {_fmt_num(h['giveaways'])} <small>({to_h})</small></td>
          </tr>
          <tr>
            <td>{_fmt_num(a['passing_yards_ytd'])} yds <small>({_fmt_num(a['passing_ypg'])}/g)</small></td>
            <td class="metric-lbl">Passing Yards YTD (Per Game)</td>
            <td>{_fmt_num(h['passing_yards_ytd'])} yds <small>({_fmt_num(h['passing_ypg'])}/g)</small></td>
          </tr>
          <tr>
            <td>{_fmt_num(a['rushing_yards_ytd'])} yds <small>({_fmt_num(a['rushing_ypg'])}/g)</small></td>
            <td class="metric-lbl">Rushing Yards YTD (Per Game)</td>
            <td>{_fmt_num(h['rushing_yards_ytd'])} yds <small>({_fmt_num(h['rushing_ypg'])}/g)</small></td>
          </tr>
        </tbody>
      </table>

      <div class="sub-grid">
        <section class="sub-box">
          <h4>{_esc(a['abbreviation'])} Key Injuries</h4>
          {_render_injury_list(a['injuries'])}
        </section>
        <section class="sub-box">
          <h4>{_esc(h['abbreviation'])} Key Injuries</h4>
          {_render_injury_list(h['injuries'])}
        </section>
      </div>

      <section class="h2h-box">
        <h4>Last 5 Meetings ({_esc(a['abbreviation'])} vs {_esc(h['abbreviation'])})</h4>
        {_render_h2h(m['last_5_h2h'])}
      </section>
    </article>
    """


def export_html(report: dict[str, Any], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    matchups = report.get("matchups", [])
    cards_html = "\n".join(_render_card(m) for m in matchups)

    table_rows = []
    for m in matchups:
        a, h, w, o = m["away"], m["home"], m["weather"], m["odds"]
        table_rows.append(
            f"<tr>"
            f"<td>{_esc(m['date_et'])}<br><small>{_esc(m['time_et'])}</small></td>"
            f"<td><strong>{_esc(a['abbreviation'])} @ {_esc(h['abbreviation'])}</strong><br><small>{_esc(m['venue'])}</small></td>"
            f"<td>{_esc(w.get('summary'))}</td>"
            f"<td><strong>{_esc(o.get('home_spread_label'))}</strong></td>"
            f"<td>{_esc(o.get('over_under') if o.get('over_under') is not None else '—')}</td>"
            f"<td>{_esc(a['record_ytd'])} <small>({_esc(a['ats_record'])} ATS)</small><br>{_esc(h['record_ytd'])} <small>({_esc(h['ats_record'])} ATS)</small></td>"
            f"<td>#{_esc(a['offense_rank'])} / #{_esc(a['defense_rank'])}<br>#{_esc(h['offense_rank'])} / #{_esc(h['defense_rank'])}</td>"
            f"<td>{_fmt_num(a['ppg'])} / {_fmt_num(a['papg'])}<br>{_fmt_num(h['ppg'])} / {_fmt_num(h['papg'])}</td>"
            f"<td>{_fmt_num(a['passing_ypg'])} / {_fmt_num(a['rushing_ypg'])}<br>{_fmt_num(h['passing_ypg'])} / {_fmt_num(h['rushing_ypg'])}</td>"
            f"</tr>"
        )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NFL Week {report['week']} Matchups ({report['season']})</title>
<style>
  :root {{
    --bg: #0b1120;
    --card: #111827;
    --card-2: #1a2234;
    --border: #253047;
    --text: #e5e7eb;
    --muted: #9ca3af;
    --accent: #38bdf8;
    --good: #22c55e;
    --warn: #f59e0b;
    --bad: #ef4444;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.45;
  }}
  .wrap {{ max-width: 1280px; margin: 0 auto; padding: 20px; }}
  .topbar {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 12px; padding-bottom: 16px; border-bottom: 1px solid var(--border); margin-bottom: 18px;
  }}
  h1 {{ margin: 0; font-size: 1.5rem; letter-spacing: -0.02em; }}
  .meta-line {{ color: var(--muted); font-size: 0.875rem; margin-top: 4px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
  input, select, button {{
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 8px 12px; font-size: 0.9rem;
  }}
  button {{ cursor: pointer; background: #1e293b; }}
  button.active {{ border-color: var(--accent); color: var(--accent); }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(560px, 1fr)); gap: 18px; }}
  @media (max-width: 640px) {{ .cards {{ grid-template-columns: 1fr; }} }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    overflow: hidden; box-shadow: 0 6px 20px rgba(0,0,0,0.28);
  }}
  .card-head {{
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 10px; padding: 12px 16px; background: var(--card-2); border-bottom: 1px solid var(--border);
  }}
  .kickoff {{ font-weight: 700; font-size: 0.95rem; }}
  .venue {{ font-size: 0.82rem; color: var(--muted); }}
  .head-right {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .pill {{
    font-size: 0.78rem; padding: 4px 9px; border-radius: 999px;
    background: #0f172a; border: 1px solid var(--border);
  }}
  .pill-line {{ border-color: #0284c7; color: #bae6fd; }}
  .pill-ou {{ border-color: #7c3aed; color: #ddd6fe; }}
  .pill-weather {{ border-color: #334155; color: #cbd5e1; }}
  .matchup-banner {{
    display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 10px;
    padding: 14px 16px; border-bottom: 1px solid var(--border);
  }}
  .team-head {{ display: flex; align-items: center; gap: 10px; }}
  .team-head img {{ width: 38px; height: 38px; object-fit: contain; }}
  .team-title {{ font-weight: 700; font-size: 1rem; }}
  .team-sub {{ font-size: 0.8rem; color: var(--muted); }}
  .tag {{
    font-size: 0.65rem; text-transform: uppercase; padding: 2px 5px; border-radius: 4px;
    background: #334155; color: #e2e8f0; vertical-align: middle; margin-right: 4px;
  }}
  .tag-home {{ background: #0369a1; }}
  .vs-badge {{ font-weight: 800; color: var(--muted); font-size: 0.9rem; }}
  .stats-table {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; }}
  .stats-table th, .stats-table td {{
    padding: 7px 12px; border-bottom: 1px solid #1e293b; text-align: center;
  }}
  .stats-table th {{ color: var(--muted); font-size: 0.78rem; text-transform: uppercase; background: #0f172a; }}
  .metric-lbl {{ color: var(--muted); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.03em; }}
  .rank-pill {{ font-weight: 700; padding: 1px 6px; border-radius: 4px; }}
  .rank-good {{ background: rgba(34,197,94,0.18); color: #86efac; }}
  .rank-mid {{ background: rgba(245,158,11,0.15); color: #fde68a; }}
  .rank-bad {{ background: rgba(239,68,68,0.18); color: #fca5a5; }}
  .sub-grid {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 12px 16px;
    border-bottom: 1px solid var(--border);
  }}
  @media (max-width: 640px) {{ .sub-grid {{ grid-template-columns: 1fr; }} }}
  .sub-box h4, .h2h-box h4 {{
    margin: 0 0 8px 0; font-size: 0.78rem; text-transform: uppercase; color: var(--accent); letter-spacing: 0.04em;
  }}
  .inj-item {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; font-size: 0.8rem; margin-bottom: 4px; }}
  .inj-badge {{
    font-size: 0.68rem; font-weight: 700; padding: 1px 5px; border-radius: 4px; min-width: 28px; text-align: center;
  }}
  .st-out {{ background: rgba(239,68,68,0.25); color: #fca5a5; }}
  .st-doubtful {{ background: rgba(249,115,22,0.25); color: #fdba74; }}
  .st-questionable {{ background: rgba(245,158,11,0.25); color: #fde68a; }}
  .st-ir {{ background: rgba(148,163,184,0.2); color: #cbd5e1; }}
  .st-other {{ background: #334155; color: #e2e8f0; }}
  .inj-detail {{ color: var(--muted); }}
  .h2h-box {{ padding: 12px 16px; background: #0e1525; }}
  .h2h-row {{
    display: grid; grid-template-columns: 145px 150px 95px 1fr; gap: 8px;
    font-size: 0.8rem; padding: 3px 0; border-bottom: 1px dashed #1e293b;
  }}
  .h2h-row:last-child {{ border-bottom: none; }}
  .h2h-date {{ color: var(--muted); }}
  .h2h-score {{ font-weight: 600; }}
  .empty-note {{ color: var(--muted); font-size: 0.8rem; font-style: italic; }}
  .summary-table-wrap {{ display: none; overflow-x: auto; background: var(--card); border: 1px solid var(--border); border-radius: 12px; }}
  .summary-table {{ width: 100%; border-collapse: collapse; font-size: 0.84rem; }}
  .summary-table th, .summary-table td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }}
  .summary-table th {{ background: var(--card-2); color: var(--muted); font-size: 0.76rem; text-transform: uppercase; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="topbar">
    <div>
      <h1>NFL {report['season']} &bull; Week {report['week']} Matchup Tracker</h1>
      <div class="meta-line">{report['matchup_count']} games &bull; Generated {_esc(report['generated_at'])} &bull; Sources: ESPN, nflverse, Open-Meteo</div>
    </div>
    <div class="controls">
      <input id="searchBox" type="search" placeholder="Filter team, city, venue..." oninput="filterGames()">
      <select id="roofFilter" onchange="filterGames()">
        <option value="">All Roof Types</option>
        <option value="Outdoor">Outdoor</option>
        <option value="Dome">Dome</option>
        <option value="Retractable">Retractable</option>
      </select>
      <button id="btnCards" class="active" onclick="setView('cards')">Cards</button>
      <button id="btnTable" onclick="setView('table')">Summary Table</button>
    </div>
  </div>

  <div id="cardsView" class="cards">
    {cards_html}
  </div>

  <div id="tableView" class="summary-table-wrap">
    <table class="summary-table">
      <thead>
        <tr>
          <th>Kickoff (ET)</th>
          <th>Matchup &amp; Venue</th>
          <th>Weather</th>
          <th>Home Line</th>
          <th>O/U</th>
          <th>Record (ATS)<br><small>Away / Home</small></th>
          <th>Off / Def Rank<br><small>Away / Home</small></th>
          <th>PPG / PAPG<br><small>Away / Home</small></th>
          <th>Pass YPG / Rush YPG<br><small>Away / Home</small></th>
        </tr>
      </thead>
      <tbody>
        {"".join(table_rows)}
      </tbody>
    </table>
  </div>
</div>

<script>
function setView(mode) {{
  document.getElementById('cardsView').style.display = mode === 'cards' ? 'grid' : 'none';
  document.getElementById('tableView').style.display = mode === 'table' ? 'block' : 'none';
  document.getElementById('btnCards').classList.toggle('active', mode === 'cards');
  document.getElementById('btnTable').classList.toggle('active', mode === 'table');
}}
function filterGames() {{
  const q = document.getElementById('searchBox').value.trim().toLowerCase();
  const roof = document.getElementById('roofFilter').value;
  document.querySelectorAll('#cardsView .card').forEach(el => {{
    const matchText = !q || el.dataset.search.includes(q);
    const matchRoof = !roof || el.dataset.roof === roof;
    el.style.display = (matchText && matchRoof) ? '' : 'none';
  }});
}}
</script>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")
    return out_path
