# Edge research log (newest first). 1U = $100.

## Dec 30, 2026 (out of sample Dec 6–29: 22 game dates, 9,817 priced props; last 7 days = Dec 23–29)

**Leads, out of sample** (edge = hit − price; block 1 = Dec 6–19, block 2 = Dec 20–29, 10 of 14 days)
| Lead | n (games) | Hit | Price | Edge | Units | Last 7 days | Blocks | Kalshi rungs, fee in | Status |
|---|---|---|---|---|---|---|---|---|---|
| 1 opp rim protector out, OVER | 469 (16) | 51.6 | 53.0 | −1.4 | −6.6U (−$662) | −3.9, n 179 | −2.5 / −0.6 | −1.4, n 1,722, −169U | DEAD (n ≥ 60, edge ≤ 0); 11 of 17 flags are Myles Turner |
| 2 tired star 34+, UNDER p/r/pra/pr | 65 (18) | 58.5 | 54.8 | +3.6 | +5.5U (+$553) | +32.2, n 21 (6 games) | −16.2 / +12.5 | +1.8, n 263, +15.8U | open; first week over n 60, but block 1 is negative so the rule can't confirm it; the jump is one hot week of 6 games |
| 2b same, 32+ | 254 (44) | 54.3 | 53.3 | +1.0 | +6.1U (+$607) | +4.7, n 134 | −4.3 / +3.3 | +1.2, n 994, −3.9U | back above 0 (was −3.1); below +2 and block 1 negative |
| 2c same, 32+, rebounds only | 81 (42) | 53.1 | 52.3 | +0.8 | −0.5U (−$45) | −2.2, n 45 | +2.6 / +0.1 | −1.3, n 343, −48U | open, fading (was +4.5) |
| 3 star teammate returns, UNDER | 249 (10) | 49.0 | 52.3 | −3.3 | −16.5U (−$1,651) | −2.9, n 100 | −3.6 / −2.9 | −3.8, n 910 | DEAD |
| 4 own games 1–3 back, UNDER | 235 (72) | 51.5 | 53.0 | −1.5 | −8.1U (−$812) | −0.8, n 81 | +1.9 / −4.8 | −2.6, n 774 | DEAD |
| 5 star after huge game, OVER | 198 (100) | 51.5 | 53.4 | −1.9 | −6.3U (−$631) | −0.5, n 71 | −1.0 / −2.8 | −0.6, n 821 | DEAD |
| 6 star, total 235+, OVER | 58 (6) | 37.9 | 51.1 | −13.2 | −15.7U (−$1,567) | −1.4, n 20 | −28.7 / +1.3 | −9.0, n 244 | losing; dead at n 60 |

Baseline, same dates: every over −2.5, every under −2.9 (n 9,817).
- Nothing is CONFIRMED. Lead 1 is now dead too. Only the tired-star unders (2/2b/2c) are still above zero, all with a losing first block.
- rim_out_w in data/tuning.json: still 0 (the tuner tried 0.02 and rejected it again).

**New ideas** (week_2026_12_30.py; definitions fixed first; halves split at Nov 30 on Oct 31–Dec 29 priced props; 3-season box check)
- DEAD, overtime hangover (team's last game went to OT 1–2 days ago, starters UNDER): extra minutes should cost legs. No box effect
  (starters' minutes −1.2/−1.1/+0.9%, points +2.2/+0.1/−0.6%); unders +1.2 (n 294, 16 games) but the first half is −1.9.
  Players with 40+ min in that OT game: +1.8 (n 135), second half −7.7. (Overs lose 6.5 — the book already shades these.)
- DEAD, cold shooter with normal volume (last-3 true shooting 6+ pts under his norm, FGA ≥ 90% of normal, points OVER): expected
  shooting luck to regress. The box says it doesn't bounce back (points −1.0/−0.8/+0.7% vs normal) and the overs lose 5.1 (n 522);
  pra overs −2.2, 3s overs −3.0.
- DEAD, long homestand (team's 4th+ straight home game, OVER): overs −5.2 (n 1,734, 58 games), starters' points overs −6.7; box
  effect changes sign across seasons (+3.3/+0.4/−2.0%).
- NOT TESTABLE yet, minutes-limit posts: 5 of 779 beatnews posts since Dec 6. Retry at 30+.

Not tested yet: referee crews and national TV (no free source reachable from the research box), last-hour Kalshi moves (kladder is
still one snapshot per prop), expiring contracts near the Feb deadline (no contract data in the repo).

Scripts: oos_leads.py 2026-12-06 2026-12-29, week_2026_12_30.py.

## Dec 23, 2026 (out of sample Dec 6–22: 16 game dates, 6,634 priced props; last 7 days = Dec 16–22)

**Leads, out of sample** (edge = hit − price; block 1 = Dec 6–19 complete, block 2 = Dec 20–22 only, 3 of 14 days)
| Lead | n (games) | Hit | Price | Edge | Units | Last 7 days | Blocks | Kalshi rungs, fee in | Status |
|---|---|---|---|---|---|---|---|---|---|
| 1 opp rim protector out, OVER | 290 (10) | 52.4 | 52.2 | +0.2 | +3.1U (+$314) | +0.0, n 161 | −2.5 / +5.4 | +1.2 edge, n 1,051, −62.7U | open; block 1 is negative, so it cannot meet the CONFIRMED rule; 7 of 11 flags are Myles Turner (MIL) |
| 2 tired star 34+, UNDER p/r/pra/pr | 44 (12) | 45.5 | 55.4 | −10.0 | −7.3U (−$728) | −4.2, n 39 | −16.2 / −4.8 | −5.3, n 180 | too few, losing |
| 2b same, 32+ | 120 (24) | 50.8 | 53.9 | −3.1 | −6.7U (−$671) | −0.4, n 105 | −4.3 / −1.1 | −0.5, n 467 | DEAD |
| 2c same, 32+, rebounds only | 36 (22) | 55.6 | 51.1 | +4.5 | +2.1U (+$208) | +6.5, n 33 | +2.6 / +7.1 | +0.1, n 152, −22.0U | open, too few (needs 60) |
| 3 star teammate returns, UNDER | 149 (6) | 48.3 | 51.9 | −3.6 | −10.3U (−$1,025) | −2.8, n 30 | −3.6 / – | −3.0, n 537 | DEAD |
| 4 own games 1–3 back, UNDER | 154 (48) | 51.3 | 53.1 | −1.8 | −6.0U (−$601) | −11.1, n 77 | +1.9 / −14.0 | −3.9, n 498 | DEAD (was +7.4 last week) |
| 5 star after huge game, OVER | 127 (68) | 51.2 | 53.8 | −2.6 | −6.0U (−$604) | −3.9, n 56 | −1.0 / −9.2 | −0.8, n 523 | DEAD |
| 6 star, total 235+, OVER | 38 (4) | 31.6 | 50.9 | −19.3 | −14.9U (−$1,489) | −6.6, n 13 | −28.7 / +6.7 | −13.8, n 161 | too few, losing |

Baseline, same dates: every over −2.1, every under −3.2 (n 6,634). Variants 4y (games 2–4 back) −3.9 and 4z (first game back) −8.2 also lose.
- Of the six Dec 6 leads, 3, 4 and 5 are now dead by the rule, 2 (all stats) is dead at 32+ and losing at 34+, and 6 is losing on a small sample.
  Only 2c (tired heavy-minute star, rebounds UNDER) and 1 (rim protector out) are still positive, and neither can be confirmed yet.
- rim_out_w in data/tuning.json: still 0. The latest tuner run tried 0.02 and rejected it (score slightly worse in all three windows).

**New ideas** (week_2026_12_23.py; definitions fixed first; halves split at Nov 27 on Oct 31–Dec 22 priced props; 3-season box check on starters with 28+ min)
- DEAD, big spread (starters on a 10+ favorite or 10+ underdog, UNDER): blowouts should cut starters' minutes. The box check agrees for
  favorites' minutes (−1.1% to −1.8% every season), but their points go UP (+0.3% to +2.4%), and the unders lose 2.3 pts (n 1,106);
  underdog starters' unders lose 5.4 (n 780). Only rebounds/pra unders on favorites were positive, in one half only.
- DEAD, rematch (same opponent in the last game or within 7 days, UNDER): familiarity should help defenses. No box effect (scoring is
  slightly UP in rematches all 3 seasons) and the unders lose 3.7 (n 746, 28 games).
- DEAD, early tip (before 4 pm ET, UNDER): body clock / broken routine. Unders −3.7 (n 700, 12 games), overs −1.9; no old tip times for a
  3-season check anyway.
- NOT TESTABLE, minutes-limit posts: data/beatnews.json has 588 posts since Dec 6 but only 4 mention a minutes limit. Retry when 30+.

Not tested yet: referee crews, national TV, last-hour Kalshi moves (kladder is one snapshot per prop; needs timed snapshots).

Scripts: oos_leads.py 2026-12-06 2026-12-22 (weekly grader), week_2026_12_23.py.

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
