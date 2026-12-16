# Edge research log (newest first). 1U = $100.

## Dec 16, 2026 (games Dec 6–15; first weekly entry, the Dec 9 run failed on a usage limit)

**Correction to Dec 5–6.** `out_ctx` holds BOTH teams' absences (build.py unions them). ideas3.py and ideas4.py read it as one
team's list, so "opponent's rim protector out" also flagged the team whose OWN rim protector was out, and the "teammate out" /
"opposing stopper / rebounder out" scans mixed teams too. Fixed in oos_leads.py (each absent player is assigned to his last team,
averages use only earlier games). Re-run on the season with the fix:
- Rim protector out, OVER, on the games it was found on: +2.0 pts, n 557, +21.8U (reported Dec 6: +4.6, n 858, +77U).
- Teammate-out / opposing-absence spots: re-scanned split by team, still nothing that holds up. They stay dead ends.
- 3-season box checks and the rim_out_w backtests use box scores, not out_ctx, so they are unaffected.

**Leads, out of sample** (edge = hit − price; only one 2-week block so far, and it is incomplete: 10 of 14 days)
| Lead | n (games) | Hit | Price | Edge | Units | Last 7 days | Kalshi rungs, fee in | Status |
|---|---|---|---|---|---|---|---|---|
| 1 rim out OVER, as found (both teams) | 267 (4) | 46.8 | 52.2 | −5.4 | −28.2U (−$2,818) | −5.8, n 195 | −2.9, n 969 | DEAD |
| 1 rim out OVER, corrected (opponent only) | 129 (4) | 52.7 | 52.3 | +0.4 | −0.2U (−$18) | −1.8, n 92 | +2.2, n 471, −18.8U | unproven; all 4 games are Myles Turner (MIL) |
| 2 tired star 34+ UNDER p/r/pra/pr | 5 (1) | 0.0 | 55.5 | −55.5 | −5.0U (−$500) | same | −39.9, n 20 | too few |
| 2b same, 32+ | 15 (4) | 33.3 | 55.1 | −21.7 | −5.9U (−$592) | same | −9.4, n 61 | too few |
| 3 star teammate returns, UNDER | 119 (5) | 47.9 | 51.7 | −3.8 | −8.2U (−$820) | −7.6, n 86 | −2.8, n 426 | DEAD |
| 4 own games 1–3 back, UNDER p/r/pra/pr | 77 (24) | 59.7 | 52.3 | +7.4 | +11.9U (+$1,191) | +11.0, n 70 | −1.9, n 256, −16.0U | open, NOT confirmed |
| 4 as coded Dec 6 (games 2–4 back) | 79 (27) | 50.6 | 52.2 | −1.6 | +0.8U (+$77) | +6.9, n 65 | −8.3, n 270 | DEAD by the rule |
| 5 star after huge game, OVER | 71 (36) | 52.1 | 53.8 | −1.6 | −3.0U (−$303) | −3.5, n 56 | +0.2, n 282, −26.1U | DEAD |
| 6 star, total 235+, OVER | 25 (2) | 24.0 | 50.0 | −26.0 | −13.3U (−$1,326) | −11.6, n 15 | −17.6, n 112 | too few |

Baseline, same dates: every over −3.2, every under −2.0 (n 3,413).
- **Why lead 4 is not called confirmed** although n ≥ 60 and edge > +2: (a) the Dec 6 code actually tested games 2–4 back while the
  write-up said 1–3, and the answer flips with that choice; (b) 77 props are only 28 player-games, 80% range −1.1 to +16.9, and
  without the best 3 player-games it is +1.4U; (c) the block is incomplete; (d) the same players' Kalshi unders lose money.
  From now on it is tracked as games 1–3 back (the written definition). Next week must hold without changing it.
- rim_out_w in data/tuning.json: still 0 (Dec 7 and Dec 14 tuner runs changed nothing).

**New ideas** (week_2026_12_16.py; definitions fixed first, about 50 cells read, both halves + 3-season box check)
- DEAD, tipster consensus (2+ tracked tipsters, same prop): independent opinions should add information, but overs hit 42.9% vs
  51.5%, n 28, −5.1U. Small sample; no 3-season check is possible.
- DEAD, body clock (2+ time zones within 2 days; Pacific team in the East; East team in the Pacific): scoring drops about 2–4%
  after a 2+ zone jump in all 3 past seasons, but the unders lose 5.5 pts to the price (n 666). East-in-Pacific points unders look
  good (+7.2, n 86) but come from 13 games, a thin second half, and the box effect changes sign.
- DEAD, opponent shot diet: volume shooters do make 4–11% more threes vs teams allowing the most 3PA (all 3 seasons), but the over is
  overpriced (−6.3, n 130). Unders vs the stingiest −1.6. Free-throw scorers vs foul-prone teams +2.3 (n 146, both halves), but the
  box effect was −0.1% in one season, so it fails.
- DEAD, shortened last game (≤70% of usual minutes): expected a bounce-back OVER; it lost 7.2 pts (n 333). The opposite side
  (points UNDER +7.8, n 72; all UNDER after a blowout +12.7, n 114 from 25 player-games) passed the halves and box checks, but
  short_robust.py breaks it: gone at a ≤75% cutoff (+0.3) and negative Nov 17–Dec 5 (−7.0 / −10.9).

Not tested yet: minutes-limit posts in beatnews.json (2 weeks of data on Dec 19), referee crews, national TV, late Kalshi moves.

Scripts: oos_leads.py [START] [END] (weekly grader), week_2026_12_16.py, short_robust.py.
