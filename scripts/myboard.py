"""Your board tonight (update 84, Nov 19 2026): one home-page list of what fits how the user bets.

Pulls from what the build already made, nothing new is fetched:
  1. favorites 75%+ tonight (favorites.summary)            -> the user's moneyline rule
  2. proven tipsters' picks tonight (Dr. Profit, WizBetz)   -> full season, honest recaps
  3. newer tracked tipsters' single props with a price you can get (Kalshi / Polymarket / FanDuel same number)
  4. safe lines at a GOOD PRICE (safelines.summary)
  5. tonight's cushion combo, if one was built (tipsters.summary)
A pick on a player the injury report lists as Out is flagged PLAYER OUT (it will void).
Tracking only: no stakes are added here, except:
  0. MAIN BETS (update 109): tonight's tipster props where our model agrees (Proven picks kinds "strong" and
     "agree"), the only kinds beating the price over time. Stakes only while the kind is PROVEN: strong spot 1U,
     model agrees 0.5U; otherwise shown as tracking only. Kalshi legs carry a "post at" limit price.
"""
from __future__ import annotations

import re
import unicodedata

PROVEN = ("doc", "wiz")
NEWER = ("byrn", "peaky", "diogo", "izzo", "samb")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " "))
    for suf in (" jr", " iii", " ii", " sr"):
        s = s.replace(suf, "")
    return " ".join(s.split())


# Dec 21 rules review (user: "whatever is best"): strong spot stays 1U while PROVEN; model agrees cut 0.5U -> 0.25U
# (forward Nov 20-Dec 20: 45-41, -3.0U); model disagrees added as a 0.25U test (forward 44-28, +11.1U).
# agree/disagree are staked unless their kind turns AVOID.
MAIN_STAKE = {"strong": 1.0, "agree": 0.25, "disagree": 0.25}
NEED_PROVEN = {"strong"}


def main_bets(tp: dict | None, pv: dict | None, inj: dict | None) -> dict:
    """Tonight's tipster + model picks, staked while their kind stays PROVEN on the Proven picks table."""
    import tipsters as T
    out_now = {_norm(p.get("player")) for p in (inj or {}).get("players") or [] if str(p.get("status") or "").lower() == "out"}

    def is_out(r: dict) -> bool:
        return _norm((r.get("legs") or [{}])[0].get("player")) in out_now
    kinds = {k["key"]: k for k in (pv or {}).get("kinds") or [] if k.get("key") in MAIN_STAKE}
    names = {t["key"]: t for t in (tp or {}).get("tipsters") or []}
    rows = []
    for r in (tp or {}).get("tonight") or []:
        tag = (r.get("model") or {}).get("tag")
        if r.get("kind") != "prop" or len(r.get("legs") or []) != 1 or tag not in MAIN_STAKE:
            continue
        if r.get("tipster") not in T.AGREE_SRC or r.get("status") == "graded":
            continue
        k = kinds.get(tag) or {}
        st = k.get("status")
        ok = st == "PROVEN" if tag in NEED_PROVEN else (bool(st) and st != "AVOID")
        stake = MAIN_STAKE[tag] if ok else 0.0
        rows.append({**r, "out": is_out(r), "who": names.get(r["tipster"], {}), "tag": tag, "stake": 0.0 if is_out(r) else stake})
    rows.sort(key=lambda r: (r["out"], list(MAIN_STAKE).index(r["tag"]), r.get("tip") or "", r.get("id", "")))
    return {"rows": rows, "kinds": [kinds[k] for k in MAIN_STAKE if k in kinds],
            "u": round(sum(r["stake"] for r in rows), 2)}


def build(tp: dict | None, sf: dict | None, fv: dict | None, inj: dict | None) -> dict:
    out_now = {_norm(p.get("player")): p for p in (inj or {}).get("players") or []
               if str(p.get("status") or "").lower() == "out"}

    def is_out(r: dict) -> bool:
        legs = r.get("legs") or []
        return len(legs) == 1 and _norm(legs[0].get("player")) in out_now

    names = {t["key"]: t for t in (tp or {}).get("tipsters") or []}
    tonight = (tp or {}).get("tonight") or []
    proven, newer = [], []
    for r in tonight:
        if r.get("kind") != "prop" or len(r.get("legs") or []) != 1:
            continue
        row = {**r, "out": is_out(r), "who": names.get(r["tipster"], {})}
        if r["tipster"] in PROVEN:
            proven.append(row)
        elif r["tipster"] in NEWER and r.get("your"):
            newer.append(row)
    proven.sort(key=lambda r: (r["out"], r["tipster"], r.get("id", "")))
    newer.sort(key=lambda r: (r["out"], -(names.get(r["tipster"], {}).get("u") or 0), r.get("id", "")))

    safe = [r for r in (sf or {}).get("tonight") or [] if r.get("tag") == "good"]
    for r in safe:
        r["out"] = _norm(r.get("player")) in out_now

    today = (tp or {}).get("today")
    combo = next((c for c in (tp or {}).get("combos") or [] if c.get("date") == today), None)

    favs = (fv or {}).get("tonight") or []
    return {"favs": favs, "fav_rec": (fv or {}).get("rec"), "proven": proven, "proven_names": [names[k] for k in PROVEN if k in names],
            "newer": newer, "safe": safe, "safe_n": len((sf or {}).get("tonight") or []), "combo": combo,
            "listed_safe": bool((sf or {}).get("listed_today")),
            "lab": (tp or {}).get("lab") or {}, "p_to_am": (tp or {}).get("p_to_am"),
            "n": len(favs) + len(proven) + len(newer) + len(safe) + (1 if combo else 0)}


META_STAKE = 0.25
META_MARGIN = 0.04   # post no higher than our chance minus 4 points, so the edge the Lab tracked is still there


def _am(p: float) -> str:
    if not p or p <= 0 or p >= 1:
        return "-"
    return f"{-round(100 * p / (1 - p))}" if p >= 0.5 else f"+{round(100 * (1 - p) / p)}"


def meta_tonight(lab_rows: list | None, preds: list | None, today: str | None) -> dict | None:
    """Dec 21 rules review: the Lab's "Combined model, edge 4+" replaces Best 5 on Kalshi on Your board, 0.25U each.
    Forward record Dec 7-20: 62-31 at 54% priced, +22.3U (graded at the price recorded with each pick).
    Shows tonight's recorded picks with the most you should pay (our chance - 4 pts) and the matching Kalshi rung."""
    import json
    from pathlib import Path
    rec = next((r for r in lab_rows or [] if r.get("key") == "meta"), None)
    try:
        day = json.loads((Path(__file__).resolve().parent.parent / "data" / "lab.json").read_text())["entries"].get(today or "", {})
    except Exception:  # noqa: BLE001
        day = {}
    idx = {f"{p.get('stat')}|{p.get('game_id')}|{p.get('player', '')}": p for p in preds or [] if p.get("date") == today}
    rows = []
    for k, e in (day.get("meta") or {}).items():
        p = idx.get(k) or {}
        stat = k.split("|")[0]
        ph, be, line, call = float(e.get("ph") or 0), float(e.get("break_even") or 0.5), float(e.get("line") or 0), e.get("call")
        cap = round(ph - META_MARGIN, 3)
        kal = None
        if abs(line - int(line) - 0.5) < 1e-6:   # x.5 lines map onto a Kalshi "r+" rung (r = x + 1)
            r_ = int(line) + 1
            q = next((q for q in p.get("kladder") or [] if int(q[0]) == r_), None)
            if q and q[1] is not None and q[2] is not None:
                now_p = q[2] if call == "OVER" else 1 - q[1]   # YES at the ask / NO at 1 - YES bid
                kal = {"rung": r_, "side": "YES" if call == "OVER" else "NO", "now": round(now_p, 3), "ok": now_p <= cap}
        res = None
        if p.get("status") in ("graded", "push") and p.get("actual") is not None:
            a = float(p["actual"])
            res = "push" if a == line else ("hit" if (a > line) == (call == "OVER") else "miss")
        rows.append({"player": k.split("|", 2)[2], "team": p.get("team"), "opp": p.get("opp"), "stat": stat, "call": call,
                     "line": line, "src": e.get("line_source"), "ph": ph, "be": be, "edge": float(e.get("edge") or 0),
                     "cap": cap, "cap_am": _am(cap), "kal": kal, "tip": p.get("tip_utc"), "res": res,
                     "actual": p.get("actual")})
    rows.sort(key=lambda r: -r["edge"])
    return {"rows": rows, "rec": rec, "stake": META_STAKE, "u": round(META_STAKE * len(rows), 2)}
