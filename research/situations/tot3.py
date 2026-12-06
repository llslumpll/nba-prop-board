import sys,math
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from datetime import date
from collections import defaultdict
b=dataio.load_box()
tg=b.group_by(['season','team','date','game_id']).agg(pl.col('home').first(),pl.col('opp').first(),pl.col('team_score').first(),pl.col('opp_score').first()).sort(['season','team','date'])
S=defaultdict(list)
for r in tg.iter_rows(named=True):
    if r['team_score'] is None: continue
    S[(r['season'],r['team'])].append(r)
pos={}
for k,s in S.items():
    for i,g in enumerate(s): pos[(k[0],k[1],g['game_id'])]=i
out=[]
for (se,t),s in S.items():
    for i,g in enumerate(s):
        if not g['home'] or i<15: continue
        o=S.get((se,g['opp'])); j=pos.get((se,g['opp'],g['game_id']))
        if not o or j is None or j<15: continue
        def ex(ss,ii):
            gg=ss[ii-20:ii] if ii>=20 else ss[:ii]
            return sum(x['team_score'] for x in gg)/len(gg), sum(x['opp_score'] for x in gg)/len(gg)
        hf,ha=ex(s,i); af,aa=ex(o,j)
        exp=(hf+aa)/2+(af+ha)/2
        d0=date.fromisoformat(str(g['date']))
        def fat(ss,ii):
            p1=(d0-date.fromisoformat(str(ss[ii-1]['date']))).days; p2=(d0-date.fromisoformat(str(ss[ii-2]['date']))).days
            return p1==1, p2<=3
        hb,h34=fat(s,i); ab,a34=fat(o,j)
        out.append(dict(se=se,res=g['team_score']+g['opp_score']-exp,b2b=hb or ab,in34=h34 or a34,both=(hb or h34) and (ab or a34)))
for se in sorted({x['se'] for x in out}):
    sub=[x for x in out if x['se']==se]; base=sum(x['res'] for x in sub)/len(sub)
    for k in ('in34','b2b','both'):
        s2=[x['res'] for x in sub if x[k]]; r=[x['res'] for x in sub if not x[k]]
        print(se,k,f"n={len(s2):4d} total vs expected {sum(s2)/len(s2):+5.2f}  others {sum(r)/len(r):+5.2f}  gap {sum(s2)/len(s2)-sum(r)/len(r):+5.2f} pts")
