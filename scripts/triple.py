"""3x slip (update 100, Nov 23 2026): the bankroll-builder, the single Kalshi combo most likely to cash at a 3x+ quote.

v2 (same day, the user's call: "most accurate, soft lines or regular, as long as it hits"): any Kalshi rung priced 50-97% can
be used. Each leg's real chance = Kalshi's price + how legs like it actually did vs their price over the past nights
(buckets: price band x model 5+ points above price x never missed the rung in his last 10 x the sweet-spot rule below;
shrunk n/(n+50)). Kalshi's combo quote shrinks with legs (11 legs: 7.8x product quoted 5.37x), modelled as 1 - 0.028/leg.
Replay Oct 28-Nov 22, every night graded with only the other nights' history: 11 of 21 cashed, +12.1U; the v1 rule pool
cashed 5 of 22. Soft legs alone (85%+) never reach a 3x quote: Kalshi prices them about right (90% legs hit ~90%).

v1 notes (still the "sweet-spot" bucket):

The user's ask: "at least 3x my money: the best possible slip that can achieve that."
Leg pool, every build until the slip's first leg tips (Kalshi rung legs only, one leg per player, max two per game,
game not started, player not listed out/doubtful/questionable, no MINUTES DOWN flag, 5+ games this season, Kalshi ask 50-88%):
  - 2+ threes when the projection is 1.5-2.5 and he made 2+ in 7 of his last 10
    (Oct 31-Nov 19 replay: 2+ threes priced 61% hit 64%; projection 1.5-2.5 +7..13%/bet; 7+/10 form +7.7%/bet;
     1+ threes LOSE -4.6%/bet and are never used);
  - 10+ points when the projection is 2-4 above the rung (75% vs 70% priced, +6.9%/bet; below 2 -15%, above 4 Kalshi
    already prices it at ~80% and it lost);
  - 4+ rebounds when the projection is 2-3 above (+4%; under 2 above, rebounds lost 10-16%/bet: the trap);
  - 2+/4+ assists when the projection is 1-3 above.
Choice: of every combo of 2-6 legs from the 22 best-edge legs whose estimated Kalshi quote is 3x+ (product of asks x 0.85,
because Kalshi quotes combos itself below the product), the one with the highest chance of cashing, using each leg's
chance = half model, half Kalshi price (shrunk: the model alone over-rates its legs).
Replay (rules were found on the same Oct 31-Nov 19 legs, so this flatters them): 9 of 16 nights cashed, +11.3U at
0.85 x product; out of sample Nov 20-22: 2 of 3 cashed. Small samples: tracked here and graded every night before
anyone should trust it.
"""
from __future__ import annotations

import itertools
import json
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from datetime import date as _date
from pathlib import Path

import tipsters as T

PATH = Path(__file__).resolve().parent.parent / "data" / "tipsters" / "triple.json"
TARGET = 3.0          # estimated Kalshi quote
ASK_LO, ASK_HI = 0.50, 0.97
MAX_LEGS, MAX_CAND, PER_GAME = 8, 24, 2
CAL_PATH = PATH.parent / "triple_cal.json"
BANDS = (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.93)


def haircut(k: int) -> float:
    """Kalshi's own combo quote vs the product of leg asks, by number of legs."""
    return max(0.65, 1 - 0.028 * k)


def _band(a: float) -> float:
    b = BANDS[0]
    for x in BANDS:
        if a >= x:
            b = x
    return b


def _key(ask, model_p, never_missed, sweet) -> str:
    return f"{_band(ask)}|{int(model_p - ask >= 0.05)}|{int(never_missed)}|{int(sweet)}"


RECENT_DAYS = 14
RECENT = {}   # bucket -> mean (hit - ask) over the last RECENT_DAYS days before the slate (update 112), set by calibrate()


def calibrate(box, before: str) -> dict:
    """{bucket: (hits - sum of asks) / (n + 50)} over every graded Kalshi rung leg before `before`. Cached per day.
    Also fills RECENT: each bucket's raw edge over the last 14 days only, so Best 5 can bench a pattern that has
    stopped beating the price (update 112)."""
    global RECENT
    try:
        c = json.loads(CAL_PATH.read_text())
        if c.get("before") == before and "recent" in c:
            RECENT = c["recent"]
            return c["adj"]
    except Exception:  # noqa: BLE001
        pass
    import glob
    import model
    import siteladder as SL
    logs = SL._logs(box)
    acc: dict = {}
    acc14: dict = {}
    cut14 = (_date.fromisoformat(before) - timedelta(days=RECENT_DAYS)).isoformat()
    for f in sorted(glob.glob(str(T.PRED_DIR / "*.json"))):
        d = Path(f).stem[:10]
        if d < "2026-10-28" or d >= before:
            continue
        D = _date.fromisoformat(d)
        try:
            rows = json.loads(Path(f).read_text())
        except Exception:  # noqa: BLE001
            continue
        for r in rows.values():
            st = r.get("stat")
            if st not in NAMES or not r.get("kladder") or r.get("actual") is None or r.get("projected") is None:
                continue
            if T.minutes_flag(r):
                continue
            lg = [x for x in logs.get(T._norm(r["player"]), []) if x["date"] < D][-10:]
            if len(lg) < 5:
                continue
            mu, var = r.get("blend_mean") or r.get("projected"), r.get("var")
            for rung, _b, ask in r["kladder"]:
                if not ask or not ASK_LO <= ask <= ASK_HI:
                    continue
                mp = model.prob_over(st, mu, var, rung - 0.5) if mu is not None and var else None
                if mp is None:
                    continue
                h10 = sum(x[st] >= rung for x in lg) / len(lg)
                k = _key(ask, mp, min(x[st] for x in lg) >= rung, bool(fits(st, rung, float(r["projected"]), h10)))
                a = acc.setdefault(k, [0, 0.0])
                a[0] += 1
                a[1] += (r["actual"] >= rung) - ask
                if d >= cut14:
                    b = acc14.setdefault(k, [0, 0.0])
                    b[0] += 1
                    b[1] += (r["actual"] >= rung) - ask
    adj = {k: round(v[1] / (v[0] + 50), 4) for k, v in acc.items()}
    RECENT = {k: round(v[1] / v[0], 4) for k, v in acc14.items() if v[0]}
    CAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    CAL_PATH.write_text(json.dumps({"before": before, "adj": adj, "n": {k: v[0] for k, v in acc.items()},
                                    "recent": RECENT, "recent_n": {k: v[0] for k, v in acc14.items()}}, indent=1, sort_keys=True))
    return adj
WIN = {"pts": (10, 2.0, 4.0), "reb": (4, 2.0, 3.0)}
NAMES = {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes"}


def _load() -> dict:
    try:
        return json.loads(PATH.read_text())
    except Exception:  # noqa: BLE001
        return {}


def _bad_status(inj) -> set:
    return {T._norm(p.get("player")) for p in (inj or {}).get("players") or []
            if str(p.get("class") or "").lower() in ("out", "doubtful", "questionable")
            or str(p.get("status") or "").lower() in ("out", "doubtful", "questionable")}


def fits(st: str, rung: int, proj: float, h10: float | None) -> str | None:
    """Which rule a rung leg fits (None = not in the pool)."""
    if st == "fg3m":
        return "2+ threes, projection 1.5-2.5, 7+/10" if rung == 2 and 1.5 <= proj < 2.5 and (h10 or 0) >= 0.7 else None
    if st == "ast":
        return "assists, projection 1-3 above" if rung in (2, 4) and 1.0 <= proj - rung < 3.0 else None
    if st in WIN:
        r, lo, hi = WIN[st]
        if rung == r and lo <= proj - rung < hi:
            return f"{NAMES[st]}, projection {lo:g}-{hi:g} above"
    return None


def candidates(date: str, box, now: datetime, inj=None) -> list[dict]:
    import model
    import siteladder as SL
    D = _date.fromisoformat(date)
    logs = SL._logs(box)
    bad = _bad_status(inj)
    adj = calibrate(box, date)
    try:
        rows = json.loads((T.PRED_DIR / f"{date}.json").read_text())
    except Exception:  # noqa: BLE001
        return []
    out = []
    for r in rows.values():
        st = r.get("stat")
        if st not in NAMES or not r.get("kladder") or r.get("projected") is None:
            continue
        if T._norm(r["player"]) in bad or T.minutes_flag(r):
            continue
        try:
            tip = datetime.fromisoformat(str(r.get("tip_utc")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if now >= tip:
            continue
        lg = [x for x in logs.get(T._norm(r["player"]), []) if x["date"] < D][-10:]
        if len(lg) < 5:
            continue
        proj = float(r["projected"])
        mu, var = r.get("blend_mean") or r.get("projected"), r.get("var")
        for rung, bid, ask in r["kladder"]:
            if not ask or not ASK_LO <= ask <= ASK_HI:
                continue
            mp = model.prob_over(st, mu, var, rung - 0.5) if mu is not None and var else None
            if mp is None:
                continue
            h10 = sum(x[st] >= rung for x in lg) / len(lg)
            never = min(x[st] for x in lg) >= rung
            why = fits(st, rung, proj, h10)
            bk = _key(ask, mp, never, bool(why))
            est = min(0.99, ask + adj.get(bk, 0.0))
            out.append({"player": r["player"], "team": r.get("team"), "opp": r.get("opp"), "stat": st, "rung": rung,
                        "line": rung - 0.5, "side": "over", "ask": round(ask, 2), "lim": limit(bid, ask), "p": round(T._kcost(ask), 4),
                        "model_p": round(mp, 3), "est": round(est, 4), "proj": round(proj, 1), "h10": round(h10, 2),
                        "never": never, "why": why, "bucket": bk, "recent": RECENT.get(bk), "game_id": r.get("game_id"), "tip": r.get("tip_utc"), "min_down": None})
    return out


def limit(bid, ask) -> float | None:
    """Where to post a Kalshi limit order (update 109): the middle of the bid/ask, rounded down to a cent but
    always above the bid. On 17,886 Kalshi rungs priced 50-95% (Oct 20-Nov 29) the hit rate (71.0%) sat at the
    middle (70.2%), below the ask (71.8%). With Kalshi's fees (taker 0.07*p*(1-p) when you buy at the ask; maker
    0.0175*p*(1-p) on sports when a resting order fills): buying at the ask -3.1% a bet, posting here +0.4%.
    The model's own over/under picks: -7.4% vs +0.1%. None when the spread is a cent or less (nothing to save)."""
    if not bid or not ask or ask - bid < 0.015:
        return None
    return round(max(bid + 0.01, math.floor((bid + ask) / 2 * 100 + 1e-9) / 100), 2)


def choose(legs: list[dict], target: float = TARGET) -> dict | None:
    legs = sorted(legs, key=lambda l: -(l["est"] - l["ask"]))[:MAX_CAND]
    best = None
    for k in range(2, MAX_LEGS + 1):
        for c in itertools.combinations(legs, k):
            if len({l["player"] for l in c}) < k or max(Counter(l["game_id"] for l in c).values()) > PER_GAME:
                continue
            payk = 1 / math.prod(l["ask"] for l in c)
            if payk * haircut(k) < target:
                continue
            ch = math.prod(l["est"] for l in c)
            if best is None or ch > best["chance"]:
                best = {"legs": sorted(c, key=lambda l: l["tip"] or ""), "chance": round(ch, 4),
                        "pays_k": round(payk, 2), "quote_est": round(payk * haircut(k), 2)}
        if best and k >= len(best["legs"]) + 2:   # two sizes past the best found: more legs only cost chance
            break
    return best


def sync(box, sl: dict, now: datetime | None = None, inj=None) -> None:
    now = now or datetime.now(timezone.utc)
    date = (sl or {}).get("date")
    if not date:
        return
    st = _load()
    cur = st.get(date)
    if cur and cur.get("locked"):
        return
    if cur and cur.get("legs"):
        tips = [datetime.fromisoformat(str(l["tip"]).replace("Z", "+00:00")) for l in cur["legs"] if l.get("tip")]
        if tips and now >= min(tips):
            cur["locked"] = True
            PATH.write_text(json.dumps(st, indent=1, sort_keys=True))
            return
    pick = choose(candidates(date, box, now, inj))
    if pick:
        st[date] = {**pick, "built": now.strftime("%Y-%m-%d %H:%M UTC"), "locked": False}
    else:
        st.pop(date, None)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(st, indent=1, sort_keys=True))


def summary(box, today: str | None) -> dict:
    """Tonight's slip and the record of locked nights (1U at the estimated Kalshi quote)."""
    ply, team = T._box_index(box)
    nights, n, w, u, ln, lw = [], 0, 0, 0.0, 0, 0
    for d, s in sorted(_load().items(), reverse=True):
        legs, res = [], []
        for l in s["legs"]:
            g, x, rr = T.grade_leg(l, d, ply, team)
            legs.append({**l, "res": g, "actual": x, "cut": T.cut_short(d, l, rr) if g in ("hit", "miss") else None})
            res.append(g)
        if today and d < today:   # a finished night: a leg with no result is a player who didn't play -> void
            res = ["void" if r is None else r for r in res]
            legs = [{**l, "res": l["res"] or "void"} for l in legs]
        status = "open" if any(r is None for r in res) else "graded"
        hit = status == "graded" and "miss" not in res and "hit" in res
        nights.append({"date": d, **s, "legs": legs, "status": status, "hit": hit})
        if status == "graded" and s.get("locked"):
            n += 1
            w += hit
            u += (s["quote_est"] - 1) if hit else -1
            ln += sum(r in ("hit", "miss") for r in res)
            lw += sum(r == "hit" for r in res)
    return {"nights": nights, "tonight": next((x for x in nights if x["date"] == today), None),
            "last": next((x for x in nights if x["date"] != today and x["status"] == "graded"), None),
            "rec": {"n": n, "w": w, "u": round(u, 2), "legs_n": ln, "legs_w": lw}, "target": TARGET}
