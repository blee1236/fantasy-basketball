"""Rank every NBA player in nine categories for each season since 1993-94.

Uses ESPN's season stats and the same z-score method as build.py, and writes data/history.json.
ESPN's lists for earlier seasons are missing players, so ranks from them would be wrong.

Usage: python3 scripts/history.py YYYY-MM-DD
"""
import json, sys, urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from zscore import zscores

ROOT = Path(__file__).resolve().parent.parent
FIRST, CURRENT = 1994, 2027    # seasons are named by the year they end
URL = ("https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/statistics/byathlete"
       "?season={}&seasontype=2&limit=1000&page=1&isqualified=false")
STATS = ["fieldGoalsMade", "fieldGoalsAttempted", "freeThrowsMade", "freeThrowsAttempted",
         "threePointFieldGoalsMade", "points", "rebounds", "assists", "steals", "blocks", "turnovers"]


def season(year):
    d = json.load(urllib.request.urlopen(URL.format(year), timeout=60))
    assert d["pagination"]["pages"] == 1 and d["pagination"]["count"] == len(d["athletes"]) > 380, year
    names = {c["name"]: c["names"] for c in d["categories"]}
    stat, who = {}, {}
    for a in d["athletes"]:
        t = {k: float(v.replace(",", "")) for c in a["categories"] for k, v in zip(names[c["name"]], c["totals"])
             if k in STATS or k in ("gamesPlayed", "minutes")}
        if t["gamesPlayed"]:
            stat[a["athlete"]["id"]], who[a["athlete"]["id"]] = t, a["athlete"]
    games = max(t["gamesPlayed"] for t in stat.values())
    # Averages need a real sample: 20 games in a full season, 5 while a season is under way.
    least = 5 if year == CURRENT else min(20, round(games / 4))
    total = {i: [t[k] for k in STATS] for i, t in stat.items()}
    avg, base_avg = zscores({i: [x / stat[i]["gamesPlayed"] for x in r] for i, r in total.items()
                             if stat[i]["gamesPlayed"] >= least})
    tot, base_tot = zscores(total)
    flat = lambda b: [round(x, 6) for x in (b[0], b[1], *b[2], *b[3])]
    info = dict(min=least, n=[len(avg), len(tot)], base=[flat(base_avg), flat(base_tot)])
    # season, team, games, minutes, average rank (0 = too few games), total rank, 11 totals
    rows = {i: (who[i]["displayName"], who[i].get("debutYear") or 0,
                [year, who[i].get("teamShortName") or "", int(t["gamesPlayed"]), int(t["minutes"]),
                 avg[i][0] if i in avg else 0, tot[i][0], *map(int, total[i])]) for i, t in stat.items()}
    return year, info, rows


def main():
    seasons, players = {}, {}
    with ProcessPoolExecutor(6) as ex:
        for year, info, rows in ex.map(season, range(FIRST, CURRENT + 1)):
            seasons[year] = info
            for i, (name, debut, row) in rows.items():
                p = players.setdefault(i, [name, debut, []])
                p[0], p[1] = name, debut
                p[2].append(row)
    out = dict(asOf=sys.argv[1], first=FIRST, current=CURRENT, seasons=seasons, players=list(players.values()))
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    (ROOT / "data/history.json").write_text(text)
    print(len(players), "players", len(text), "bytes")


if __name__ == "__main__":
    main()
