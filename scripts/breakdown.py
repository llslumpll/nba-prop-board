"""
Game Breakdown (Jan 1 2027; user: "including something like that with its own tab for every game").

One tab per game tonight, the same walk-through done by hand in chat on Dec 31:
  1. Game script: the market's spread and total, the site's margin and total, and whether it looks like a
     blowout (starters sit late, overs on stars get risky) or a close game (better for props).
  2. Injuries: who is out or questionable on both teams.
  3. Site picks: the Combined model 4+ picks in this game (the site's main list).
  4. Site vs form: the site's lean next to the player's last 5 games at that line; where they agree, and
     where they disagree.
  5. Matchups: the defense's soft and tough spots by position (from the Matchup Sheet) and who fits them.
  6. Where it lines up: legs backed by 2+ of (Combined model, last-5 form, Matchup Sheet BACKED).
Reads only what the site already has; changes no picks.
"""

from __future__ import annotations

import json
from pathlib import Path

STATS = ("pts", "reb", "ast", "fg3m", "pra")
STAT_NAME = {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes", "pra": "pts+reb+ast"}
BLOWOUT = 9.5
CLOSE = 3.5
MIN_MIN = 20
LAB = Path(__file__).parent.parent / "data" / "lab.json"


def _meta(date: str) -> dict:
    try:
        return json.loads(LAB.read_text()).get("entries", {}).get(date, {}).get("meta", {})
    except Exception:  # noqa: BLE001
        return {}


def _hist(labctx) -> dict:
    import polars as pl
    raw = labctx.raw.filter(pl.col("season_type") == 2) if "season_type" in labctx.raw.columns else labctx.raw
    out = {}
    for (pid,), g in raw.sort("game_date").group_by(["athlete_id"]):
        g = g.filter(~pl.col("did_not_play").fill_null(False) & (pl.col("minutes").fill_null(0) > 0))
        if not g.height:
            continue
        pts, reb, ast, t3 = (g[c].fill_null(0).to_list() for c in ("points", "rebounds", "assists", "three_point_field_goals_made"))
        out[pid] = {"pts": pts, "reb": reb, "ast": ast, "fg3m": t3, "pra": [a + b + c for a, b, c in zip(pts, reb, ast)]}
    return out


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def build(preds: list, tpreds: list, today: str | None, games: list, injuries: dict | None, sh: dict | None, labctx) -> dict | None:
    if not today or not games:
        return None
    hist = _hist(labctx) if labctx is not None else {}
    meta = _meta(today)
    inj = [p for p in (injuries or {}).get("players") or [] if p.get("class") in ("out", "questionable", "doubtful")]
    out_now = {p.get("player") for p in inj if p.get("class") == "out"}
    sheet_games = {(g["away"], g["home"]): g for g in (sh or {}).get("games") or []}
    out = []
    for gm in games:
        away, home = gm.get("away"), gm.get("home")
        gid = gm.get("game_id")
        if not away or not home:
            continue
        gp = [p for p in preds if p.get("date") == today and {p.get("team"), p.get("opp")} == {away, home}
              and p.get("status") in (None, "pending") and p.get("player") not in out_now]
        if gid is None and gp:
            gid = gp[0].get("game_id")
        tp = {t["market"]: t for t in tpreds if t.get("date") == today and str(t.get("game_id")) == str(gid)}
        # 1) game script
        sp, to = tp.get("spread") or {}, tp.get("total") or {}
        mm = sp.get("market_margin") if sp else (tp.get("moneyline") or {}).get("market_margin")
        fav = home if (mm or 0) > 0 else away
        script = {
            "spread": sp.get("line"), "market_margin": mm, "fav": fav if mm is not None else None,
            # the blended number (model + market) is what the site's spread/total chance uses
            "our_margin": next((v for v in (sp.get("blend_margin"), sp.get("our_margin"), (tp.get("moneyline") or {}).get("our_margin")) if v is not None), None),
            "total": to.get("line"), "our_total": to.get("blend_total") if to.get("blend_total") is not None else to.get("our_total"),
            "spread_pick": sp.get("pick_label"), "spread_ch": sp.get("chance"), "spread_be": sp.get("break_even"),
            "total_pick": to.get("pick_label"), "total_ch": to.get("chance"), "total_be": to.get("break_even"),
            "kind": ("blowout" if mm is not None and abs(mm) >= BLOWOUT else "close" if mm is not None and abs(mm) <= CLOSE else "normal"),
        }
        # 2) injuries
        injs = sorted([p for p in inj if p.get("team") in (away, home)], key=lambda p: (p.get("team") != away, p.get("class") != "out", p.get("player")))
        # 3) Combined model picks in this game
        mp = []
        for k, m in meta.items():
            st, g, pl_ = k.split("|", 2)
            if str(g) == str(gid) and pl_ not in out_now:
                p = next((x for x in gp if x["player"] == pl_ and x["stat"] == st), None)
                mp.append({"player": pl_, "team": (p or {}).get("team"), "stat": st, "stat_name": STAT_NAME.get(st, st.upper()),
                           "call": m["call"], "line": m["line"], "edge": m.get("edge"), "ph": m.get("ph"), "src": m.get("line_source")})
        mp.sort(key=lambda x: -(x["edge"] or 0))
        # 4) site lean vs last 5
        agree, disagree = [], []
        for p in gp:
            if p.get("stat") not in STATS or not p.get("call") or p.get("line") is None or (p.get("proj_min") or 0) < MIN_MIN:
                continue
            h = (hist.get(p.get("player_id")) or {}).get(p["stat"]) or []
            if len(h) < 5:
                continue
            l5 = h[-5:]
            over = sum(1 for v in l5 if v > p["line"])
            under = sum(1 for v in l5 if v < p["line"])
            row = {"player": p["player"], "team": p.get("team"), "stat": p["stat"], "stat_name": STAT_NAME[p["stat"]],
                   "call": p["call"], "line": p["line"], "proj": round(p.get("projected") or 0, 1), "l5": l5,
                   "over": over, "under": under, "edge": round((p.get("chance") or 0) - (p.get("break_even") or 0.5), 3),
                   "src": p.get("line_source")}
            same = over if p["call"] == "OVER" else under
            other = under if p["call"] == "OVER" else over
            if same >= 4 and row["edge"] > 0:
                agree.append(row)
            elif other >= 4:
                disagree.append(row)
        agree.sort(key=lambda r: -r["edge"])
        disagree.sort(key=lambda r: -max(r["over"], r["under"]))
        # 5) matchups from the Matchup Sheet
        sg = sheet_games.get((away, home)) or {}
        spots = []
        for s in (sg.get("spots") or [])[:6]:
            spots.append({**{k: s[k] for k in ("pos", "grp", "off", "def", "stat", "stat_name", "rank", "kind", "side", "val")},
                          "players": [x for x in s["players"] if x["player"] not in out_now][:2]})
        spots = [x for x in spots if x["players"]]
        # 6) where it lines up
        sigs = {}
        for x in mp:
            sigs.setdefault((x["player"], x["stat"], x["call"]), {"row": x, "why": []})["why"].append("Combined model")
        for x in agree:
            sigs.setdefault((x["player"], x["stat"], x["call"]), {"row": x, "why": []})["why"].append(f"last 5: {x['over'] if x['call'] == 'OVER' else x['under']}/5")
        for s in sg.get("spots") or []:
            for x in s["players"]:
                if x.get("verdict") == "BACKED" and x["player"] not in out_now:
                    sigs.setdefault((x["player"], s["stat"], x["side"]), {"row": {"player": x["player"], "team": x["team"], "stat": s["stat"],
                                    "stat_name": STAT_NAME.get(s["stat"], s["stat"]), "call": x["side"], "line": x.get("lnum")}, "why": []})["why"].append(
                        f"{s['def']} allow the {_ord(s['rank'])}-most {STAT_NAME.get(s['stat'], s['stat'])} to {s['grp']}" if s["kind"] == "soft"
                        else f"{s['def']} allow the {_ord(s['rank'])}-most {STAT_NAME.get(s['stat'], s['stat'])} to {s['grp']} (tough)")
        lines_up = [{**v["row"], "why": v["why"]} for v in sigs.values() if len(v["why"]) >= 2]
        out.append({"away": away, "home": home, "tip": gm.get("tip"), "tab": f"{away.lower()}-{home.lower()}", "script": script,
                    "injuries": injs, "meta": mp, "agree": agree[:5], "disagree": disagree[:4], "spots": spots, "lines_up": lines_up})
    return {"games": out, "date": today}
