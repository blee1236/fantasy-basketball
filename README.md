# Fantasy basketball

A nine-tab view of one Yahoo 9-category league: roster, standings, category leaders,
player rankings, strengths, targets, schedule, news and free agents.

League numbers are a dated snapshot. `scripts/build.py` turns a local export into
`data/league.json`. News loads live from ESPN and RotoWire. Opponents appear by
standings place, not by name.
