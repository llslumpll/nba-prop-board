"""
PROP EDGE v2 (Dec 7 2026): a separate, simpler section of the site at /v2/.

What it does each night
  * Legs: for every player prop the site has priced on Kalshi, each Kalshi rung (YES = player gets N+) is a possible
    leg. A rung is used only when the site's own projection gives it at least GAP_MIN more chance than Kalshi's
    price (mid of bid/ask). Backtest Oct 31 - Dec 6 (46.9k rungs, pre-tip snapshots): rungs priced 70-95% with the
    projection 5+ pts above the price hit 88.6% / 86.5% (1st / 2nd half) against a cost of 85.3% / 84.5% at the ask;
    rungs with no gap lose about 1-2% at the ask. The market is close to right; the gap is the only edge we use.
    Rungs above the player's main line ("plus-money" side) need a bigger gap (GAP_UP).
  * Game legs: spreads / totals on the opening-line Game Best 5 list (the site's best record, +21.6U at the open),
    Kalshi-priced only, still pending.
  * Dry run Oct 31 - Dec 6 (32 nights): builder cashed 23 (22.0 expected). As one combo with 60% of the bankroll it went
    $20 -> $0.91 (safe plan $20 -> $6.72); legs hit 110/119 (92.4% vs 90.3% priced); the same legs as limit-order singles went $20 -> $29.50. The user chose the combo
    (Dec 7, 2:20 AM CT): it is tracked honestly as asked, with the safe plan beside it.
  * Slips: one BANKROLL BUILDER (the safest qualifying rungs, one per game, until it pays about 1.4x+), then 0-2
    parlays when enough good legs are left (a ~3x parlay, and a long shot when there are 5+ legs).
  * Two stages: EARLY slips lock at the first build after 9 AM CT; FINAL slips rebuild every build and lock 40 minutes
    before the first tip (after lineups). The record and bankroll use the FINAL slips.
  * Bankroll: a $20 paper bankroll from Dec 7 2026, tracked twice: "your plan" (builder 60%, parlays 40%) and
    "safe plan" (builder 25%, each parlay 5%).
  * Journal: the morning after, every game gets a short write-up (score, blowout, who stepped up, minutes vs
    projection for our legs, why each leg hit or missed). Situations are tallied as "lessons on trial"; a lesson
    changes no pick until it has held up on enough new legs (LESSON_N, both halves).

Display shows chances (what Kalshi's price implies), never cent prices.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "data" / "v2"
NIGHTS = DIR / "nights"
JOURNAL = DIR / "journal"
START = "2026-12-07"
BANK0 = 20.0
CT = ZoneInfo("America/Chicago")
EARLY_HOUR_CT = 9
FINAL_LOCK_MIN = 40

STATS = {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes"}
GAP_MIN = 0.04          # projection must beat Kalshi's price by this much
GAP_UP = 0.08           # ... and by this much on rungs above the player's main line
PROVEN_GAP = -0.02      # legs backed by v1's PROVEN / PROMISING picks only need the projection not clearly against them
BUILDER_MIN = 0.80      # builder legs: Kalshi says 80%+
BUILDER_TARGET = 0.70   # stop adding builder legs once the slip costs <= 70% (pays ~1.43x+)
BUILDER_MAX = 4
BUILDER_GAP = 0.05
PARLAY_MIN = 0.70      # legs priced under 70% lost even at the mid in the backtest
PLAN = {"yours": {"builder": 0.60, "parlay": [0.25, 0.15]}, "safe": {"builder": 0.25, "parlay": [0.05, 0.05]}}
LEVELS = [20, 50, 100, 250, 500, 1000, 2500, 5000, 10000]
LESSON_N = 40


# ------------------------------------------------------------------ helpers
def _load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return default


def _save(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(obj, indent=1, sort_keys=True, default=str)
    if not p.exists() or p.read_text() != txt:
        p.write_text(txt)


def _dt(s) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace(" UTC", "+00:00").replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:  # noqa: BLE001
        return None


def fee(p: float) -> float:
    return 0.07 * p * (1 - p)


def p_atleast(mean: float, var: float, r: int) -> float:
    """P(X >= r) for a count stat with this mean and variance (negative binomial; Poisson if var <= mean)."""
    m = max(mean, 0.05)
    if r <= 0:
        return 1.0
    if not var or var <= m * 1.01:
        cdf = sum(math.exp(-m + k * math.log(m) - math.lgamma(k + 1)) for k in range(r))
        return max(0.0, min(1.0, 1 - cdf))
    p = m / var
    n = m * p / (1 - p)
    cdf = 0.0
    for k in range(r):
        cdf += math.exp(math.lgamma(k + n) - math.lgamma(n) - math.lgamma(k + 1) + n * math.log(p) + k * math.log(1 - p))
    return max(0.0, min(1.0, 1 - cdf))


def level(b: float) -> tuple[int, int, int]:
    """(level number, floor, next goal)"""
    i = 0
    while i + 1 < len(LEVELS) and b >= LEVELS[i + 1]:
        i += 1
    return i + 1, LEVELS[i], LEVELS[min(i + 1, len(LEVELS) - 1)]


def money(x: float) -> str:
    return f"${x:,.2f}"


# ------------------------------------------------------------------ legs
def _norm(x: str) -> str:
    import re
    import unicodedata
    x = unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", x.lower().replace(" jr", "").replace(" iii", "").replace(" ii", ""))


def proven_map(pv: dict | None) -> tuple[dict, dict]:
    """v1's 'Proven picks tonight', PROVEN kinds only (was PROVEN + PROMISING until Dec 15). Returns
    ({(player, stat): row} for player overs, {game_id: row} for 75%+ moneyline favorites)."""
    props, mls = {}, {}
    for t in (pv or {}).get("tonight") or []:
        if t.get("status") != "PROVEN":   # Dec 15 (user): PROVEN only; 75%+ ML favorites (then PROMISING) lost 2 of 2 builder legs
            continue
        if t.get("kind") == "fav75" and t.get("team") and t.get("game"):
            mls[t["game"]] = t
        elif t.get("player") and t.get("stat") and t.get("side", "over") == "over" and t.get("line") is not None:
            k = (_norm(t["player"]), t["stat"])
            if k not in props or (t["status"], -(t.get("p") or 0)) < (props[k]["status"], -(props[k].get("p") or 0)):
                props[k] = t
    return props, mls


def prop_legs(preds: dict, now: datetime, tpreds: dict | None = None, proven: dict | None = None) -> list[dict]:
    out = []
    spread = {}   # game_id -> market margin (absolute), stored with each leg so pre-game situations can be tested
    for t in (tpreds or {}).values():
        if t.get("market_margin") is not None:
            spread[t["game_id"]] = abs(t["market_margin"])
    for k, p in preds.items():
        if p.get("stat") not in STATS or p.get("status") != "pending" or p.get("skip"):
            continue
        tip = _dt(p.get("tip_utc"))
        if not tip or tip <= now or not p.get("kladder"):
            continue
        mean = p.get("blend_mean") or p.get("projected")
        if mean is None:
            continue
        var = p.get("var") or mean
        line = p.get("line")
        for r, bid, ask in p["kladder"]:
            if bid is None or ask is None or ask <= 0 or ask >= 1:
                continue
            mid = (bid + ask) / 2
            if mid < PARLAY_MIN or mid > 0.96:
                continue
            pm = p_atleast(mean, var, int(r))
            gap = pm - mid
            above = line is not None and r > line + 0.5
            pr = (proven or {}).get((_norm(p["player"]), p["stat"]))
            backed = bool(pr) and r <= float(pr["line"]) + 0.5   # same pick or a safer rung than the proven one
            if backed:
                if gap < PROVEN_GAP:
                    continue
            elif gap < (GAP_UP if above else GAP_MIN):
                continue
            out.append({"kind": "prop", "key": f"{p['player']}|{p['stat']}|{p['game_id']}", "rung": int(r),
                        "player": p["player"], "team": p.get("team"), "opp": p.get("opp"), "game_id": p["game_id"],
                        "tip": tip.isoformat(), "stat": p["stat"], "what": f"{int(r)}+ {STATS[p['stat']]}",
                        "chance": round(mid, 4), "model": round(pm, 4), "gap": round(gap, 4),
                        "cost": round(ask + fee(ask), 4), "proj": round(mean, 1), "proj_min": p.get("proj_min"),
                        "line": line, "above": above and not backed,
                        "proven": (f"{pr['kind_name']} ({pr['status'].lower()})" + (f" · {pr['src']}" if pr.get("src") else "")) if backed else None,
                        "ctx": {"home": p.get("home"), "n_out": len(p.get("out_ctx") or []),
                                "spread": spread.get(p["game_id"]), "role_gap": p.get("role_gap")}})
    return out


def game_legs(tpreds: dict, now: datetime, mls: dict | None = None) -> list[dict]:
    out = []
    for gid, f in (mls or {}).items():
        k = f"{gid}|moneyline"
        t = tpreds.get(k)
        tip = _dt((t or {}).get("tip_utc"))
        if not t or t.get("pick") != f["team"] or t.get("status") != "pending" or not tip or tip <= now:
            continue   # graded through the site's own moneyline pick, so it must be the same team
        out.append({"kind": "game", "key": k, "player": f"{f['team']} to win", "team": t.get("home"), "opp": t.get("away"),
                    "game_id": gid, "tip": tip.isoformat(), "stat": "moneyline", "what": f"{t.get('away')} @ {t.get('home')} · moneyline",
                    "chance": round(f["p"], 4), "model": round(t.get("chance") or f["p"], 4), "gap": 0.0,
                    "cost": round(f["p"], 4), "proven": f"{f['kind_name']} ({f['status'].lower()})"})
    for k, t in tpreds.items():
        if t.get("market") not in ("spread", "total") or t.get("status") != "pending" or t.get("skip"):
            continue
        sn = (t.get("snaps") or {}).get("open") or {}
        if not any(str(x).endswith(":best5") for x in (sn.get("best5") or [])):
            continue
        if (t.get("source") or sn.get("source")) != "kalshi":
            continue
        tip = _dt(t.get("tip_utc"))
        side = t.get("market_side") or t.get("break_even")
        if not tip or tip <= now or not side or not t.get("break_even"):
            continue
        if t.get("pick_label") != sn.get("pick_label"):   # the pick flipped since the open: not the tested pick
            continue
        out.append({"kind": "game", "key": k, "player": t.get("pick_label"), "team": t.get("home"), "opp": t.get("away"),
                    "game_id": t["game_id"], "tip": tip.isoformat(), "stat": t["market"],
                    "what": f"{t.get('away')} @ {t.get('home')} · {t['market']}", "chance": round(side, 4),
                    "model": round(t.get("chance") or side, 4), "gap": round((t.get("chance") or side) - side, 4),
                    "cost": round(t["break_even"], 4)})
    return out


def _slip(name: str, legs: list[dict]) -> dict:
    cost = math.prod(l["cost"] for l in legs)
    ch = math.prod(l["chance"] for l in legs)
    return {"name": name, "legs": legs, "pays": round(1 / cost, 2), "chance": round(ch, 4)}


def build_slips(props: list[dict], games: list[dict]) -> list[dict]:
    slips = []
    used_players, used_keys = set(), set()
    # builder: safest qualifying rung per player, one per game
    best = {}
    for l in props + [g for g in games if g.get("proven")]:
        if l["chance"] < BUILDER_MIN or l.get("above"):
            continue
        # Dec 21 rules review: singles went 7-1 but lost money (one ~90% miss erased the wins), so the builder now
        # takes only legs a PROVEN v1 pick backs AND with a 5+ point edge over the middle price; no leg = no bet.
        if not l.get("proven") or l["gap"] < BUILDER_GAP:
            continue
        b = best.get(l["key"])
        if b is None or (bool(l.get("proven")), l["chance"], l["gap"]) > (bool(b.get("proven")), b["chance"], b["gap"]):
            best[l["key"]] = l
    # v1's proven picks first (user, Dec 7: "they should be having more priority"), then highest chance
    pool = sorted(best.values(), key=lambda l: (not l.get("proven"), -l["chance"], -l["gap"]))
    legs, games_used = [], set()
    for l in pool:
        if l["game_id"] in games_used:
            continue
        legs.append(l)
        games_used.add(l["game_id"])
        if len(legs) >= BUILDER_MAX:
            break
    if legs:
        # Dec 15 (user): the builder is now SINGLES bet with limit orders at the middle price, not one combo.
        # Replay Oct 31-Dec 14 (37 nights): every combo version lost ($20 -> $0.92 at 60%); the same legs as singles at
        # the middle with 60% of the bankroll split across them went $20 -> $31.94 (lowest $15.20).
        for l in legs:
            l["limit"] = round(l["chance"], 2)
            l["lcost"] = round(l["chance"] + 0.0175 * l["chance"] * (1 - l["chance"]), 4)
        sl = _slip("builder", legs)
        sl["mode"] = "singles"
        slips.append(sl)
        used_players |= {l["player"] for l in legs}
        used_keys |= {l["key"] for l in legs}
    # parlays: best value legs left (one rung per player, one leg per game per slip)
    rest = {}
    for l in props + games:
        if l["player"] in used_players or l["key"] in used_keys:
            continue
        b = rest.get(l["key"])
        sc = (bool(l.get("proven")), l["gap"] * l["chance"])
        if b is None or sc > (bool(b.get("proven")), b["gap"] * b["chance"]):
            rest[l["key"]] = l
    pool = sorted(rest.values(), key=lambda l: (not l.get("proven"), -(l["gap"] + 0.25 * l["chance"])))

    def pick(n_max, target_cost, taken):
        legs, gs = [], set()
        for l in pool:
            if l["key"] in taken or l["game_id"] in gs:
                continue
            legs.append(l)
            gs.add(l["game_id"])
            if math.prod(x["cost"] for x in legs) <= target_cost or len(legs) >= n_max:
                break
        return legs

    p1 = pick(4, 1 / 2.8, set())
    if len(p1) >= 3 and 1 / math.prod(x["cost"] for x in p1) >= 2.2:
        slips.append(_slip("parlay", p1))
        taken = {l["key"] for l in p1}
        p2 = pick(6, 1 / 7.0, taken)
        if len(p2) >= 5 and 1 / math.prod(x["cost"] for x in p2) >= 5:
            slips.append(_slip("longshot", p2))
    return slips


def stakes(slips: list[dict], bank: dict) -> None:
    for plan in ("yours", "safe"):
        b = bank[plan]
        pi = 0
        for s in slips:
            if s["name"] == "builder":
                frac = PLAN[plan]["builder"]
            else:
                frac = PLAN[plan]["parlay"][min(pi, 1)]
                pi += 1
            amt = max(1.0, math.floor(b * frac)) if b >= 1 else 0.0
            s.setdefault("stake", {})[plan] = amt
            if s.get("mode") == "singles":
                per = round(amt / len(s["legs"]), 2)
                s.setdefault("per", {})[plan] = per
                s.setdefault("returns", {})[plan] = round(sum(per / l["lcost"] for l in s["legs"]), 2)
            else:
                s.setdefault("returns", {})[plan] = round(amt * s["pays"], 2)


# ------------------------------------------------------------------ nightly state
def _night_path(date: str) -> Path:
    return NIGHTS / f"{date}.json"


def first_tip(preds: dict, tpreds: dict) -> datetime | None:
    tips = [_dt(p.get("tip_utc")) for p in list(preds.values()) + list(tpreds.values())]
    tips = [t for t in tips if t]
    return min(tips) if tips else None


def sync(date: str, preds: dict, tpreds: dict, now: datetime, pv: dict | None = None) -> dict:
    """Build / lock tonight's slips (early + final)."""
    n = _load(_night_path(date), {"date": date})
    ft = first_tip(preds, tpreds)
    if ft:
        n["first_tip"] = ft.isoformat()
    if date < START or not ft:
        return n
    bank = bankroll()["now"]
    pmap, mls = proven_map(pv)
    _inj = _load(ROOT / "data" / "injuries.json", {})
    outs = {_norm(r.get("player")) for r in _inj.get("players") or [] if r.get("class") == "out"}

    def legs_now():
        return [l for l in prop_legs(preds, now, tpreds, pmap) if _norm(l["player"]) not in outs]
    now_ct = now.astimezone(CT)
    pre_tip = now < ft
    if not n.get("early") and pre_tip and (now_ct.hour >= EARLY_HOUR_CT or now_ct.date().isoformat() > date):
        slips = build_slips(legs_now(), game_legs(tpreds, now, mls))
        stakes(slips, bank)
        n["early"] = {"at": now.isoformat(), "slips": slips}
    if not n.get("final_locked"):
        if pre_tip:
            slips = build_slips(legs_now(), game_legs(tpreds, now, mls))
            stakes(slips, bank)
            n["final"] = {"at": now.isoformat(), "slips": slips}
            if now >= ft - timedelta(minutes=FINAL_LOCK_MIN):
                n["final_locked"] = True
        elif n.get("final"):
            n["final_locked"] = True   # missed the lock window: keep the last pre-tip version
    _save(_night_path(date), n)
    return n


# ------------------------------------------------------------------ grading
def _grade_leg(l: dict, preds: dict, tpreds: dict) -> str | None:
    if l["kind"] == "prop":
        p = preds.get(l["key"])
        if not p:
            return None
        if p.get("status") == "pending":
            return None
        a = p.get("actual")
        if a is None:
            return "void"
        l["actual"] = a
        return "hit" if a >= l["rung"] else "miss"
    t = tpreds.get(l["key"])
    if not t or t.get("status") == "pending":
        return None
    h = t.get("hit")
    return "void" if h is None else ("hit" if h else "miss")


def grade(date: str, preds: dict, tpreds: dict) -> dict:
    n = _load(_night_path(date), None)
    if not n or not n.get("final"):
        return n or {}
    if n.get("graded"):
        if not (n.get("journal") or {}).get("games") and date >= _days_ago(3):
            grade_journal_only(n, date, preds, tpreds)
        return n
    if not n.get("final_locked"):
        return n
    done = True
    for s in n["final"]["slips"]:
        res = []
        for l in s["legs"]:
            g = _grade_leg(l, preds, tpreds)
            if g is None and date < _days_ago(2):
                g = "void"   # postponed / never graded: drop the leg like a book would
            l["result"] = g
            res.append(g)
        if s.get("mode") == "singles":
            if any(r is None for r in res):
                s["result"] = None
                done = False
                continue
            for plan in ("yours", "safe"):
                per = s.get("per", {}).get(plan, 0)
                s.setdefault("profit", {})[plan] = round(sum(per * (1 / l["lcost"] - 1) if l["result"] == "hit" else
                                                             -per if l["result"] == "miss" else 0.0 for l in s["legs"]), 2)
            pr = s["profit"]["yours"] if s["stake"].get("yours") else s["profit"]["safe"]
            s["result"] = "void" if all(r == "void" for r in res) else ("cashed" if pr > 0 else "lost")
            continue
        if any(r == "miss" for r in res):
            s["result"] = "lost"
        elif all(r in ("hit", "void") for r in res):
            live = [l for l in s["legs"] if l["result"] == "hit"]
            if not live:
                s["result"] = "void"
            else:
                s["result"] = "cashed"
                s["pays_final"] = round(1 / math.prod(l["cost"] for l in live), 2)
        else:
            s["result"] = None
            done = False
        for plan in ("yours", "safe"):
            st = s.get("stake", {}).get(plan, 0)
            r = s.get("result")
            s.setdefault("profit", {})[plan] = (round(st * s["pays_final"] - st, 2) if r == "cashed" else
                                                -st if r == "lost" else 0.0 if r == "void" else None)
    if done:
        n["graded"] = True
    if n.get("graded") and not (n.get("journal") or {}).get("games"):
        # the box scores land with the morning heavy build; keep retrying until the night's games are in
        try:
            n["journal"] = journal(date, n, preds, tpreds)
            n.pop("journal_error", None)
        except Exception as e:  # noqa: BLE001
            n["journal_error"] = str(e)
    _save(_night_path(date), n)
    return n


def _days_ago(k: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=k)).strftime("%Y-%m-%d")


def grade_journal_only(n: dict, date: str, preds: dict, tpreds: dict) -> None:
    try:
        n["journal"] = journal(date, n, preds, tpreds)
        n.pop("journal_error", None)
    except Exception as e:  # noqa: BLE001
        n["journal_error"] = str(e)
    _save(_night_path(date), n)


def all_nights() -> list[dict]:
    if not NIGHTS.exists():
        return []
    return [_load(p, {}) for p in sorted(NIGHTS.glob("*.json")) if p.stem >= START]


def bankroll() -> dict:
    b = {"yours": BANK0, "safe": BANK0}
    path = [{"date": None, "yours": BANK0, "safe": BANK0}]
    for n in all_nights():
        if not n.get("graded"):
            continue
        for s in n["final"]["slips"]:
            for plan in b:
                b[plan] = round(b[plan] + (s.get("profit", {}).get(plan) or 0), 2)
        path.append({"date": n["date"], **b})
    return {"now": dict(b), "path": path}


# ------------------------------------------------------------------ journal (memory)
def journal(date: str, n: dict, preds: dict, tpreds: dict) -> dict:
    import dataio
    box = dataio.load_box()
    import polars as pl
    gids = {p.get("game_id") for p in preds.values()} | {t.get("game_id") for t in tpreds.values()}
    day = box.filter(pl.col("game_id").is_in([g for g in gids if g is not None]))
    games = {}
    for r in day.iter_rows(named=True):
        g = games.setdefault(r["game_id"], {"teams": {}, "players": {}})
        g["teams"][r["team"]] = r.get("team_score")
        g["players"][r["player"]] = r
    # who stepped up: biggest points over projection per game (from all priced props)
    step = {}
    for p in preds.values():
        if p.get("stat") != "pts" or p.get("actual") is None or p.get("projected") is None:
            continue
        d = p["actual"] - p["projected"]
        cur = step.get(p["game_id"])
        if cur is None or d > cur[1]:
            step[p["game_id"]] = (p["player"], d, p["actual"], p["projected"])
    out_games = []
    for gid, g in games.items():
        ts = [(t, s) for t, s in g["teams"].items() if s is not None]
        if len(ts) != 2:
            continue
        (t1, s1), (t2, s2) = sorted(ts, key=lambda x: -x[1])
        margin = s1 - s2
        notes = []
        if margin >= 20:
            notes.append(f"Blowout: {t1} by {margin}. Starters likely sat late; bench minutes went up.")
        elif margin <= 4:
            notes.append(f"Close game ({margin}): starters played the full fourth quarter.")
        sp = step.get(gid)
        if sp and sp[1] >= 8:
            notes.append(f"Stepped up: {sp[0]} scored {sp[2]:g} (projected {sp[3]:.1f}).")
        outs = sorted({o for p in preds.values() if p.get("game_id") == gid for o in (p.get("out_ctx") or [])})
        if outs:
            notes.append("Out: " + ", ".join(outs[:6]) + (" and more." if len(outs) > 6 else "."))
        out_games.append({"game_id": gid, "score": f"{t1} {s1} · {t2} {s2}", "margin": margin, "notes": notes})
    legs = []
    for s in n["final"]["slips"]:
        for l in s["legs"]:
            if l["kind"] != "prop":
                legs.append({"slip": s["name"], "leg": f"{l['player']} ({l['what']})", "result": l.get("result"),
                             "why": "", "tags": []})
                continue
            row = games.get(l["game_id"], {}).get("players", {}).get(l["player"])
            mins = row.get("min") if row else None
            g = next((x for x in out_games if x["game_id"] == l["game_id"]), None)
            tags, why = [], []
            if mins is not None and l.get("proj_min") and mins < l["proj_min"] - 6:
                tags.append("short_minutes")
                why.append(f"played {mins:g} min (projected {l['proj_min']:.0f})")
            if g and g["margin"] >= 20:
                tags.append("blowout")
                why.append(f"{g['margin']}-point blowout")
            a = l.get("actual")
            if l.get("result") == "miss" and a is not None and l["rung"] - a == 1:
                tags.append("one_short")
                why.append(f"finished {a:g}, one short of {l['rung']}")
            if l.get("result") == "hit" and a is not None:
                why.insert(0, f"finished {a:g} (needed {l['rung']})")
            legs.append({"slip": s["name"], "leg": f"{l['player']} {l['what']}", "result": l.get("result"),
                         "why": "; ".join(why), "tags": tags, "chance": l["chance"]})
    return {"games": out_games, "legs": legs}


TAGS = {"short_minutes": "Leg player's minutes came in 6+ under projection",
        "blowout": "Leg came from a 20+ point blowout",
        "one_short": "Leg missed by exactly one"}


PRE = {"big_spread": ("Game spread 10+ (blowout risk), known before tip", lambda c: (c.get("spread") or 0) >= 10),
       "many_out": ("3+ teammates out, known before tip", lambda c: (c.get("n_out") or 0) >= 3),
       "road": ("Road player", lambda c: c.get("home") is False)}


def lessons(nights: list[dict]) -> list[dict]:
    """Tally situations. Pre-game ones (stored at lock) are the ones that could ever change a pick; after-the-fact
    tags explain misses. Hit rate is compared with what Kalshi's prices expected. None changes a pick yet."""
    rows = []
    legs = [l for n in nights for s in (n.get("final") or {}).get("slips", []) for l in s["legs"]
            if l.get("kind") == "prop" and l.get("result") in ("hit", "miss")]
    for tag, (what, f) in PRE.items():
        ls = [l for l in legs if f(l.get("ctx") or {})]
        rows.append({"tag": tag, "what": what, "n": len(ls), "hits": sum(l["result"] == "hit" for l in ls),
                     "exp": round(sum(l["chance"] for l in ls), 1),
                     "status": "ON TRIAL" if len(ls) < LESSON_N else "REVIEW"})
    allegs = [l for n in nights for l in ((n.get("journal") or {}).get("legs") or [])]
    for tag, what in TAGS.items():
        ls = [l for l in allegs if tag in l["tags"]]
        rows.append({"tag": tag, "what": what, "n": len(ls), "hits": sum(l["result"] == "hit" for l in ls),
                     "exp": round(sum(l.get("chance") or 0 for l in ls), 1),
                     "status": "ON TRIAL" if len(ls) < LESSON_N else "REVIEW"})
    return rows


# ------------------------------------------------------------------ page data
def summary(today: str, now: datetime) -> dict:
    nights = all_nights()
    bk = bankroll()
    graded = [n for n in nights if n.get("graded")]
    slips = [s for n in graded for s in n["final"]["slips"] if s.get("result") in ("cashed", "lost")]
    cashed = [s for s in slips if s["result"] == "cashed"]
    exp = sum(s["chance"] for s in slips)
    nights_cashed = sum(any(s.get("result") == "cashed" for s in n["final"]["slips"]) for n in graded
                        if n["final"]["slips"])
    nights_played = sum(1 for n in graded if n["final"]["slips"])
    streak, best_streak, cur = 0, 0, 0
    for n in graded:
        if not n["final"]["slips"]:
            continue
        cur = cur + 1 if any(s.get("result") == "cashed" for s in n["final"]["slips"]) else 0
        best_streak = max(best_streak, cur)
    streak = cur
    b = bk["now"]["yours"]
    lv, floor, goal = level(b)
    tonight = next((n for n in nights if n["date"] == today), None) or _load(_night_path(today), {"date": today})
    return {"today": today, "now": now, "bank": bk, "level": lv, "floor": floor, "goal": goal,
            "level_fill": max(0, min(10, int(round(10 * (b - floor) / max(goal - floor, 1))))),
            "nights": list(reversed(nights)), "tonight": tonight,
            "tiles": {"nights": (nights_cashed, nights_played), "slips": (len(cashed), len(slips)),
                      "vs_odds": (len(cashed) - exp) if slips else None, "streak": streak, "best": best_streak},
            "lessons": lessons(graded), "day_no": (datetime.fromisoformat(today) - datetime.fromisoformat(START)).days + 1}


def run(preds_by_date: dict, tpreds_by_date: dict, today: str, now: datetime, pv: dict | None = None) -> dict:
    """preds_by_date: {date: {key: pred}}. Grades open nights, syncs tonight, returns page data."""
    for n in all_nights():
        if n["date"] < today and (not n.get("graded") or not (n.get("journal") or {}).get("games")):
            grade(n["date"], preds_by_date.get(n["date"], {}), tpreds_by_date.get(n["date"], {}))
    if today >= START:
        grade(today, preds_by_date.get(today, {}), tpreds_by_date.get(today, {}))
        sync(today, preds_by_date.get(today, {}), tpreds_by_date.get(today, {}), now, pv)
    return summary(today, now)


# ------------------------------------------------------------------ render
def _ct(iso, fmt="%-I:%M %p CT") -> str:
    d = _dt(iso)
    return d.astimezone(CT).strftime(fmt) if d else ""


def chart(path: list[dict], goal: float) -> str:
    W, H, PAD = 320, 130, 14
    ys = [p["yours"] for p in path] + [p["safe"] for p in path] + [goal, BANK0]
    lo, hi = 0.0, max(ys) * 1.08
    n = max(len(path) - 1, 1)

    def X(i):
        return PAD + (W - 2 * PAD) * (i / n if len(path) > 1 else 0)

    def Y(v):
        return H - PAD - (H - 2 * PAD) * (v - lo) / (hi - lo)

    def steps(key):
        pts = []
        for i, p in enumerate(path):
            if i:
                pts.append(f"{X(i):.1f},{Y(path[i - 1][key]):.1f}")
            pts.append(f"{X(i):.1f},{Y(p[key]):.1f}")
        return " ".join(pts)
    s = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Bankroll by night">',
         f'<line x1="0" y1="{Y(goal):.1f}" x2="{W}" y2="{Y(goal):.1f}" stroke="#FFD23F" stroke-width="2" stroke-dasharray="6 6"/>',
         f'<text x="{W - 6}" y="{Y(goal) - 5:.1f}" text-anchor="end" font-family="Press Start 2P" font-size="7" fill="#FFD23F">LVL UP · ${goal:g}</text>',
         f'<line x1="0" y1="{Y(BANK0):.1f}" x2="{W}" y2="{Y(BANK0):.1f}" stroke="#26313F" stroke-width="2"/>',
         f'<text x="{W - 6}" y="{Y(BANK0) + 13:.1f}" text-anchor="end" font-family="Inter" font-size="10" fill="#8C99A8">start $20</text>']
    if len(path) > 1:
        s.append(f'<polyline points="{steps("safe")}" fill="none" stroke="#8C99A8" stroke-width="2" stroke-dasharray="4 4"/>')
        s.append(f'<polyline points="{steps("yours")}" fill="none" stroke="#28E07A" stroke-width="3"/>')
    for i, p in enumerate(path):
        s.append(f'<rect x="{X(i) - 4:.1f}" y="{Y(p["yours"]) - 4:.1f}" width="8" height="8" fill="#28E07A" stroke="#000" stroke-width="2"/>')
    s.append("</svg>")
    return "".join(s)


def render(S: dict, tpreds_today: dict, preds_today: dict, now: datetime, docs: Path) -> None:
    from jinja2 import Environment, FileSystemLoader
    env = Environment(loader=FileSystemLoader(str(Path(__file__).parent / "templates")), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    out = docs / "v2"
    out.mkdir(parents=True, exist_ok=True)
    # per-night labels and bankroll lines
    path = S["bank"]["path"]
    after = {p["date"]: p for p in path if p["date"]}
    prev = BANK0
    for n in sorted(S["nights"], key=lambda x: x["date"]):
        d = datetime.fromisoformat(n["date"])
        n["day_no"] = (d - datetime.fromisoformat(START)).days + 1
        n["label"] = d.strftime("%a %b %-d").upper()
        if n["date"] in after:
            n["bank_line"] = f"${prev:,.2f} → ${after[n['date']]['yours']:,.2f}"
            prev = after[n["date"]]["yours"]
        else:
            n["bank_line"] = f"${prev:,.2f} → ?"
    games = {}
    for p in list(preds_today.values()) + list(tpreds_today.values()):
        gid = p.get("game_id")
        if gid and gid not in games:
            home = p.get("team") if p.get("home") is True else p.get("opp") if p.get("home") is False else p.get("home")
            away = p.get("opp") if p.get("home") is True else p.get("team") if p.get("home") is False else p.get("away")
            games[gid] = {"home": home, "away": away, "tip": _ct(p.get("tip_utc")), "t": p.get("tip_utc") or ""}
    ft = S["tonight"].get("first_tip")
    common = {"S": S, "updated": now.astimezone(CT).strftime("%b %-d, %-I:%M %p CT"), "ver": now.strftime("%Y%m%d%H%M"),
              "lesson_n": LESSON_N}
    d = datetime.fromisoformat(S["today"])
    pages = {
        "index.html": ("v2/tonight.html", {"page": "tonight", "title": "Tonight",
                                           "date_label": f"DAY {S['day_no']} · " + d.strftime("%a %b %-d").upper(),
                                           "first_tip": _ct(ft), "lock_at": _ct((_dt(ft) - timedelta(minutes=FINAL_LOCK_MIN)).isoformat()) if ft else "",
                                           "early_at": _ct((S["tonight"].get("early") or {}).get("at")),
                                           "games": sorted(games.values(), key=lambda g: g["t"])}),
        "record.html": ("v2/record.html", {"page": "record", "title": "Record", "chart": chart(path, S["goal"])}),
        "journal.html": ("v2/journal.html", {"page": "journal", "title": "Journal"}),
    }
    for fn, (tpl, ctx) in pages.items():
        html = env.get_template(tpl).render(**common, **ctx)
        p = out / fn
        if not p.exists() or p.read_text() != html:
            p.write_text(html)


# ------------------------------------------------------------------ alerts (Discord, via alerts.py)
def out_alerts(date: str, now: datetime) -> list[tuple[str, str]]:
    """A player in tonight's LOCKED final slips is ruled out before his game tips (user, Dec 7: alert on this)."""
    n = _load(_night_path(date), {})
    if not n.get("final_locked"):
        return []
    inj = _load(ROOT / "data" / "injuries.json", {})
    out = {_norm(r.get("player")): r for r in inj.get("players") or [] if r.get("class") == "out"}
    msgs = []
    for s in n["final"]["slips"]:
        for l in s["legs"]:
            if l.get("kind") != "prop":
                continue
            tip = _dt(l.get("tip"))
            r = out.get(_norm(l["player"]))
            if not r or not tip or tip <= now:
                continue
            name = {"builder": "Bankroll builder", "parlay": "Bigger parlay", "longshot": "Long shot"}[s["name"]]
            others = ", ".join(f"{x['player']} {x['what']}" for x in s["legs"] if x is not l)
            msgs.append((f"v2out|{date}|{_norm(l['player'])}",
                         f"⚠️ **v2: {l['player']} is OUT** ({r.get('status')}), and he's in tonight's locked {name} "
                         f"({l['what']}, tips {_ct(l['tip'])}).\nIf you haven't placed it yet, drop that leg and bet the rest: "
                         f"{others or 'no other legs'}. v2 grades his leg void (the slip pays as the smaller one)."
                         f"\n{(r.get('comment') or '')[:200]}\nhttps://llslumpll.github.io/nba-prop-board/v2/"))
    return msgs


# ------------------------------------------------------------------ Tipsters page (Dec 15)
SOFT_STEP = {"pts": 5, "reb": 2, "ast": 2, "fg3m": 1}


def softer(leg: dict, preds: dict) -> dict | None:
    """The 1-rung-softer Kalshi version of a tipster's OVER (TommyLocks test, Dec 7): the next Kalshi rung under his number."""
    if leg.get("side", "over") != "over" or leg.get("stat") not in SOFT_STEP or leg.get("line") is None:
        return None
    his = int(float(leg["line"]) + 0.5)   # his number as an "N+" rung
    for p in preds.values():
        if p.get("stat") == leg["stat"] and _norm(p.get("player")) == _norm(leg.get("player")) and p.get("kladder"):
            below = [int(r) for r, b, a in p["kladder"] if int(r) < his and b is not None and a is not None]
            if not below:
                return None
            want = max(below)   # the next Kalshi rung under his number
            for r, bid, ask in p["kladder"]:
                if int(r) == want and bid is not None and ask is not None:
                    mid = (bid + ask) / 2
                    a = leg.get("actual")
                    return {"what": f"{want}+ {STATS[leg['stat']]}", "chance": round(mid, 3),
                            "res": None if a is None else ("hit" if a >= want else "miss")}
    return None


def tipsters_page(tp: dict, mb: dict | None, preds: dict) -> dict:
    tonight = tp.get("tonight") or []
    names = {t["key"]: t for t in tp.get("tipsters") or []}
    main = []
    for r in (mb or {}).get("rows") or []:
        l = r["legs"][0]
        main.append({**r, "soft": softer(l, preds)})
    # agreement: 2+ different tipsters on the same player / stat / side tonight
    groups = {}
    for r in tonight:
        if r.get("kind") != "prop" or len(r.get("legs") or []) != 1:
            continue
        l = r["legs"][0]
        groups.setdefault((_norm(l["player"]), l["stat"], l.get("side", "over")), []).append(r)
    agree = []
    for (_, st, side), rs in groups.items():
        who = sorted({x.get("who") or x["tipster"] for x in rs})
        if len(who) >= 2:
            l = rs[0]["legs"][0]
            agree.append({"player": l["player"], "what": f"{side} {min(x['legs'][0]['line'] for x in rs):g} {st}",
                          "who": who, "model": (rs[0].get("model") or {}).get("tag"), "res": l.get("res"),
                          "soft": softer(l, preds)})
    allp = []
    for r in tonight:
        legs = r.get("legs") or []
        allp.append({**r, "soft": softer(legs[0], preds) if len(legs) == 1 else None,
                     "ladder": bool(r.get("tiers") or (legs and legs[0].get("rungs")) or r.get("rungs"))})
    allp.sort(key=lambda r: ((r.get("model") or {}).get("tag") != "strong", r.get("tip") or "", r.get("who") or ""))
    board = sorted((t for t in tp.get("tipsters") or [] if t.get("n")), key=lambda t: -(t.get("u") or 0))
    ladders = [r for r in allp if r["ladder"]]
    return {"main": main, "main_u": (mb or {}).get("u"), "kinds": (mb or {}).get("kinds") or [], "agree": agree,
            "all": allp, "board": board, "ladders": ladders, "today": tp.get("today"), "agree_rec": tp.get("agree_rec") or {}}


def render_tipsters(T: dict, now: datetime, docs: Path) -> None:
    from jinja2 import Environment, FileSystemLoader
    env = Environment(loader=FileSystemLoader(str(Path(__file__).parent / "templates")), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    html = env.get_template("v2/tipsters.html").render(
        T=T, page="tipsters", title="Tipsters", updated=now.astimezone(CT).strftime("%b %-d, %-I:%M %p CT"),
        ver=now.strftime("%Y%m%d%H%M"), stat_names=STATS)
    p = docs / "v2" / "tipsters.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists() or p.read_text() != html:
        p.write_text(html)
