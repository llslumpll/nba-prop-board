"""TommyLocks softer-version check (user, Dec 7 2026: "if I took a softer version of what he is posting how many
times would it have hit"). For every tipster "tommy" pick in data/tipsters/picks.json, each leg is re-graded one and
two Kalshi-style rungs softer (points / pts+reb in 5s, rebounds / assists / reb+ast in 2s, threes in 1s; a
double-double becomes 10+ points and 8+ (then 6+) of his second stat). Reports legs hit, slips that would have
cashed, and for legs with a pre-tip Kalshi price (data/predictions kladder ask) hits vs what the prices expected.
Run from the repo root: python research/tommy_soft.py"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import dataio  # noqa: E402
import polars as pl  # noqa: E402
import predictions  # noqa: E402

STEP = {"pts": 5, "reb": 2, "ast": 2, "fg3m": 1, "ra": 2, "pr": 5, "pa": 5, "pra": 5}
PARTS = {"pts": ("pts",), "reb": ("reb",), "ast": ("ast",), "fg3m": ("fg3m",), "ra": ("reb", "ast"),
         "pr": ("pts", "reb"), "pa": ("pts", "ast"), "pra": ("pts", "reb", "ast")}


def n(x):
    x = unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", x.replace(" jr.", "").replace(" jr", ""))


def main():
    box = dataio.load_box().with_columns(pl.col("player").map_elements(n, return_dtype=pl.Utf8).alias("k"),
                                         pl.col("date").cast(pl.Utf8).str.slice(0, 10).alias("d"))
    picks = [p for p in json.loads((ROOT / "data/tipsters/picks.json").read_text())["picks"] if p["tipster"] == "tommy"]

    def row(name, d):
        r = box.filter((pl.col("d") == d) & (pl.col("k").str.contains(n(name))))
        return r.row(0, named=True) if r.height else None

    def ask(d, player, stat, rung):
        try:
            for p in predictions.load_date(d).values():
                if n(p["player"]) == n(player) and p["stat"] == stat:
                    for r_, _b, a in p.get("kladder") or []:
                        if int(r_) == rung and a:
                            return a
        except Exception:  # noqa: BLE001
            return None
        return None

    tot = {k: {"legs": 0, "hit": 0, "slips": 0, "cashed": 0, "pn": 0, "ph": 0, "pe": 0.0} for k in (0, 1, 2)}
    for p in picks:
        for k in (0, 1, 2):
            res = []
            for leg in p["legs"]:
                r = row(leg["player"], p["date"])
                if not r or not r["min"]:
                    continue
                if leg["stat"] == "dd":
                    sec = "reb" if r["reb"] >= r["ast"] else "ast"   # his second stat (more of reb / ast that night is a
                    need = (10, 8, 6)[k]                              # proxy; the DD's own grade uses all categories)
                    ok = (sum(r[c] >= 10 for c in ("pts", "reb", "ast", "stl", "blk")) >= 2) if k == 0 else (r["pts"] >= 10 and r[sec] >= need)
                    res.append(ok)
                    continue
                N = max(1, int(leg["line"] + 0.5) - STEP[leg["stat"]] * k)
                v = sum(r[c] for c in PARTS[leg["stat"]])
                ok = v >= N
                res.append(ok)
                a = ask(p["date"], leg["player"], leg["stat"], N)
                if a:
                    tot[k]["pn"] += 1
                    tot[k]["ph"] += ok
                    tot[k]["pe"] += a
            if not res:
                continue
            t = tot[k]
            t["legs"] += len(res)
            t["hit"] += sum(res)
            t["slips"] += 1
            t["cashed"] += all(res)
    for k, lab in ((0, "As posted"), (1, "1 rung softer"), (2, "2 rungs softer")):
        t = tot[k]
        print(f"{lab}: legs {t['hit']}/{t['legs']}, slips cashed {t['cashed']}/{t['slips']}, "
              f"Kalshi-priced legs {t['ph']}/{t['pn']} vs {t['pe']:.1f} expected")


if __name__ == "__main__":
    main()
