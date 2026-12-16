# Situational-edge research (started Dec 5–6, 2026)

Scripts from the "trap games" investigation (project doc claude/trap-games-test.md). Not part of the site build.
They expect the repo at /home/claude/nba-prop-board, the venv with polars, and write scratch output to /tmp/trap/
(create it first: `mkdir -p /tmp/trap`).

- trap.py / hist.py: moneyline trap spots vs price (this season) and vs a strength rating (3 seasons).
- props.py, ideas.py, ideas2.py, ideas3.py, ideas4.py: situational scans on priced props (both sides at their own
  price, pushes dropped, split into halves). Each prints only cells that beat the price in both halves.
- games2.py / tot3.py: game totals and spreads by fatigue; 3-season scoring check.
- star3.py, rim3.py: 3-season box-score effect checks (fatigue, opponent rim protector out).
- kal.py: Kalshi rung prices vs hit rate by 5-cent band (YES at ask, NO at 1 - bid, taker fee).
- effect.py -> adjust.py -> modelbias.py: real effect sizes (3 seasons, vs last-20 average), how much the books
  move lines for each situation, and our projection's bias by situation. effect.py writes /tmp/trap/recs_cur.json
  and /tmp/trap/effects.json used by the other two.
- bt_b2b.py, bt_rim.py, bt_rimknob.py: walk-forward backtests with the weekly tuner's windows (tune._windows).

Rules used: a lead counts only if it beats the price in BOTH halves of the sample, survives a 3-season box-score
check, and then holds on games it was not found on (out of sample). Many cells are scanned, so expect shrinkage.

**Warning (Dec 16, 2026):** `out_ctx` in data/predictions lists the absences of BOTH teams. ideas3.py and ideas4.py treat it as one
team's list, so their rim-protector and teammate-out results are contaminated. Use oos_leads.py, which splits it by team. Weekly
results are in LOG.md.
