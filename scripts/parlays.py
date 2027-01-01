"""
Parlays: the site builds its own parlays every day, locks them before the
first leg tips, and grades them, so the record shows whether its
combinations actually hit.

Families (each in 2-, 3- and 4-leg sizes unless noted):
  safe      "Safest props"   player props, any source, highest chance
  value     "Good price"     only legs whose kind of pick has really hit above its price (Best Value test); 2 and 3 legs
  ml        "Moneyline"      game moneyline picks, highest chance
  news      "Injury news"    1-4 legs from today's injury-news plays (update 46): one per game, line still the
                             same as at the news, biggest with/without bump first (a size appears only when
                             news hit that many games). NO STAKE (tracked only)
                             until news plays earn one (news.EARN_N / EARN_BE); its record is kept apart from
                             the main parlay record.

Rules
  * legs come from picks the site has already recorded (data/predictions,
    data/team_predictions): pending, not SKIP, game not started.
  * one leg per game (legs from the same game move together, which makes a
    parlay riskier than its chance says), and no player or moneyline is used in
    more than one parlay a day, so each parlay is its own test and one bad leg
    can't sink several at once. Parlays fill in order (Safest 2, 3, 4, Good
    price 2, 3, Moneyline 2, 3, 4), each taking the best legs still free.
  * until its FIRST leg tips, a parlay is rebuilt every build from the
    current best legs ("UPDATES TILL FIRST TIP"); from then on it's locked:
    legs, lines and sides are frozen exactly as they were.
  * grading uses the locked legs: a player leg against his final stat, a
    game leg against the final score. A leg that didn't play (or pushes) is
    dropped and the parlay pays as the smaller one, like most books; a parlay
    is LOST the moment any leg misses.
  * chance = the legs' chances multiplied; "pays about" = each leg's own
    price multiplied (how books price parlays; PrizePicks' fixed payout table
    can differ), 1 unit per parlay for the track record.

Stored in data/parlays/DATE.json, keyed "<family>-<size>".
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import predictions

DIR = Path(__file__).parent.parent / "data" / "parlays"
FAMILIES = [
    ("combo", "Combined model", (2, 3), "Only Combined model 4+ picks, the one group of player props beating its price live (57% vs about 54% needed since Dec 21). Biggest edge first, one leg per game. Tracked with no stake until it earns one."),
    ("tipster", "Tipster + model", (2, 3), "Single player props from the tipsters we follow closest where our projection agrees with their side and our chance at their line beats their posted price. On their own those picks are ahead (about 57% vs 53% needed since Nov 20), but replayed as parlays they went 4/23 as 2-legs and 0/7 as 3-legs, so this is tracking only and kept out of the main record until it proves itself"),
    ("single", "Best single", (1,), "The one play whose kind of pick has really hit furthest above what its price needs (its group's graded record, 30+ picks), the same test Best Value uses. No single on nights when none clear it."),
    ("gap", "Books got it wrong", (1, 2, 3), "Where the site disagrees most with the book's own odds (its chance minus the book's fair chance, 3+ points). Tracking only: picks like this hit 47.7% when the book said 51.6% (375 picks, -12.8% per unit), so the book has been right more often. It earns a stake back if gap picks turn profitable over 100+ picks."),
    ("safe", "Safest props", (2, 3, 4), "The highest-chance player props on the board, one per game."),
    ("value", "Good price", (2, 3), "Only legs whose kind of pick has really hit above what its price needs (the Best Value test), furthest above first."),
    ("ml", "Moneyline", (2, 3, 4), "The site's moneyline picks with the highest chance to win, one per game."),
    ("news", "Injury news", (1, 2, 3, 4), "Today's injury-news plays while their lines still haven't moved (teammates who have done more, or less, without the player just ruled out): the strongest one as a single, and 2-, 3- and 4-leg parlays when news hits that many games. Tracked with no stake until news plays earn one; kept out of the main record."),
]
PAPER = {"news", "gap", "tipster"}
# Jan 1 2027: injury-news parlays stopped. Graded Oct 28 - Dec 31: 455 tickets, about -96U at 1U; the news plays
# under them hit 51.3% vs 54.6% needed (3,512 plays, -6% per bet) and no kind of news play (stat, side, bump size,
# book, model agrees) was ahead in both Oct-Nov and December. Their record stays on the page; no new ones are built.
RETIRED = {"news"}   # families tracked without a stake (until earned) and kept out of the main record
# families whose leg rule changed (update 71/72): the record table also shows results since that slate
RULE_SINCE = {"single": "2026-11-06", "value": "2026-11-06", "gap": "2026-11-06"}
STAKES_OFF_SINCE = "2026-11-18"   # update 77: main parlay types tracking-only until each earns a stake (type_earned)
WAVED = {"news"}          # families rebuilt in waves through the day (news lands at different times)
WAVES = 6          # news parlays of one size per day: a new one can start after the last one locked
FAMILY = {f[0]: f for f in FAMILIES}
MIN_CHANCE = 0.5
GAP_MIN = 0.03
BASE_STAKE = {2: 1.0, 3: 0.5, 4: 0.25}   # bigger parlays risk less; singles use the pick's own units


def _now():
    return datetime.now(timezone.utc)


def _path(date):
    return DIR / f"{date}.json"


def load_date(date: str) -> dict:
    try:
        return json.loads(_path(date).read_text())
    except Exception:  # noqa: BLE001
        return {}


def _save(date: str, d: dict) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    _path(date).write_text(json.dumps(d, indent=1, default=str))


def all_dates() -> list[str]:
    return sorted(p.stem for p in DIR.glob("*.json")) if DIR.exists() else []


def _tip(p):
    try:
        return datetime.fromisoformat(p["tip_utc"])
    except Exception:  # noqa: BLE001
        return None


def _be(p):
    be = p.get("break_even")
    return be if be and 0.05 < be < 0.98 else 0.5238


def _kalshi_bet(p):
    """The same bet on Kalshi: OVER X.5 = YES on the (X+1)+ market, UNDER X.5 = NO on it."""
    if p.get("line_source") != "kalshi" and p.get("anchor") != "kalshi":
        return None
    n = int(round(p["line"] + 0.5))
    return f"{'YES' if p['call'] == 'OVER' else 'NO'} {p['player']} {n}+ {p['stat'].upper()}"


def _player_leg(k, p):
    return {"kalshi_bet": _kalshi_bet(p), "kind": "player", "key": k, "player": p["player"], "player_id": p.get("player_id"), "team": p["team"], "opp": p["opp"], "stat": p["stat"],
            "call": p["call"], "line": p["line"], "chance": p["chance"], "be": _be(p), "src": p.get("line_source"),
            "anchor": p.get("anchor"), "game_id": p["game_id"], "tip_utc": p["tip_utc"],
            "label": f"{p['player']} {p['call']} {p['line']:g} {p['stat'].upper()}"}


def _game_leg(k, t):
    return {"kind": "game", "key": k, "market": t["market"], "pick": t["pick"], "home": t["home"], "away": t["away"],
            "line": t.get("line"), "chance": t["chance"], "be": _be(t), "src": t.get("source"), "price_str": t.get("price_str"),
            "game_id": t["game_id"], "tip_utc": t["tip_utc"], "label": t.get("pick_label") or t["pick"]}


def _kalshi_ok(leg):
    return bool(leg.get("kalshi_bet")) or (leg["kind"] == "game" and leg["src"] == "kalshi")


def candidates(date: str, now: datetime, tips: list | None = None) -> dict:
    """Open legs per family, best first. tips = tipsters.summary()["tonight"] (None: tipster legs unknown yet)."""
    ps = predictions.load_date(date)
    ts = predictions.load_date(date, team=True)

    def open_(p):
        t = _tip(p)
        return p.get("status") == "pending" and not p.get("skip") and t is not None and now < t and (p.get("chance") or 0) >= MIN_CHANCE

    import live
    import proven

    def extra(leg, p):
        rec = live.PROVEN.get(proven.key(p))
        ms = p.get("market_side")
        leg.update(units=p.get("units") or 0.0, market_side=ms, gap=round(p["chance"] - ms, 4) if ms is not None else None,
                   rec=proven.label(rec), proven=proven.units(rec, p.get("break_even")),
                   trust=round(((rec["h"] if rec else 0) + 10 * p["chance"]) / ((rec["n"] if rec else 0) + 10), 4),
                   rgap=proven.real_gap(p, rec))
        return leg

    # same rule as Best 5: nobody on today's injury report (OUT or questionable) goes into a parlay (update 71;
    # before this a player ruled out after his pick froze could still be picked as a leg)
    import injuries_client
    hurt = injuries_client.by_player()
    pl = [extra(_player_leg(k, p), p) for k, p in ps.items() if open_(p) and p.get("call") and p.get("line") is not None
          and p["player"] not in hurt]
    gl = [extra(_game_leg(k, t), t) for k, t in ts.items() if open_(t)]
    ml = [g for g in gl if g["market"] == "moneyline"]
    # update 71: "good price" = the pick's kind has REALLY hit above its price (proven.real_gap), the Best Value test;
    # walk-forward (Oct 26 - Nov 5) singles 6/10 +0.82U vs 4/10 -4.13U the old way, 2+3-leg +4.8U vs -7.9U (small samples;
    # the pick-level test behind it: 170 picks, better than the old ranking on 9 of 10 days)
    real_good = sorted([x for x in pl + gl if x["rgap"] is not None and x["rgap"] > 0], key=lambda x: -x["rgap"])
    good = real_good
    by = lambda xs: sorted(xs, key=lambda x: -x["chance"])  # noqa: E731
    gap = sorted([x for x in pl + gl if x["gap"] is not None and x["gap"] >= GAP_MIN and x["chance"] >= 0.55], key=lambda x: -x["gap"])
    single = real_good
    return {"combo": combo_legs(date, now, ps, hurt), "tipster": tipster_legs(now, ps, hurt, tips or []), "single": single, "gap": gap, "safe": by(pl), "value": good,
            "ml": by(ml), "news": []}


def tipster_legs(now: datetime, ps: dict, hurt, tips: list) -> list[dict]:
    """Tonight's single-leg tipster props (tipsters.AGREE_SRC) where our projection agrees with their side
    (model tag agree or strong), at the tipster's posted line and price; chance = our model at that line."""
    import model
    import tipsters as T
    idx = {(p["player"], p["stat"]): (k, p) for k, p in ps.items()}
    out = []
    for r in tips:
        tag = (r.get("model") or {}).get("tag")
        lg = (r.get("legs") or [None])[0]
        if (r.get("kind") != "prop" or len(r.get("legs") or []) != 1 or tag not in ("agree", "strong")
                or r.get("tipster") not in T.AGREE_SRC or r.get("status") == "graded" or not r.get("odds") or not lg):
            continue
        kp = idx.get((lg.get("player"), lg.get("stat")))
        if not kp or lg.get("line") is None:
            continue
        k, p = kp
        t = _tip(p)
        if p.get("status") != "pending" or t is None or now >= t or p["player"] in hurt or p.get("projected") is None:
            continue
        over = str(lg.get("side", "over")).lower() == "over"
        try:
            po = model.prob_over(p["stat"], p["projected"], p.get("var"), float(lg["line"]))
        except Exception:  # noqa: BLE001
            continue
        o = r["odds"]
        be = (-o) / (-o + 100) if o < 0 else 100 / (o + 100)
        leg = _player_leg(k, {**p, "call": "OVER" if over else "UNDER", "line": float(lg["line"]), "line_source": "tipster",
                              "anchor": None, "chance": round(po if over else 1 - po, 4), "break_even": be})
        leg.update(units=0.0, market_side=None, gap=None, rec=f"{r.get('tipster')} + model", proven=None, trust=0.0,
                   rgap=None, edge=round(leg["chance"] - be, 4), tipster=r.get("tipster"), tip_id=r.get("id"),
                   src=(r.get("who") if isinstance(r.get("who"), str) else (r.get("who") or {}).get("name")) or r.get("tipster"), price_str=f"{int(o):+d}")
        if leg["edge"] > 0:   # our chance at their line must still beat their price
            out.append(leg)
    return sorted(out, key=lambda l: -l["edge"])


def combo_legs(date: str, now: datetime, ps: dict, hurt) -> list[dict]:
    """Tonight's Combined model 4+ picks (the Lab's "meta" list, same side and line it recorded), biggest edge
    first. Skips anyone on the injury report and games that have tipped."""
    import lab
    meta = lab._load().get("entries", {}).get(date, {}).get("meta", {})
    idx = {(p["stat"], str(p.get("game_id")), p["player"]): (k, p) for k, p in ps.items()}
    out = []
    for mk, m in meta.items():
        st, g, pl = mk.split("|", 2)
        kp = idx.get((st, g, pl))
        if not kp or m.get("line") is None or not m.get("call"):
            continue
        k, p = kp
        t = _tip(p)
        if p.get("status") != "pending" or t is None or now >= t or pl in hurt:
            continue
        leg = _player_leg(k, {**p, "call": m["call"], "line": m["line"], "line_source": m.get("line_source") or p.get("line_source"),
                              "chance": m.get("ph") or p.get("chance") or 0.5, "break_even": m.get("break_even")})
        leg.update(units=0.0, market_side=None, gap=None, rec="Combined model 4+", proven=None, trust=0.0, rgap=None,
                   edge=m.get("edge") or 0.0)
        out.append(leg)
    return sorted(out, key=lambda l: -l["edge"])


def news_legs(date: str, now: datetime, ps: dict) -> list[dict]:
    """Today's counted injury-news plays whose game hasn't tipped and whose line hasn't moved, biggest bump
    first. Each leg is the news play itself (its side and the line it had at the news)."""
    import news
    evs = news.load_date(date)
    news.mark_counted(evs)
    out = []
    for ev in evs.values():
        try:
            tip = datetime.fromisoformat(ev["tip_utc"])
        except Exception:  # noqa: BLE001
            continue
        if now >= tip:
            continue
        for b in ev["plays"]:
            p = ps.get(b["key"])
            if not b.get("aligned") or not b.get("counted", True) or b.get("moved") or not p or p.get("status") != "pending":
                continue
            leg = _player_leg(b["key"], {**p, "call": b["call"], "line": b["line"], "line_source": b.get("src"),
                                         "anchor": b.get("anchor"), "chance": max(0.5, b.get("chance") or 0.5),
                                         "break_even": b.get("be")})
            leg.update(units=0.0, market_side=None, gap=None, rec=None, proven=None, trust=0.0,
                       news_out=ev["player"], bump=b["bump"], strength=abs(b["bump"]) / news.BUMP_MIN[b["stat"]])
            out.append(leg)
    return sorted(out, key=lambda l: -l["strength"])


def _used_key(l):
    """A player can be in only one parlay a day; a game pick (moneyline) likewise."""
    return ("p", l["player"]) if l["kind"] == "player" else ("g", l["game_id"])


def _pick_legs(cands: list[dict], n: int, used: set | None = None) -> list[dict] | None:
    used = used or set()
    legs, games, players = [], set(), set()
    for c in cands:
        if c["game_id"] in games or (c["kind"] == "player" and c["player"] in players) or _used_key(c) in used:
            continue
        legs.append(c)
        games.add(c["game_id"])
        if c["kind"] == "player":
            players.add(c["player"])
        if len(legs) == n:
            return legs
    return None


def _form() -> dict:
    """Graded record per parlay type, used to size stakes: {(family, size): (n, units at 1U)}."""
    out = {}
    for r in load_all():
        if r["status"] == "graded":
            n, u = out.get((r["family"], r["size"]), (0, 0.0))
            out[(r["family"], r["size"])] = (n + 1, u + (r.get("units") or 0.0))
    return out


_GAP_EARNED = None


def gap_earned() -> bool:
    """Books got it wrong (update 72) went tracking-only: graded Oct 20 - Nov 5, picks 3+ points above the book's fair
    chance hit 47.7% vs the book's 51.6% (375 picks, -12.8% per unit). It earns stakes back once the last 30 days of
    such picks number 100+ and show a profit at their own prices."""
    global _GAP_EARNED
    if _GAP_EARNED is None:
        from datetime import date, timedelta
        cut = (date.today() - timedelta(days=30)).isoformat()
        g = [p for p in predictions.load_all() if p.get("status") == "graded" and p.get("hit") is not None
             and p.get("date", "") >= cut and p.get("market_side") is not None and p.get("break_even")
             and (p.get("chance") or 0) >= MIN_CHANCE and p["chance"] - p["market_side"] >= GAP_MIN]
        u = sum((1 / p["break_even"] - 1) if p["hit"] else -1.0 for p in g)
        _GAP_EARNED = len(g) >= 100 and u > 0
    return _GAP_EARNED


EARN_TYPE_N = 15        # update 77: a parlay type needs this many graded tickets in the last 30 days...
EARN_TYPE_DAYS = 30     # ...showing a profit at flat 1U before it carries a stake again
_TYPE_EARNED = None


def type_earned(fam: str, n: int) -> bool:
    """Update 77 (Nov 18): every main parlay type went tracking-only. Nov 6-17 at the recommended stakes they went
    27/88, -15.67U on 60.25U staked (Safest 5/36, -10.97U); no type was profitable over its last 30 days. A type
    (family + size) earns its stake back once its own last 30 days have 15+ graded tickets and a profit at 1U."""
    global _TYPE_EARNED
    if _TYPE_EARNED is None:
        from datetime import date, timedelta
        cut = (date.today() - timedelta(days=EARN_TYPE_DAYS)).isoformat()
        rec = {}
        for r in load_all():
            if r.get("status") == "graded" and r.get("hit") is not None and r.get("date", "") >= cut:
                g, u = rec.get((r["family"], r["size"]), (0, 0.0))
                rec[(r["family"], r["size"])] = (g + 1, u + (((r.get("pays") or 1) - 1) if r["hit"] else -1.0))
        _TYPE_EARNED = {k for k, (g, u) in rec.items() if g >= EARN_TYPE_N and u > 0}
    return (fam, n) in _TYPE_EARNED


def stake_for(fam: str, n: int, legs: list[dict], form: dict) -> float:
    """Recommended units for a parlay. Singles: the pick's own units. Parlays: 1U (2 legs), 0.5U (3),
    0.25U (4); after 10+ graded of that type, doubled if the type is in profit, halved if it's
    down 25%+ per parlay. Capped at 3U."""
    if fam == "gap" and not gap_earned():
        return 0.0
    if fam == "news":
        import news
        if not news.summary(None).get("earned"):
            return 0.0
        if n == 1:
            return news.EARN_UNITS
    if fam not in PAPER and not type_earned(fam, n):
        return 0.0
    if n == 1:
        return max(legs[0].get("units") or 0.0, 0.25)
    base = BASE_STAKE.get(n, 0.25)
    g, u = form.get((fam, n), (0, 0.0))
    if g >= 10:
        roi = u / g
        base = base * 2 if roi > 0 else (base / 2 if roi < -0.25 else base)
    return min(3.0, base)


def _summary(legs, fam=None):
    # Best single / Good price legs are chosen by their kind's REAL record, so their chance is that record too
    # (picks like this really hit, smoothed toward the stated chance), which keeps GOOD PRICE consistent with why
    # they were picked
    real = fam in ("single", "value")
    ch = math.prod((l["rgap"] + l["be"]) if real and l.get("rgap") is not None else l["chance"] for l in legs)
    pay = math.prod(1 / l["be"] for l in legs)
    return {"chance": round(ch, 4), "pays": round(pay, 2), "ev": round(ch * pay - 1, 4),
            "all_kalshi": all(_kalshi_ok(l) for l in legs), "first_tip": min(l["tip_utc"] for l in legs)}


def sync(date: str, now: datetime | None = None, tips: list | None = None) -> dict:
    """Create / refresh tonight's parlays; locked ones never change. Without tips (the early call in the build,
    before the Tipsters tab is computed) open Tipster + model parlays are left as they are; the later call
    with tips rebuilds everything."""
    now = now or _now()
    store = load_date(date)
    cands = candidates(date, now, tips)
    keep_tip = tips is None
    form = _form()
    stamp = now.strftime("%Y-%m-%d %H:%M UTC")
    # a parlay type that was retired before it locked is dropped (never graded)
    for pid in [k for k, r in store.items() if (r["family"] not in FAMILY or r["family"] in RETIRED)
                and not r.get("locked_at") and r["status"] == "pending"]:
        del store[pid]
    made = updated = locked = 0
    order = [(fam, n) for fam, _label, sizes, _desc in FAMILIES for n in sizes if fam not in RETIRED]
    # 1) parlays already locked (or locking now) keep their legs, and those players / games are taken.
    #    News parlays come in WAVES: news lands at different times and games tip at different times, so once
    #    a news single / parlay locks at its first tip, a new one of the same size can be built later in the
    #    day from news on games that haven't started ("news-2", then "news-2-w2", ...).
    used, open_ids = set(), []
    for fam, n in order:
        waves = WAVES if fam in WAVED else 1
        for w in range(1, waves + 1):
            pid = f"{fam}-{n}" if w == 1 else f"{fam}-{n}-w{w}"
            cur = store.get(pid)
            if cur and not cur.get("locked_at") and cur.get("status") == "pending" and now >= datetime.fromisoformat(cur["first_tip"]):
                cur["locked_at"] = stamp
            if cur and (cur.get("locked_at") or cur.get("status") != "pending" or (keep_tip and fam == "tipster")):
                locked += 1
                used |= {_used_key(l) for l in cur["legs"]}
                continue
            open_ids.append((fam, n, pid))
            break  # one open slot per family-size at a time
    # 2) open parlays are rebuilt in a fixed order from players / games no other parlay uses,
    #    so one bad leg can't sink several parlays at once
    for fam, n, pid in open_ids:
        cur = store.get(pid)
        legs = _pick_legs(cands[fam], n, used)
        if not legs:
            # can't be built from free legs right now: an open (never locked) parlay is dropped
            # rather than kept stale, so it can't share a player with one built after it
            store.pop(pid, None)
            continue
        used |= {_used_key(l) for l in legs}
        rec = {"id": pid, "date": date, "family": fam, "size": n, "legs": legs, **_summary(legs, fam), "priced_at": now.isoformat(timespec="minutes"),
               "stake": stake_for(fam, n, legs, form), "status": "pending", "hit": None}
        if not cur:
            rec.update(created_at=stamp, updated_at=stamp, changes=0)
            made += 1
        else:
            same = [l["key"] + l.get("call", l.get("pick", "")) + str(l.get("line")) for l in cur["legs"]] == \
                   [l["key"] + l.get("call", l.get("pick", "")) + str(l.get("line")) for l in legs]
            rec.update(created_at=cur["created_at"], updated_at=stamp if not same else cur["updated_at"],
                       changes=cur.get("changes", 0) + (0 if same else 1))
            if not same or abs(cur["chance"] - rec["chance"]) > 1e-4:
                updated += 1
        store[pid] = rec
    _save(date, store)
    return {"made": made, "updated": updated, "locked": locked, "total": len(store)}


def _grade_leg(l, ps, ts):
    """'hit' | 'miss' | 'void' | None (not final yet)."""
    if l["kind"] == "player":
        p = ps.get(l["key"])
        if not p:
            return "void"
        if p.get("status") == "void":
            return "void"
        a = p.get("actual")
        if a is None:
            return None
        if a == l["line"]:
            return "void"
        return "hit" if (a > l["line"]) == (l["call"] == "OVER") else "miss"
    t = ts.get(l["key"])
    if not t:
        return "void"
    sc = t.get("scores")
    if not sc:
        return None
    hs, as_ = sc
    if l["market"] == "moneyline":
        return "hit" if (hs > as_) == (l["pick"] == l["home"]) else "miss"
    if l["market"] == "spread":
        adj = hs - as_ + l["line"]
        return "void" if adj == 0 else ("hit" if (adj > 0) == (l["pick"] == l["home"]) else "miss")
    tot = hs + as_
    return "void" if tot == l["line"] else ("hit" if (tot > l["line"]) == (l["pick"] == "OVER") else "miss")


def grade(now: datetime | None = None) -> dict:
    now = now or _now()
    stamp = now.strftime("%Y-%m-%d %H:%M UTC")
    n_new = 0
    for date in all_dates():
        store = load_date(date)
        if not any(r["status"] == "pending" for r in store.values()):
            continue
        ps, ts = predictions.load_date(date), predictions.load_date(date, team=True)
        changed = False
        for r in store.values():
            if r["status"] != "pending" or (r["family"] not in FAMILY and not r.get("locked_at")):
                continue
            if not r.get("locked_at") and now >= datetime.fromisoformat(r["first_tip"]):
                r["locked_at"] = stamp
                changed = True
            if not r.get("locked_at"):
                continue
            res = [_grade_leg(l, ps, ts) for l in r["legs"]]
            for l, x in zip(r["legs"], res):
                if l.get("result") != x:
                    l["result"] = x
                    changed = True
            live = [l for l, x in zip(r["legs"], res) if x != "void"]
            if "miss" in res:
                r.update(status="graded", hit=False, graded_at=stamp)
            elif None in res:
                continue
            elif not live:
                r.update(status="void", hit=None, graded_at=stamp)
            else:
                r.update(status="graded", hit=True, graded_at=stamp)
            if r["status"] != "pending":
                r["legs_played"] = len(live)
                r["pays_final"] = round(math.prod(1 / l["be"] for l in live), 2) if live else None
                r["units"] = round(r["pays_final"] - 1, 2) if r["hit"] else (-1.0 if r["hit"] is False else 0.0)
                st_ = r.get("stake") if r.get("stake") is not None else 1.0
                r["staked_units"] = round(st_ * r["units"], 2) + 0.0
                n_new += 1
                changed = True
        if changed:
            _save(date, store)
    return {"newly_graded": n_new}


def load_all() -> list[dict]:
    out = []
    for d in all_dates():
        out += list(load_date(d).values())
    return out


def _streak(rs: list[dict]) -> dict:
    """Current run of wins or losses, newest first."""
    rs = sorted(rs, key=lambda r: (r["date"], r.get("graded_at") or ""), reverse=True)
    if not rs:
        return {"n": 0, "win": None}
    w = bool(rs[0]["hit"])
    n = 0
    for r in rs:
        if bool(r["hit"]) != w:
            break
        n += 1
    return {"n": n, "win": w}


def _stats(g: list[dict], allp: list[dict]) -> dict:
    hits = sum(1 for r in g if r["hit"])
    units = round(sum(r.get("units") or 0 for r in g), 2)
    staked = round(sum(r.get("staked_units", r.get("units")) or 0 for r in g), 2)
    risked = sum(r.get("stake") if r.get("stake") is not None else 1.0 for r in g)
    legs = [l for r in g for l in r["legs"] if l.get("result") in ("hit", "miss")]
    last = sorted(g, key=lambda r: (r["date"], r.get("graded_at") or ""))[-10:]
    return {"n": len(g), "hits": hits, "rate": round(100 * hits / len(g), 1) if g else None,
            "expected": round(100 * sum(r["chance"] for r in g) / len(g), 1) if g else None,
            "units": units, "roi": round(100 * units / len(g), 1) if g else None,
            "staked": staked, "staked_roi": round(100 * staked / risked, 1) if risked else None,
            "leg_rate": round(100 * sum(1 for l in legs if l["result"] == "hit") / len(legs), 1) if legs else None,
            "streak": _streak(g), "last10": f"{sum(1 for r in last if r['hit'])}/{len(last)}" if last else None,
            "pending": sum(1 for r in allp if r["status"] == "pending")}


def summary() -> dict:
    every = [r for r in load_all() if r["family"] in FAMILY]
    allp = [r for r in every if r["family"] not in PAPER]   # the main record: staked families only
    done = [r for r in allp if r["status"] == "graded"]
    rows = []
    for fam, label, sizes, desc in FAMILIES:
        for n in sizes:
            mine = [r for r in every if r["family"] == fam and r["size"] == n]
            if not mine:
                continue
            g = [r for r in mine if r["status"] == "graded"]
            row = {"family": fam, "label": label, "size": n, "paper": fam in PAPER, **_stats(g, mine)}
            if fam in RULE_SINCE:   # how the family has done since its rule changed, so the change can be judged
                gn = [r for r in g if r["date"] >= RULE_SINCE[fam]]
                row["since"] = {"date": RULE_SINCE[fam], "n": len(gn), "hits": sum(1 for r in gn if r["hit"]),
                                "staked": round(sum(r.get("staked_units", r.get("units")) or 0 for r in gn), 2)}
            rows.append(row)
    order = [f[0] for f in FAMILIES]
    days = []
    for d in reversed(all_dates()):
        st = [r for r in load_date(d).values() if r["family"] in FAMILY]
        days.append({"date": d, "rows": sorted(st, key=lambda r: (order.index(r["family"]), r["size"]))})
    singles = [r for r in done if r["size"] == 1]
    return {"rows": rows, **_stats(done, allp), "singles": _stats(singles, [r for r in allp if r["size"] == 1]),
            "days": days[:30], "families": [{"key": f[0], "label": f[1], "sizes": f[2], "desc": f[3]} for f in FAMILIES]}
