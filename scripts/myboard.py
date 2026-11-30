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


MAIN_STAKE = {"strong": 1.0, "agree": 0.5}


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
        stake = MAIN_STAKE[tag] if k.get("status") == "PROVEN" else 0.0
        rows.append({**r, "out": is_out(r), "who": names.get(r["tipster"], {}), "tag": tag, "stake": 0.0 if is_out(r) else stake})
    rows.sort(key=lambda r: (r["out"], r["tag"] != "strong", r.get("tip") or "", r.get("id", "")))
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
