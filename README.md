# Fantasy basketball

A twelve-tab view of one Yahoo 9-category league: live matchup, roster, live stats, standings, category leaders,
player rankings, player history, strengths, targets, schedule, news and free agents.

League numbers are a dated snapshot. `scripts/build.py` turns a local export into
`data/league.json`. `scripts/history.py` ranks every player for each season since 1993-94 from ESPN stats into
`data/history.json`. Live stats load from ESPN box scores, and news from ESPN and RotoWire. Opponents appear by league team name.
