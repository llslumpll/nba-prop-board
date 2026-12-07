"""
Opening-line lists (update 118, Dec 7 2026). The History tab's "When to bet" table showed the Best 5 / Best Value
lists do best at the line the site FIRST made the pick at (the "open" snapshot), and that when those lines move they
move our way 83.9% of the time. This module tracks the opening-line versions as their own kinds of pick so they earn
PROVEN / PROMISING / AVOID like everything else on "What's beating the price", and feeds the Discord alert that posts
them as soon as they appear (the value is at the open, before the line moves).

Kinds (one row per pick, graded at the OPEN snapshot's line and price):
  open_g5  Game Best 5 at the open     (spread / total / moneyline picks tagged *:best5 when first made)
  open_pv  Best Value props at the open (player props tagged *:value when first made)
  open_p5  Best 5 props at the open     (player props tagged *:best5 when first made)

Season so far (Oct 20 - Dec 6, at 1U per pick; split at Nov 17):
  open_g5  617 graded, 61.8% vs 60.0% needed, +21.6U (spreads +9.9U, totals +11.0U, ML +0.7U); -1.9U / +23.5U
  open_pv  698 graded, 56.9% vs 56.1%, +7.5U (Kalshi +13.1U on 209); +6.3U / +1.3U (only 45 since Nov 17)
  open_p5  1,735 graded (props on both lists count as Best Value), 58.7% vs 61.8%, -83.6U (AVOID); +8.8U since Nov 17
           (Kalshi lines near -200 eat the edge)
The forward test starts Dec 7 (SINCE in provenpicks). Tracking only: no stakes and no pick-rule changes before ~Dec 21.
"""

from __future__ import annotations

KINDS = {
    "open_g5": ("Game Best 5 at the open", "Spread, total and moneyline picks on the Best 5 lists when the site first made them, graded at that first line and price"),
    "open_pv": ("Best Value props at the open", "Player props on the Best Value lists when the site first made them, graded at that first line and price"),
    "open_p5": ("Best 5 props at the open", "Player props on the Best 5 lists when the site first made them, graded at that first line and price"),
}
STAT = {"pts": "PTS", "reb": "REB", "ast": "AST", "fg3m": "3PM", "pra": "PRA", "pr": "P+R", "pa": "P+A", "ra": "R+A"}
SRC = {"prizepicks": "PrizePicks", "kalshi": "Kalshi", "fanduel": "FanDuel"}


def _kind(p: dict, sn: dict) -> str | None:
    tags = sn.get("best5") or []
    if "market" in p:
        return "open_g5" if any(t.endswith(":best5") for t in tags) else None
    if any(t.endswith(":value") for t in tags):
        return "open_pv"
    if any(t.endswith(":best5") for t in tags):
        return "open_p5"
    return None


def _am(p: float | None) -> str:
    if not p or not 0 < p < 1:
        return ""
    return f"-{round(100 * p / (1 - p))}" if p >= 0.5 else f"+{round(100 * (1 - p) / p)}"


def what(p: dict, sn: dict) -> str:
    if "market" in p:
        lab = sn.get("pick_label")
        if not lab:
            if p["market"] == "total":
                lab = f"{p['away']}@{p['home']} {(sn.get('pick') or '').lower()} {sn.get('line')}"
            elif p["market"] == "spread":
                ln = sn.get("line")
                home = sn.get("pick") == p.get("home")
                pt = (ln if home else -ln) if ln is not None else None
                lab = f"{sn.get('pick')} {pt:+g}" if pt is not None else str(sn.get("pick"))
            else:
                lab = f"{sn.get('pick')} ML"
        return f"{lab} ({p['away']} @ {p['home']})"
    return f"{p['player']} {(sn.get('call') or '').lower()} {sn.get('line'):g} {STAT.get(p['stat'], p['stat'])}"


def rows(preds: list[dict], tpreds: list[dict]) -> list[dict]:
    """Every pick that was on a Best 5 / Best Value list when first made: kind, date, open line/price, result."""
    import grade
    out = []
    for p in list(tpreds) + list(preds):
        sn = (p.get("snaps") or {}).get("open")
        if not sn:
            continue
        k = _kind(p, sn)
        if not k:
            continue
        price = sn.get("break_even")
        if not price:
            continue
        res = None
        if p.get("status") == "graded":
            r = grade.snap_result(p, sn)
            res = None if r is None else bool(r)
        src = "FanDuel" if "market" in p else SRC.get(sn.get("line_source"), sn.get("line_source") or "")
        now_line = p.get("line")
        moved = None
        if now_line is not None and sn.get("line") is not None and now_line != sn.get("line"):
            moved = now_line
        out.append({"kind": k, "date": p["date"], "hit": res, "p": float(price), "what": what(p, sn),
                    "src": src, "odds": sn.get("price_str") or _am(price), "at": sn.get("at"),
                    "status": p.get("status"), "tip": p.get("tip_utc"), "game": p.get("game_id"),
                    "market": p.get("market"), "moved": moved, "chance": sn.get("chance"),
                    "key": f"{p['date']}|{p.get('market') or p.get('stat')}|{p.get('game_id')}|{p.get('player', '')}"})
    return out
