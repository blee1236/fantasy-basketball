# Fantasy basketball

A ten-tab view of one Yahoo 9-category league: roster, live stats, standings, category leaders,
player rankings, strengths, targets, schedule, news and free agents.

League numbers are a dated snapshot. `scripts/build.py` turns a local export into
`data/league.json`. Live stats load from ESPN box scores, and news from ESPN and RotoWire. Opponents appear by
number (their place in the standings), not by name.
