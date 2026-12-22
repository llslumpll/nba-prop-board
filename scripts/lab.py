"""
The Lab (update 119, Dec 7 2026): shadow-test candidate strategies LIVE, forward only.

Why (Dec 7 review with the user): judging one idea at a time with a pass/fail line both throws away real 2-3 point
edges (a true +2 pt edge with 100 picks per half passes "both halves positive" only ~43% of the time) and lets noise in
(58 of 800 no-edge cells passed "+4 in both halves" at n=60 in a simulation). New games can't be overfit, so every
candidate is recorded here the moment it qualifies, at the line and price it had then, and graded only on games played
after it was recorded. Nothing here changes the site's picks.

Strategies:
  g5_open_st    Game Best 5 spreads/totals at the opening line (+20.9U at the open Oct 20-Dec 6, ML excluded)
  pv_open_kal   Best Value props on Kalshi at the opening line (+13.1U on 209)
  p5_open_over  Best 5 prop OVERS at the opening line (61.2% vs 62.2%, -11.9U on 729: overs beat unders)
  meta          The combined "beat the price" model (metamodel.py), predicted edge > 4 pts. Walk-forward Nov 2-Dec 6:
                869 picks +16.3U (+1.9%), but not monotonic (edge > 8: -13.2U) and Brier 0.2475 vs 0.2485 for the price
                alone, i.e. close to no edge. Kept as a live check, not trusted.
  reb10_bench   (added Dec 15, user: "watch 1 more week") Kalshi rebounds rungs a bench player (projected under 24 min)
                cleared in all of his last 10 games, asks 45-97%, no MINUTES DOWN, 5+ games. Found Oct 28-Nov 29 (+4.6 / +8.4
                pts); out of sample Dec 1-14: 64/70, +3.3 pts vs the middle (+6.2 then +2.0). One entry per rung, graded at
                the middle price + maker fee (posting a limit order). Decide on Best 5 around Dec 22.

Evidence-based stake (display only): believable edge = (wins - expected wins) / (n + 100) shrinks small samples toward
zero; stake 0 until it's above +0.5 pts, 0.1U up to +1.5 pts, 0.25U above that. Real staking needs the user's OK.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "data" / "lab.json"
SINCE = "2026-12-07"
STRATS = {
    "g5_open_st": ("Game Best 5 spreads & totals at the open", "Spread and total picks on the Best 5 lists when the site first made them"),
    "pv_open_kal": ("Best Value Kalshi props at the open", "Best Value player props priced on Kalshi when the site first made them"),
    "p5_open_over": ("Best 5 prop overs at the open", "Best 5 player-prop OVERS when the site first made them"),
    "reb10_bench": ("Bench rebounds rungs cleared 10/10", "Kalshi rebounds rungs a player under 24 projected minutes cleared in each of his last 10 games (graded at the middle price)"),
    "sheet": ("Matchup Sheet BACKED", "Sheet tab rows where our model and the player's season hit rate both beat the price by 4+/3+ points in a top/bottom-5 defense-vs-position spot (graded at the price shown)"),
    "meta": ("Combined model, edge 4+", "One model of every signal (price, projection, line moves, other books, Kalshi ladder); sides it rates 4+ points above the price"),
}
SHRINK = 100


def _load() -> dict:
    try:
        return json.loads(FILE.read_text())
    except Exception:  # noqa: BLE001
        return {"note": __doc__.strip().split("\n")[1], "since": SINCE, "entries": {}}


def _key(p: dict) -> str:
    return f"{p.get('market') or p.get('stat')}|{p.get('game_id')}|{p.get('player', '')}"


def _started(p: dict, now: datetime) -> bool:
    try:
        return now >= datetime.fromisoformat(str(p.get("tip_utc")).replace("Z", "+00:00"))
    except ValueError:
        return False


def candidates(preds: list[dict], tpreds: list[dict], meta_scores: dict | None) -> dict[str, dict]:
    """{strategy: {key: entry}} for picks that qualify right now (entry = the snapshot to grade at)."""
    out: dict[str, dict] = {k: {} for k in STRATS}
    for p in tpreds:
        sn = (p.get("snaps") or {}).get("open")
        if sn and p.get("market") in ("spread", "total") and any(t.endswith(":best5") for t in sn.get("best5") or []):
            out["g5_open_st"][_key(p)] = {k: sn.get(k) for k in ("pick", "line", "market_side", "break_even", "at")}
    for p in preds:
        sn = (p.get("snaps") or {}).get("open")
        if not sn:
            continue
        tags = sn.get("best5") or []
        e = {k: sn.get(k) for k in ("call", "line", "line_source", "break_even", "at")}
        if any(t.endswith(":value") for t in tags) and sn.get("line_source") == "kalshi":
            out["pv_open_kal"][_key(p)] = e
        elif any(t.endswith(":best5") for t in tags) and sn.get("call") == "OVER":
            out["p5_open_over"][_key(p)] = e
    for k, e in (meta_scores or {}).items():
        if e["edge"] > 0.04:
            out["meta"][k] = e
    return out


def _reb_bench(preds: list[dict], date: str, now: datetime) -> dict:
    import tipsters as T
    import siteladder as SL
    import dataio
    from datetime import date as _date
    D = _date.fromisoformat(date)
    logs = SL._logs(dataio.load_box())
    out = {}
    for r in preds:
        if r.get("stat") != "reb" or not r.get("kladder") or (r.get("proj_min") or 99) >= 24 or T.minutes_flag(r):
            continue
        lg = [x for x in logs.get(T._norm(r["player"]), []) if x["date"] < D][-10:]
        if len(lg) < 5:
            continue
        for rung, bid, ask in r["kladder"]:
            if bid is None or ask is None or not 0.45 <= ask <= 0.97:
                continue
            if all(x["reb"] >= rung for x in lg):
                mid = (bid + ask) / 2
                out[f"reb|{r.get('game_id')}|{r.get('player', '')}|{int(rung)}"] = {
                    "call": "OVER", "line": int(rung) - 0.5, "ask": ask, "mid": round(mid, 4),
                    "break_even": round(mid + 0.0175 * mid * (1 - mid), 4), "at": now.strftime("%Y-%m-%d %H:%M UTC")}
    return out


def record(date_preds: dict[str, tuple[list, list]], meta_scores: dict | None, now: datetime | None = None) -> int:
    """Store newly qualifying picks for slates whose games haven't started. Never overwrites an entry."""
    now = now or datetime.now(timezone.utc)
    st = _load()
    n = 0
    for date, (preds, tpreds) in date_preds.items():
        if date < SINCE:
            continue
        live_p = [p for p in preds if not _started(p, now) and p.get("status") != "graded"]
        live_t = [p for p in tpreds if not _started(p, now) and p.get("status") != "graded"]
        cand = candidates(live_p, live_t, (meta_scores or {}).get(date))
        try:  # Dec 22: rows the Matchup Sheet marked BACKED (written by pages.py, sheet.record_backed)
            sb = json.loads((FILE.parent / "sheet_backed.json").read_text()).get(date, {}) if (FILE.parent / "sheet_backed.json").exists() else {}
            live_keys = {_key(p) for p in live_p}
            cand["sheet"] = {k: e for k, e in sb.items() if "|".join(k.split("|")[:3]) in live_keys}
        except Exception as e:  # noqa: BLE001
            print(f"Lab sheet failed: {e}")
        try:
            cand["reb10_bench"] = _reb_bench(live_p, date, now)
        except Exception as e:  # noqa: BLE001
            print(f"Lab reb10_bench failed: {e}")
        day = st["entries"].setdefault(date, {})
        for s, rows in cand.items():
            bucket = day.setdefault(s, {})
            for k, e in rows.items():
                if k not in bucket:
                    bucket[k] = {**e, "rec_at": now.strftime("%Y-%m-%d %H:%M UTC")}
                    n += 1
    FILE.write_text(json.dumps(st, indent=1, sort_keys=True))
    return n


def summary(preds: list[dict], tpreds: list[dict]) -> list[dict]:
    """Forward record per strategy, graded at the recorded line/price."""
    import grade
    st = _load()
    idx = {(p["date"], _key(p)): p for p in list(preds) + list(tpreds)}
    out = []
    for s, (name, what) in STRATS.items():
        n = w = 0
        exp = units = 0.0
        pend = 0
        for date, day in st.get("entries", {}).items():
            for k, e in (day.get(s) or {}).items():
                p = idx.get((date, "|".join(k.split("|")[:3]) if s in ("reb10_bench", "sheet") else k))
                if not p or p.get("status") not in ("graded", "push"):
                    pend += 1
                    continue
                r = grade.snap_result(p, e)
                if r is None:
                    continue
                pr = float(e.get("break_even") or 0.5)
                n += 1
                w += bool(r)
                exp += pr
                units += (1 - pr) / pr if r else -1.0
        believe = (w - exp) / (n + SHRINK) if n else 0.0
        stake = 0.0 if believe <= 0.005 else (0.1 if believe <= 0.015 else 0.25)
        out.append({"key": s, "name": name, "what": what, "n": n, "w": w, "l": n - w, "pending": pend,
                    "hit": round(100 * w / n, 1) if n else None, "price": round(100 * exp / n, 1) if n else None,
                    "u": round(units, 2), "believe": round(100 * believe, 1), "stake": stake})
    return out
