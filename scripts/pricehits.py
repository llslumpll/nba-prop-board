"""
"At this price, how often does it actually hit?" (update 115, Dec 5 2026)

Like a sportsbook's "the odds say 61%, teams at these odds actually win 65%" box. Built every run from the
site's own graded history this season:

- Moneylines: every finished game in data/team_predictions/<date>.json (market "moneyline"), both teams, at the
  market's no-vig chance at close ("market_side" for the picked team, 1 - that for the other) -> did that team win.
- Player props: every graded row in data/predictions/<date>.json, per stat:
  * the main line ("mkt"[line_source] = [line, break-even over, break-even under]) -> both sides, pushes dropped;
  * every Kalshi rung ("kladder" [rung, bid, ask]): over at the ask (N+ cleared?), under at 1 - bid.
  So a price is the cost of that side including the book's vig / Kalshi's spread (what you pay).

lookup(kind, stat, price): all history within +/- WIN of the price (widened until there are MIN_N), the hit rate,
n and a 95% Wilson range. The template shows it next to the price ("-154 = 61% · HITS 65%").
"""

from __future__ import annotations

import bisect
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"
WIN = {"ml": 0.05, "prop": 0.02}
MIN_N = {"ml": 60, "prop": 80}
MAX_WIN = 0.08

_cache: dict | None = None


def _pts_props(today: str | None) -> dict:
    out: dict[str, list] = {}
    for f in sorted((ROOT / "predictions").glob("*.json")):
        if today and f.stem >= today:
            continue
        try:
            rows = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        for r in rows.values():
            a, st = r.get("actual"), r.get("stat")
            if a is None or not st:
                continue
            pts = out.setdefault(st, [])
            mk = r.get("mkt") or {}
            src = r.get("line_source")
            if src == "prizepicks" or src not in mk:      # PrizePicks has no real price (flat FLEX break-even)
                src = next((k for k in mk if k != "prizepicks"), None)
            m = mk.get(src) if src else None
            if m and len(m) >= 3 and m[0] is not None:
                ln, bo, bu = m[0], m[1], m[2]
                if not (float(ln).is_integer() and a == ln):
                    if bo:
                        pts.append((float(bo), a > ln))
                    if bu:
                        pts.append((float(bu), a < ln))
            for rung, bid, ask in r.get("kladder") or []:
                if ask:
                    pts.append((float(ask), a >= rung))
                if bid:
                    pts.append((1.0 - float(bid), a < rung))
    return {k: sorted(v) for k, v in out.items()}


def _pts_ml(today: str | None) -> list:
    pts = []
    for f in sorted((ROOT / "team_predictions").glob("*.json")):
        if today and f.stem >= today:
            continue
        try:
            rows = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        for r in rows.values():
            if r.get("market") != "moneyline" or r.get("hit") is None or r.get("market_side") is None:
                continue
            p = float(r["market_side"])
            pts.append((p, bool(r["hit"])))
            pts.append((1.0 - p, not r["hit"]))
    return sorted(pts)


def load(today: str | None = None) -> dict:
    global _cache
    if _cache is None or _cache.get("today") != today:
        _cache = {"today": today, "ml": _pts_ml(today), "prop": _pts_props(today)}
    return _cache


def _wilson(w: int, n: int) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    z, p = 1.96, w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def lookup(kind: str, stat: str | None, price) -> dict | None:
    """Hit rate of history priced near `price` (0-1). kind 'ml' or 'prop' (stat required)."""
    if price is None or _cache is None:
        return None
    try:
        price = float(price)
    except (TypeError, ValueError):
        return None
    if price > 1.0:          # given as a percent
        price /= 100.0
    if not 0.02 <= price <= 0.98:
        return None
    pts = _cache["ml"] if kind == "ml" else _cache["prop"].get(stat or "")
    if not pts:
        return None
    keys = [p for p, _ in pts]
    win = WIN[kind]
    while True:
        lo, hi = bisect.bisect_left(keys, price - win), bisect.bisect_right(keys, price + win)
        n = hi - lo
        if n >= MIN_N[kind] or win >= MAX_WIN:
            break
        win += 0.01
    if n < 15:
        return None
    w = sum(1 for _, h in pts[lo:hi] if h)
    exp = sum(keys[lo:hi]) / n
    a, b = _wilson(w, n)
    return {"rate": round(100 * w / n), "n": n, "exp": round(100 * exp), "lo": round(100 * a), "hi": round(100 * b),
            "win": round(100 * win), "edge": round(100 * (w / n - exp), 1),
            "sig": "good" if a > exp else "bad" if b < exp else "even"}
