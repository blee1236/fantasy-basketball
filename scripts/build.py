"""Turn a Yahoo league export (.raw.txt, git-ignored) into data/league.json.

The raw export stays local. The published JSON includes league team names (Bennett
asked for them on 2026-12-28) but no managers' names or photos.

Usage: python3 scripts/build.py YYYY-MM-DD
"""
import datetime as dt, json, math, re, statistics as st, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MINE = "Bennett's Brilliant Team"
CATS = ["FG%", "FT%", "3PTM", "PTS", "REB", "AST", "ST", "BLK", "TO"]
SLOTS = {"10454": "PG", "6205": "SG", "10582": "G", "6515": "SF", "10275": "PF", "10595": "F",
         "10592": "C", "10294": "C", "5636": "Util", "5827": "Util", "6441": "BN", "10468": "BN",
         "5327": "BN", "10590": "IL", "10450": "IL"}
POOL = 156     # 12 teams x 13 active roster spots
ROSTER = 13    # best 13 count toward a team's strength
SPREAD = 1.5   # weekly luck, relative to the spread between teams

num = lambda s: float(s.replace(",", "").replace("%", "")) if s not in ("", "-") else 0.0
ordinal = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1:'st',2:'nd',3:'rd'}.get(n % 10,'th')}"

lines = (ROOT / ".raw.txt").read_text().split("\n")
standings = [l[2:].split("|") for l in lines if l.startswith("W~")][1:]
place = {r[1]: int(r[0]) for r in standings}
record = {r[1]: r[2] for r in standings}
h2h = {r[0]: r[1:] for r in (l[2:].split("|") for l in lines if l.startswith("H~"))}
recent = {f[0]: f[1:] for f in (l[2:].split("|") for l in lines if l.startswith("K~"))}

players = []
for l in lines:
    if not re.match(r"\d+\|", l):
        continue
    f = l.split("|")
    gp = num(f[6])
    if not gp:
        continue
    m = re.match(r"(GTD|DTD|INJ|SUSP|NA|O|Q)(?=$|Player|Video)", f[4])
    (fm, fa), (tm, ta) = ([num(x) for x in f[i].split("/")] for i in (10, 12))
    k = recent.get(f[0], [""] * 5)
    players.append(dict(id=f[0], n=f[1], t=f[2], pos=f[3], inj=m.group(1) if m else "", owner=f[5], gp=gp,
                        ros=f[9], raw=[fm, fa, tm, ta] + [num(x) for x in f[14:21]],
                        sgp=k[0], mpg=k[1], sr=k[2], l30=k[3]))


unknown = {p["owner"] for p in players} - set(place) - {"FA"}
assert not unknown, f"unrecognised roster status: {unknown}"

draft = dict(l[2:].split("|") for l in lines if l.startswith("D~"))
season = {}
for l in lines:
    if l.startswith("P~"):
        f = l[2:].split("|")
        season[f[0]] = [num(f[1])] + [num(x) for i in (3, 4) for x in f[i].split("/")] + [num(x) for x in f[5:12]]


def score(per_game, current=False):
    """Nine-category z-scores; percentages are weighted by attempts."""
    group = [p for p in players if not current or season.get(p["id"], [0])[0] >= (5 if per_game else 1)]
    for p in group:
        if current:
            gp, *r = season[p["id"]]
            p["_"] = r if per_game else [x * gp for x in r]
        else:
            p["_"] = [x / p["gp"] for x in p["raw"]] if per_game else p["raw"]
    pool = sorted(group, key=lambda p: -p["_"][4 + 1])[:POOL]
    for _ in range(12):
        fg = sum(p["_"][0] for p in pool) / sum(p["_"][1] for p in pool)
        ft = sum(p["_"][2] for p in pool) / sum(p["_"][3] for p in pool)
        for p in group:
            r = p["_"]
            p["v"] = [r[0] - fg * r[1], r[2] - ft * r[3], *r[4:10], -r[10]]
        mu = [st.mean(p["v"][i] for p in pool) for i in range(9)]
        sd = [st.pstdev(p["v"][i] for p in pool) for i in range(9)]
        for p in group:
            p["z"] = [(p["v"][i] - mu[i]) / sd[i] for i in range(9)]
        pool = sorted(group, key=lambda p: -sum(p["z"]))[:POOL]
    ranked = sorted(group, key=lambda p: -sum(p["z"]))
    return {p["id"]: (i + 1, sum(p["z"]), p["z"]) for i, p in enumerate(ranked)}


avg, tot = score(True), score(False)
cavg, ctot = score(True, True), score(False, True)
by = {p["id"]: p for p in players}
rosters = {t: [p["id"] for p in players if p["owner"] == t] for t in place}
val = lambda i: tot[i][1]


def strength(ids):
    best = sorted(ids, key=val, reverse=True)[:ROSTER]
    s = [sum(by[i]["raw"][j] for i in best) for j in range(11)]
    return [s[0] / s[1], s[2] / s[3], *s[4:10], -s[10]]


base = {t: strength(r) for t, r in rosters.items()}
sds = [st.pstdev(base[t][i] for t in base) for i in range(9)]
phi = lambda x: .5 * (1 + math.erf(x / math.sqrt(2)))


def expected(team, me):
    """Average categories won (of 9) against the other 11 teams."""
    return sum(phi((me[i] - o[i]) / (SPREAD * sds[i])) for t, o in base.items() if t != team
               for i in range(9)) / 11


now = {t: expected(t, base[t]) for t in base}
cat_rank = lambda i, s: 1 + sum(base[t][i] > s[i] for t in base if t != MINE)
mine = base[MINE]


def moved(new):
    """Categories where a move changes the projected league rank."""
    return [[CATS[i], cat_rank(i, mine), cat_rank(i, new)] for i in range(9) if cat_rank(i, mine) != cat_rank(i, new)]


adds = []
for p in players:
    if p["owner"] != "FA":
        continue
    best = None
    for d in sorted(rosters[MINE], key=val):
        if tot[d][0] <= 90 or SLOTS.get(d) == "IL":   # never suggest cutting a strong or stashed player
            continue
        new = strength([x for x in rosters[MINE] if x != d] + [p["id"]])
        g = expected(MINE, new) - now[MINE]
        if best is None or g > best[0] + .01:
            best = (g, d, new)
    if best and best[0] > 0:
        adds.append(dict(id=p["id"], drop=best[1], gain=round(best[0], 3), moves=moved(best[2])))
adds = sorted(adds, key=lambda a: -a["gain"])[:12]

trades = []
for t, r in rosters.items():
    if t == MINE:
        continue
    for x in r:
        for y in rosters[MINE]:
            # Fair on both views, and never ask the other side to take a clearly worse player.
            if tot[x][0] > 130 or tot[y][0] > 130:
                continue
            if val(x) - val(y) > .75 or avg[x][1] - avg[y][1] > .75 or val(y) - val(x) > 2:
                continue
            a = strength([i for i in rosters[MINE] if i != y] + [x])
            b = strength([i for i in r if i != x] + [y])
            g, h = expected(MINE, a) - now[MINE], expected(t, b) - now[t]
            if g > .02 and h > -.02:
                trades.append(dict(get=x, give=y, place=place[t], gain=round(g, 3), their=round(h, 3), moves=moved(a)))
trades.sort(key=lambda d: -d["gain"])
seen_get, seen_give, seen_team, picks = set(), {}, {}, []
for d in trades:
    if d["get"] in seen_get or seen_give.get(d["give"], 0) >= 3 or seen_team.get(d["place"], 0) >= 3:
        continue
    seen_get.add(d["get"])
    seen_give[d["give"]] = seen_give.get(d["give"], 0) + 1
    seen_team[d["place"]] = seen_team.get(d["place"], 0) + 1
    picks.append(d)
    if len(picks) == 10:
        break

# Season-to-date team totals, straight from Yahoo.
totals = {r[0]: [num(x) for x in r[1:]] for r in (l[2:].split("|") for l in lines if l.startswith("T~")) if r[0] in place}
srank = lambda t, i: 1 + sum((o[i] < totals[t][i]) if i == 8 else (o[i] > totals[t][i]) for o in totals.values())
teams = [dict(place=int(r[0]), name=r[1], me=r[1] == MINE, rec=r[2], pct=r[3], gb=r[4], last=r[5], moves=r[7], proj=round(now[r[1]], 2),
              tot=totals[r[1]], rk=[srank(r[1], i) for i in range(9)], wl=h2h[r[1]]) for r in standings]
cats = [dict(c=c, proj=cat_rank(i, mine), now=srank(MINE, i), wl=h2h[MINE][i], v=totals[MINE][i],
             avg=round(st.mean(t[i] for t in totals.values()), 3 if i < 2 else 0),
             z=round((mine[i] - st.mean(base[t][i] for t in base)) / sds[i], 2)) for i, c in enumerate(CATS)]

# Fantasy weeks run Monday to Sunday; week 17 spans the All-Star break.
start, weeks = dt.date(2026, 12, 28), []
for w in range(10, 21):
    end = start + dt.timedelta(days=13 if w == 17 else 6)
    weeks.append((w, start, end))
    start = end + dt.timedelta(days=1)
assert weeks[-1][2] == dt.date(2027, 3, 21)

ESPN = {"GSW": "gs", "NOP": "no", "NYK": "ny", "SAS": "sa", "UTA": "utah", "WAS": "wsh"}
nba = {}
for t in sorted({p["t"] for p in players}):
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{ESPN.get(t, t.lower())}/schedule?seasontype=2"
    days = [(dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")) - dt.timedelta(hours=5)).date()
            for e in json.load(urllib.request.urlopen(url, timeout=30))["events"]]
    nba[t] = [sum(a <= d <= b for d in days) for _, a, b in weeks]

sched = []
for f in (l[2:].split("|") for l in lines if l.startswith("M~") and not l.startswith("M~Wk")):
    w, opp = int(f[0]), f[1]
    row = dict(w=w, opp=place[opp], res=f[2], score=f[3].replace(" ", ""))
    if w >= 10:
        pr = [phi((mine[i] - base[opp][i]) / (SPREAD * sds[i])) for i in range(9)]
        row.update(res="", score="", exp=round(sum(pr), 1), pr=[round(x, 2) for x in pr])
    sched.append(row)

# Daily lineups for the current matchup: {"me": {date: [[slot, id], ...]}, "opp": {...}}
lineups = {"me": {}, "opp": {}}
for l in lines:
    if l.startswith("Y~"):
        side, d, r = l[2:].split("|")
        lineups[side][d] = [[a.replace("U", "Util"), b] for a, b in (x.split(":") for x in r.split())]

r4 = lambda xs: [round(x, 3) for x in xs]
out = dict(
    asOf=sys.argv[1], week=10, place=place[MINE], record=record[MINE], ord=[ordinal(i) for i in range(13)],
    expected=round(now[MINE], 2), powerRank=1 + sum(v > now[MINE] for v in now.values()),
    lineups=lineups, slots=SLOTS, catNames=CATS, cats=cats, teams=teams, adds=adds, trades=picks, sched=sched, nba=nba,
    weeks=[[w, a.isoformat(), b.isoformat()] for w, a, b in weeks],
    players=[dict(id=p["id"], n=p["n"], t=p["t"], pos=p["pos"], inj=p["inj"], ros=p["ros"], mpg=p["mpg"], l30=p["l30"], dp=int(draft.get(p["id"], 0)),
                  o=0 if p["owner"] == "FA" else -1 if p["owner"] == MINE else place[p["owner"]],
                  # rank and value for: rest-of-season average/total, current average/total
                  r=[x.get(p["id"], (None,))[0] for x in (avg, tot, cavg, ctot)],
                  v=[round(x[p["id"]][1], 2) if p["id"] in x else None for x in (avg, tot, cavg, ctot)],
                  z=[[round(q, 1) for q in x[p["id"]][2]] if p["id"] in x else None for x in (avg, tot, cavg, ctot)],
                  gp=p["gp"], ps=r4(x / p["gp"] for x in p["raw"]), cs=season.get(p["id"])) for p in players])
assert set(SLOTS) == set(rosters[MINE]), "SLOTS does not match the exported roster"
text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
(ROOT / "data/league.json").write_text(text)

if __name__ == "__main__":
    nm = lambda i: f"{by[i]['n']}({tot[i][0]}/{avg[i][0]})"
    print("expected", {place[t]: round(v, 2) for t, v in sorted(now.items(), key=lambda x: -x[1])})
    for c in cats: print(c)
    print("mine", [nm(i) for i in sorted(rosters[MINE], key=val, reverse=True)])
    for a in adds: print("ADD", nm(a["id"]), "drop", nm(a["drop"]), a["gain"], a["moves"])
    for d in picks: print("TRADE get", nm(d["get"]), "give", nm(d["give"]), d["place"], d["gain"], d["their"], d["moves"])
    print("top", [nm(i) for i in sorted(by, key=val, reverse=True)[:15]], len(text))
