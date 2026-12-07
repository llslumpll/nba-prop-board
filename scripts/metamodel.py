"""
Combined "beat the price" model (update 119, Dec 7 2026), shadow only (lab.py strategy "meta").

One logistic regression over every signal the site has at pick time, both sides of every prop: the price, our model's
chance, projection cushion, line moves since the pick was first made, other books' lines and prices, the Kalshi ladder
mid, minutes, outs, stat and source. Trained each build on graded picks before today, scores today's picks.
Walk-forward test (weekly retrain, Nov 2-Dec 6): Brier 0.2475 vs 0.2485 for the price alone; predicted edge > 4 pts
869 picks +16.3U (+1.9%) but edge > 8 pts -13.2U, so close to no edge. At Kalshi mid + maker fee its picks lose too
(-4.2%). The props market is efficient; this stays a live check in the Lab, never a pick source on its own.
"""
from __future__ import annotations

import math

STATS = ["pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra"]
SRCS = ["prizepicks", "kalshi", "fanduel"]
DROP = ("key", "call", "line", "line_source", "date", "hit", "be", "chance", "stat", "src", "mine")


def lg(x):
    x = min(max(x, 0.02), 0.98)
    return math.log(x / (1 - x))


def rows(preds):
    import pandas as pd
    out=[]
    for p in preds:
        graded = p.get("status")=="graded" and p.get("hit") is not None
        if p.get("line") is None or p.get("break_even") is None: continue
        src=p.get("line_source"); line=p["line"]
        mkt=p.get("mkt") or {}
        bo,bu=p.get("be_over"),p.get("be_under")
        if bo is None or bu is None:
            bo=bu=p["break_even"]
        snap_open=(p.get("snaps") or {}).get("open") or {}
        for side in ("OVER","UNDER"):
            s = 1 if side=="OVER" else -1
            mine = side==p["call"]
            if graded and p.get("actual") is not None and abs(p["actual"]-line)<1e-9: continue   # push
            hit = (bool(p["hit"]) if mine else (not bool(p["hit"]))) if graded else None
            be = bo if side=="OVER" else bu
            ch = p["chance"] if mine else 1-p["chance"]
            r = {"key": f"{p.get('stat')}|{p.get('game_id')}|{p.get('player', '')}", "call": side, "line": line, "line_source": src, "date":p["date"],"side":s,"mine":int(mine),"hit":(None if hit is None else int(hit)),"be":be,"lbe":lg(be),
                 "edge_model":lg(ch)-lg(be),"chance":ch,"stat":p["stat"],"src":src,
                 "cush": s*((p.get("projected") or line)-line)/max(line,1.0),
                 "proj_min": p.get("proj_min") or 0, "home":int(bool(p.get("home"))),
                 "nout": len(p.get("out_ctx") or []), "role_gap": int(bool(p.get("role_gap"))),
                 "blend_w": p.get("blend_w") or 0, "unc": (p.get("var") or 0)**0.5/max(line,1.0),
                 "b5": int(bool(p.get("best5"))), "lean": int(p.get("label")=="lean")}
            # line movement since the site first made the pick (known at tip)
            fl = p.get("first_line")
            r["steam"] = s*((line-fl) if fl is not None else 0.0)/max(line,1.0)
            r["flipped"] = int(p.get("first_call") not in (None,p["call"]))
            # other markets: signed line gap (other line - our line: + means our side is easier) and other price for our side at same line
            gaps=[]; oth=[]
            for o,v in mkt.items():
                if o==src or not v or v[0] is None: continue
                ol=v[0]; gaps.append(s*(ol-line))
                if abs(ol-line)<1e-9 and v[1] and v[2]:
                    oth.append(lg(v[1] if side=="OVER" else v[2]) - lg(be))
            r["gap"]=max(gaps) if gaps else 0.0; r["gap_min"]=min(gaps) if gaps else 0.0; r["ngap"]=len(gaps)
            r["oth_price"]=max(oth) if oth else 0.0
            # kalshi ladder: market chance for our side at our line (interpolated rung), vs our price
            kl=p.get("kladder") or []
            kp=None
            for rung,bid,ask in kl:
                if rung is None: continue
                if side=="OVER" and abs(rung-(math.floor(line)+1))<1e-9: kp=(bid+ask)/2 if bid and ask else None
                if side=="UNDER" and abs(rung-(math.floor(line)+1))<1e-9: kp=1-((bid+ask)/2) if bid and ask else None
            r["kal_mid"]= (lg(kp)-lg(be)) if kp else 0.0; r["has_kal"]=int(kp is not None)
            for st in STATS: r["st_"+st]=int(p["stat"]==st)
            for so in SRCS: r["src_"+so]=int(src==so)
            out.append(r)
    return pd.DataFrame(out)


def score(preds_all: list[dict], today: str) -> dict:
    """{date: {key: entry}} for today's and later slates: best side per prop with its predicted edge."""
    import pandas as pd
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    df = rows(preds_all)
    if df.empty:
        return {}
    tr = df[(df.date < today) & df.hit.notna()]
    te = df[(df.date >= today) & df.hit.isna()]
    if len(tr) < 5000 or te.empty:
        return {}
    F = [c for c in df.columns if c not in DROP]
    sc = StandardScaler().fit(tr[F].values)
    m = LogisticRegression(C=0.3, max_iter=2000).fit(sc.transform(tr[F].values), tr.hit.astype(int).values)
    te = te.assign(ph=m.predict_proba(sc.transform(te[F].values))[:, 1])
    te = te.assign(edge=te.ph - te.be).sort_values("edge", ascending=False).drop_duplicates(["date", "key"])
    out: dict = {}
    for r in te.itertuples():
        out.setdefault(r.date, {})[r.key] = {"call": r.call, "line": r.line, "line_source": r.line_source,
                                             "break_even": round(float(r.be), 4), "ph": round(float(r.ph), 4),
                                             "edge": round(float(r.edge), 4)}
    return out
