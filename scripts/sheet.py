"""Matchup Sheet (Dec 22, 2026; user: "create a better version of that [EducatedWagers / TommyLocks cheat sheet]").

His sheet lists, per game, "X allows the Nth-most [stat] to [position] -> players". Our Dec 21 test (project doc
claude/dvp-sheets-test.md: 21,708 priced props, walk-forward ranks) found those soft spots go over no more often than
any other prop: the books already price them. So this sheet keeps his layout but adds what decides a bet:
the price (Kalshi rung or book line), our model's chance, the player's own hit rate at that number (season / L10),
his minutes, and a verdict:

  BACKED     our model AND his season hit rate both beat the price by a few points
  PRICED IN  the soft spot is real but the price already reflects it
  AVOID      the price is higher than both our model and his hit rate

Soft spots (rank 1-5 = allows the most to that position) are checked for OVERS; tough spots (bottom 5) for UNDERS.
Ranks: this season, per game allowed to PG / SG / SF / PF / C (Dec 23: five positions via positions.py; was G/F/C).
"""
from __future__ import annotations

import statistics as stt

import polars as pl

STATS = {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes", "pra": "pts+reb+ast"}
GROUP = {"PG": "point guards", "SG": "shooting guards", "SF": "small forwards", "PF": "power forwards", "C": "centers"}
POS_ORDER = list(GROUP)
TOP = 5            # soft = ranks 1..5, tough = last 5
BACK = 0.04        # model and hit rate must beat the price by this much
MIN_MIN = 18.0     # projected minutes to be listed


def _pg(pos) -> str:
    p = str(pos or "").upper()
    return "C" if p.startswith("C") else ("G" if "G" in p else "F")


def _five() -> dict:
    """Dec 23 (user: "sheets by position, pg, sg, sf, forward, center"): player_id -> PG/SG/SF/PF/C
    from positions.py (NBA.com listed starts first, else how he plays)."""
    try:
        import dataio
        b = dataio.load_box()
        return dict(b.select("player_id", "dpos").unique("player_id", keep="last").iter_rows())
    except Exception as e:  # noqa: BLE001
        print(f"sheet: five positions unavailable ({e})")
        return {}


def _pos5(pid, espn_pos, five: dict) -> str:
    p = five.get(pid)
    if p in GROUP:
        return p
    g = _pg(espn_pos)
    return {"G": "SG", "F": "SF", "C": "C"}[g]


def _allowed(raw: pl.DataFrame, five: dict) -> dict:
    """{position: {stat: [(team_raw, per_game, rank)]}} sorted by most allowed first."""
    played = raw.filter(~pl.col("did_not_play").fill_null(False) & (pl.col("minutes").fill_null(0) > 0))
    played = played.with_columns(
        pl.struct(["athlete_id", "athlete_position_abbreviation"]).map_elements(
            lambda r: _pos5(r["athlete_id"], r["athlete_position_abbreviation"], five), return_dtype=pl.Utf8).alias("pg"),
        pl.col("points").fill_null(0).alias("pts"), pl.col("rebounds").fill_null(0).alias("reb"),
        pl.col("assists").fill_null(0).alias("ast"), pl.col("three_point_field_goals_made").fill_null(0).alias("fg3m"))
    played = played.with_columns((pl.col("pts") + pl.col("reb") + pl.col("ast")).alias("pra"))
    games = played.select("game_id", "opponent_team_abbreviation").unique().group_by("opponent_team_abbreviation").agg(pl.len().alias("g"))
    out = {}
    for grp in GROUP:
        tot = (played.filter(pl.col("pg") == grp).group_by("opponent_team_abbreviation").agg([pl.col(s).sum() for s in STATS])
               .join(games, on="opponent_team_abbreviation", how="right").fill_null(0))
        out[grp] = {}
        for s in STATS:
            per = sorted(((r["opponent_team_abbreviation"], r[s] / r["g"]) for r in tot.iter_rows(named=True) if r["g"]), key=lambda t: -t[1])
            out[grp][s] = [(t, round(v, 2), i) for i, (t, v) in enumerate(per, 1)]
    return out


def _price_pick(p: dict, side: str, hist: list[float]):
    """Choose the number to judge: a Kalshi rung priced 55-85% (closest to 70%), else the book line.
    Returns (label, threshold_for_hit, price, model_chance) or None."""
    import model
    best = None
    for q in p.get("kladder") or []:
        r, bid, ask = q[0], q[1], q[2]
        if bid is None or ask is None:
            continue
        pm = model.prob_over(p["stat"], p["projected"], p["var"], r - 0.5)
        if pm is None:
            continue
        price, ch, lab = (ask, pm, f"{r}+") if side == "OVER" else (1 - bid, 1 - pm, f"under {r - 0.5:g}")
        if 0.55 <= price <= 0.85 and (best is None or abs(price - 0.70) < abs(best[2] - 0.70)):
            best = (lab, r, round(price, 3), round(ch, 3), "Kalshi")
    if best:
        return best
    ln, be = p.get("line"), p.get("be_over") if side == "OVER" else p.get("be_under")
    if ln is None or be is None:
        return None
    pm = model.prob_over(p["stat"], p["projected"], p["var"], ln)
    if pm is None:
        return None
    thr = int(ln) + 1 if side == "OVER" else ln
    return ((f"o{ln:g}" if side == "OVER" else f"u{ln:g}"), thr, round(be, 3), round(pm if side == "OVER" else 1 - pm, 3),
            {"prizepicks": "PrizePicks", "fanduel": "FanDuel", "draftkings": "DraftKings"}.get(p.get("line_source") or "", (p.get("line_source") or "book").capitalize()))


def build(preds: list, today: str, labctx, games: list) -> dict | None:
    raw = labctx.raw.filter(pl.col("season_type") == 2) if "season_type" in labctx.raw.columns else labctx.raw
    five = _five()
    al = _allowed(raw, five)
    n_teams = len(al["C"]["pts"])
    to_raw = labctx.to_raw
    # per-player history (this season) for hit rates and minutes
    hist = {}
    for (pid,), g in raw.sort("game_date").group_by(["athlete_id"]):
        g = g.filter(~pl.col("did_not_play").fill_null(False) & (pl.col("minutes").fill_null(0) > 0))
        if not g.height:
            continue
        pts, reb, ast, t3 = (g[c].fill_null(0).to_list() for c in ("points", "rebounds", "assists", "three_point_field_goals_made"))
        hist[pid] = {"pts": pts, "reb": reb, "ast": ast, "fg3m": t3, "pra": [a + b + c for a, b, c in zip(pts, reb, ast)],
                     "min": g["minutes"].fill_null(0).to_list(), "pos": _pos5(pid, g["athlete_position_abbreviation"].to_list()[-1], five)}
    today_p = [p for p in preds if p.get("date") == today and p.get("stat") in STATS and p.get("status") in (None, "pending")]
    by_team_stat = {}
    for p in today_p:
        by_team_stat.setdefault((p.get("team"), p["stat"]), []).append(p)
    out_games = []
    for gm in games:
        away, home = gm.get("away"), gm.get("home")
        if not away or not home:
            continue
        g_out = {"away": away, "home": home, "tip": gm.get("tip"), "spots": [], "out": {}}
        gp = [p for p in today_p if {p.get("team"), p.get("opp")} == {away, home}]
        outs = sorted({x for p in gp for x in (p.get("out_ctx") or [])})
        g_out["outs"] = outs
        for off, dfn in ((away, home), (home, away)):
            draw = to_raw.get(dfn, dfn)
            for grp in GROUP:
                for st in STATS:
                    lst = al[grp][st]
                    row = next((x for x in lst if x[0] == draw), None)
                    if not row:
                        continue
                    rank = row[2]
                    kind = "soft" if rank <= TOP else ("tough" if rank > n_teams - TOP else None)
                    if not kind:
                        continue
                    side = "OVER" if kind == "soft" else "UNDER"
                    players = []
                    for p in by_team_stat.get((off, st), []):
                        h = hist.get(p.get("player_id"))
                        if not h or h["pos"] != grp or (p.get("proj_min") or 0) < MIN_MIN or len(h[st]) < 5:
                            continue
                        pick = _price_pick(p, side, h[st])
                        if not pick:
                            continue
                        lab, thr, price, ours, src = pick
                        vals = h[st]
                        hit = (lambda xs: sum(1 for v in xs if (v >= thr if side == "OVER" else v < thr)) / len(xs))
                        sea, l10 = hit(vals), hit(vals[-10:])
                        mins = h["min"][-5:]
                        steady = len(mins) >= 3 and stt.pstdev(mins) <= 7
                        if ours >= price + BACK and sea >= price + BACK * 0.75 and steady:
                            verdict = "BACKED"
                        elif ours < price - BACK and sea < price - BACK:
                            verdict = "AVOID"
                        else:
                            verdict = "PRICED IN"
                        players.append({"key": f"{st}|{p.get('game_id')}|{p['player']}", "side": side,
                                        "lnum": (thr - 0.5) if src == "Kalshi" else p.get("line"),
                                        "player": p["player"], "pid": p.get("player_id"), "team": off, "pos": grp, "opp": dfn, "pick": lab, "src": src,
                                        "price": price, "ours": ours, "sea": round(sea, 3), "l10": round(l10, 3),
                                        "n": len(vals), "n10": len(vals[-10:]), "min": round(stt.mean(mins), 1) if mins else None,
                                        "steady": steady, "proj": p.get("projected"), "verdict": verdict,
                                        "edge": round(min(ours, sea) - price, 3)})
                    if players:
                        players.sort(key=lambda x: -x["edge"])
                        g_out["spots"].append({"pos": grp, "off": off, "def": dfn, "grp": GROUP[grp], "stat": st, "stat_name": STATS[st],
                                               "rank": rank, "val": row[1], "kind": kind, "side": side, "players": players,
                                               "backed": sum(1 for x in players if x["verdict"] == "BACKED")})
        g_out["spots"].sort(key=lambda s: (-s["backed"], s["kind"] != "soft", s["rank"] if s["kind"] == "soft" else -s["rank"]))
        g_out["backed"] = sum(s["backed"] for s in g_out["spots"])
        if g_out["spots"]:
            out_games.append(g_out)
    out_games.sort(key=lambda g: g.get("tip") or "")
    allp = [x for g in out_games for s in g["spots"] for x in s["players"]]
    by_pos = {k: [] for k in POS_ORDER}
    for g in out_games:
        for sp in g["spots"]:
            by_pos[sp["pos"]].append({**sp, "away": g["away"], "home": g["home"], "tip": g.get("tip")})
    for k in by_pos:
        by_pos[k].sort(key=lambda s: (-s["backed"], s["kind"] != "soft"))
    pos_counts = {k: {"backed": sum(s["backed"] for s in v), "spots": len(v)} for k, v in by_pos.items()}
    return {"games": out_games, "n_teams": n_teams, "top": TOP, "by_pos": by_pos, "pos_counts": pos_counts, "pos_names": GROUP,
            "counts": {v: sum(1 for x in allp if x["verdict"] == v) for v in ("BACKED", "PRICED IN", "AVOID")}}


def record_backed(sh: dict | None, today: str | None, now) -> int:
    """Freeze tonight's BACKED rows (first sighting only, games not started) into data/sheet_backed.json so the Lab
    grades them forward (strategy "sheet"). Never overwrites an entry."""
    import json
    from pathlib import Path
    if not sh or not today:
        return 0
    f = Path(__file__).resolve().parent.parent / "data" / "sheet_backed.json"
    try:
        st = json.loads(f.read_text())
    except Exception:  # noqa: BLE001
        st = {}
    day = st.setdefault(today, {})
    n = 0
    for g in sh.get("games", []):
        for s in g["spots"]:
            for x in s["players"]:
                if x["verdict"] != "BACKED":
                    continue
                k = f"{x['key']}|{x['pick']}"
                if k in day:
                    continue
                day[k] = {"call": x["side"], "line": x["lnum"], "break_even": x["price"], "ours": x["ours"], "sea": x["sea"],
                          "src": x["src"], "spot": f"{s['def']} {s['kind']} {s['stat']} to {s['grp']} (#{s['rank']})",
                          "at": now.strftime("%Y-%m-%d %H:%M UTC")}
                n += 1
    f.write_text(json.dumps(st, indent=1, sort_keys=True))
    return n
