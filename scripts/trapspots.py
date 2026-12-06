"""
Trap spots (update 116 preview, Dec 2026): situational flags on tonight's favorites, from the "Serie A Trap Week"
idea (Italian Soccer Report). Information only, not a pick rule.

Tested Dec 5 (project doc claude/trap-games-test.md): over 3 seasons, back-to-back favorites won ~5-7 points less
than a simple strength rating expected (worst vs a rested opponent), but on this season's real prices they won
slightly MORE than priced, so books already price rest. Letdown / lookahead / win streak showed no effect over 3
seasons. Shown so the user can see the spot; tracked against the price going forward.

for_game(away, home, slate, fav) -> list of {"key", "team", "text"} for the favorite (and a rest edge for the dog).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"

# what the Dec 5 test found, per flag (shown as the tag's tooltip)
NOTE = {
    "b2b": "3 seasons: B2B favorites won 5 pts less than their strength said; this season they won 1 pt MORE than "
           "the price (books price rest).",
    "b2b_rested": "3 seasons: B2B favorites vs a rested team won 7 pts less than their strength said; this season "
                  "+3 pts vs the price (34 games): already priced.",
    "3in4": "3 games in 4 nights: 3 seasons -1.5 pts vs strength; this season -3 pts vs price (80 games, not proven).",
    "letdown": "Coming off a 15+ point win: no effect over 3 seasons (+1.4); this season -4 pts vs price (62 games).",
    "lookahead": "Big game next (within 2 days vs a .600+ team): no effect over 3 seasons (-0.3); this season "
                 "-2.5 pts vs price (66 games).",
    "streak": "4+ game win streak: no effect over 3 seasons (-0.8); this season -7 pts vs price (44 games).",
}

_sched: dict | None = None


def _load(box) -> dict:
    """team -> sorted list of (date, opp, margin) for played games this season, plus win% helper data."""
    global _sched
    if _sched is not None:
        return _sched
    import polars as pl
    cur = box["season"].max()
    tg = (box.filter(pl.col("season") == cur)
          .group_by(["team", "date", "game_id"])
          .agg(pl.col("opp").first(), pl.col("team_score").first(), pl.col("opp_score").first())
          .sort(["team", "date"]))
    s: dict[str, list] = {}
    for r in tg.iter_rows(named=True):
        if r["team_score"] is None or r["opp_score"] is None:
            continue
        s.setdefault(r["team"], []).append((str(r["date"]), r["opp"], r["team_score"] - r["opp_score"]))
    _sched = s
    return s


def _wpct(s: dict, team: str, before: str) -> tuple[float, int]:
    g = [x for x in s.get(team, []) if x[0] < before]
    if not g:
        return 0.5, 0
    return sum(1 for x in g if x[2] > 0) / len(g), len(g)


def _next_game(team: str, slate: str) -> tuple[str, str] | None:
    d0 = date.fromisoformat(slate)
    for k in (1, 2):
        d = (d0 + timedelta(days=k)).isoformat()
        f = ROOT / "team_predictions" / f"{d}.json"
        if not f.exists():
            continue
        try:
            rows = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        for v in rows.values():
            if v.get("market") != "moneyline":
                continue
            if v.get("home") == team:
                return d, v.get("away")
            if v.get("away") == team:
                return d, v.get("home")
    return None


def for_game(box, away: str, home: str, slate: str, fav: str | None) -> list[dict]:
    if not fav or fav not in (away, home):
        return []
    s = _load(box)
    dog = home if fav == away else away
    d0 = date.fromisoformat(slate)
    out = []

    def rest(team):
        g = [x for x in s.get(team, []) if x[0] < slate]
        return ((d0 - date.fromisoformat(g[-1][0])).days, g) if g else (None, g)

    fr, fg = rest(fav)
    dr, _ = rest(dog)
    if fr == 1:
        if dr is not None and dr >= 2:
            out.append({"key": "b2b_rested", "team": fav, "text": f"{fav} 2nd night of a back-to-back · {dog} rested"})
        else:
            out.append({"key": "b2b", "team": fav, "text": f"{fav} 2nd night of a back-to-back"})
    elif len(fg) >= 2 and (d0 - date.fromisoformat(fg[-2][0])).days <= 3:
        out.append({"key": "3in4", "team": fav, "text": f"{fav} 3rd game in 4 nights"})
    if fg and fg[-1][2] >= 15:
        out.append({"key": "letdown", "team": fav, "text": f"{fav} won by {fg[-1][2]} last game"})
    st = 0
    for x in reversed(fg):
        if x[2] > 0:
            st += 1
        else:
            break
    if st >= 4:
        out.append({"key": "streak", "team": fav, "text": f"{fav} on a {st}-game win streak"})
    nx = _next_game(fav, slate)
    if nx:
        w, n = _wpct(s, nx[1], slate)
        if n >= 8 and w >= 0.6:
            dd = (date.fromisoformat(nx[0]) - d0).days
            out.append({"key": "lookahead", "team": fav,
                        "text": f"{fav} plays {nx[1]} ({round(w * n)}-{n - round(w * n)}) {'tomorrow' if dd == 1 else 'in 2 days'}"})
    for o in out:
        o["note"] = NOTE[o["key"]]
    return out


LOG = ROOT / "trapspots.json"


def record(slate: str, game_id, fav: str | None, tags: list[dict], started: bool) -> None:
    """Keep the pre-game trap tags for each game ({date: {game_id: {fav, keys}}}) so they can be graded vs the
    closing moneyline price later (data/team_predictions). First pre-game sighting wins; started games untouched."""
    if started or not fav:
        return
    try:
        d = json.loads(LOG.read_text()) if LOG.exists() else {}
    except Exception:  # noqa: BLE001
        d = {}
    day = d.setdefault(slate, {})
    k = str(game_id)
    keys = sorted(t["key"] for t in tags)
    if k in day and day[k].get("keys") == keys:
        return
    day[k] = {"fav": fav, "keys": keys}
    LOG.write_text(json.dumps(d, indent=1, sort_keys=True))
