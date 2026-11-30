"""
Live vs replay scorecard (update 108): the site's own picks (Best 5 on Kalshi, Role-change assists, Site ladders vs
Next Level Bets, 3x slip) each launched on a replay record. This puts every one's live record next to its replay
and next to what its prices expected, so it's clear which ones are holding up.

  * Straights (Best 5, Role-change): live W-L, hit % vs the average Kalshi ask (what the price expected), units.
  * NLB-style ladders: base-rung hit %, ladders cashed (base + next rung), units.
  * 3x slip: slips cashed vs the slips' own estimated chance, units at 1U.

Verdict (the user's rule: keep what performs; change only with proof):
  * EARLY until the sample is big enough (50 legs for straights, 30 nights for ladders / the 3x slip),
    unless results are already far below the prices (z < -2 vs what the prices expected): BEHIND.
  * With enough sample: HOLDING UP (units >= 0 and hits at or above the price), BEHIND (units < 0 and hits
    below the price), otherwise MIXED.
"""

from __future__ import annotations

import math

MIN_LEGS = 50
MIN_NIGHTS = 30

REPLAY = {   # from each module's docstring / launch notes (claude/nba-site-status.md)
    "bestk": {"w": 97, "n": 110, "u": 17.1, "txt": "97-13 (88%) · +17.1U"},
    "role": {"w": 53, "n": 82, "u": 10.5, "txt": "53-29 (65%) · +10.5U"},
    "nlblad": {"txt": "base 22/24 (92%) · cashed 17/24 (71%) · +2.5U (base 85-95%)"},
    "triple": {"txt": "cashed 11/21 (52%) · +12.1U"},
}


def _z(w: int, ps: list[float]) -> float | None:
    """How far the hits are from what the prices expected, in standard deviations."""
    var = sum(p * (1 - p) for p in ps)
    return (w - sum(ps)) / math.sqrt(var) if var > 0 else None


def _verdict(n: int, need: int, u: float, w: int, ps: list[float]) -> tuple[str, str]:
    z = _z(w, ps) if ps else None
    if n < need:
        if z is not None and z < -2:
            return "BEHIND", "bad"
        return "EARLY", "early"
    exp = sum(ps)
    if u >= 0 and w >= exp:
        return "HOLDING UP", "good"
    if u < 0 and w < exp:
        return "BEHIND", "bad"
    return "MIXED", "early"


def _straights(key: str, name: str, s: dict | None, anchor: str) -> dict | None:
    if not s:
        return None
    legs = [l for nt in s.get("nights", []) for l in nt.get("legs", []) if l.get("res") in ("hit", "miss") and l.get("ask")]
    n, w = len(legs), sum(l["res"] == "hit" for l in legs)
    ps = [l["ask"] for l in legs]
    u = round(s.get("rec", {}).get("u", 0.0), 2)
    v, cls = _verdict(n, MIN_LEGS, u, w, ps)
    return {"key": key, "name": name, "anchor": anchor, "unit": "legs", "n": n, "need": MIN_LEGS, "verdict": v, "cls": cls,
            "live": f"{w}-{n - w}" + (f" ({round(100 * w / n)}%)" if n else ""),
            "price": round(100 * sum(ps) / n) if n else None, "exp": round(sum(ps), 1), "u": u,
            "replay": REPLAY[key]["txt"]}


def _ladders(s: dict | None) -> dict | None:
    if not s or not s.get("site"):
        return None
    site = s["site"]
    lads = [lad for nt in s.get("nights", []) if nt.get("status") == "graded" for lad in nt.get("ladders", [])]
    base = [lad["tiers"][0] for lad in lads if lad.get("tiers") and lad["tiers"][0].get("res") in ("hit", "miss")]
    n, w = len(base), sum(t["res"] == "hit" for t in base)
    ps = [t["ask"] for t in base if t.get("ask")]
    u = round(site.get("u", 0.0), 2)
    v, cls = _verdict(n, MIN_NIGHTS, u, w, ps)
    return {"key": "nlblad", "name": "Site ladders vs Next Level", "anchor": "nlbladder", "unit": "ladders", "n": n,
            "need": MIN_NIGHTS, "verdict": v, "cls": cls,
            "live": f"base {w}/{n}" + (f" ({round(100 * w / n)}%)" if n else "") + f" · cashed {site.get('full', 0)}/{n}",
            "price": round(100 * sum(ps) / len(ps)) if ps else None, "exp": round(sum(ps), 1), "u": u,
            "replay": REPLAY["nlblad"]["txt"], "target": "base hits most nights (85-95% priced) · cash more often than not"}


def _triple(s: dict | None) -> dict | None:
    if not s:
        return None
    done = [nt for nt in s.get("nights", []) if nt.get("status") == "graded" and nt.get("hit") is not None]
    n, w = len(done), sum(bool(nt["hit"]) for nt in done)
    ps = [nt["chance"] for nt in done if nt.get("chance")]
    u = round(s.get("rec", {}).get("u", 0.0), 2)
    v, cls = _verdict(n, MIN_NIGHTS, u, w, ps)
    return {"key": "triple", "name": "3x slip", "anchor": "triple", "unit": "slips", "n": n, "need": MIN_NIGHTS,
            "verdict": v, "cls": cls, "live": f"cashed {w}/{n}" + (f" ({round(100 * w / n)}%)" if n else ""),
            "price": round(100 * sum(ps) / len(ps)) if ps else None, "exp": round(sum(ps), 1), "u": u,
            "replay": REPLAY["triple"]["txt"], "price_word": "its own chance"}


def build(tp: dict) -> dict:
    rows = [r for r in (_straights("bestk", "Best 5 on Kalshi", tp.get("bestk"), "site-picks"),
                        _straights("role", "Role-change assists", tp.get("role"), "role"),
                        _ladders(tp.get("nlblad")),
                        _triple(tp.get("triple"))) if r]
    return {"rows": rows, "u": round(sum(r["u"] for r in rows), 2)}
