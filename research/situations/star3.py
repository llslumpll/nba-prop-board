import sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from datetime import date
from collections import defaultdict
b=dataio.load_box()
td=defaultdict(list)
for r in b.group_by(['season','team','date']).agg(pl.len()).sort('date').iter_rows(named=True): td[(r['season'],r['team'])].append(str(r['date']))
P=defaultdict(list)
for r in b.filter(pl.col('played') & (pl.col('season_type').cast(pl.Utf8)!='3')).sort('date').iter_rows(named=True):
    P[(r['season'],r['player_id'])].append(r)
agg=defaultdict(lambda: defaultdict(list))
for (se,pid),gs in P.items():
    for i,g in enumerate(gs):
        if i<10: continue
        prev=gs[max(0,i-20):i]; mavg=sum(x['min'] or 0 for x in prev)/len(prev)
        if mavg<32: continue
        tdl=[x for x in td[(se,g['team'])] if x<str(g['date'])]
        if len(tdl)<2: continue
        d0=date.fromisoformat(str(g['date'])); b2b=(d0-date.fromisoformat(tdl[-1])).days==1; in34=(d0-date.fromisoformat(tdl[-2])).days<=3
        key='fatigue' if (b2b or in34) else 'normal'
        tier='34+' if mavg>=34 else '32-34'
        for st in ('min','pts','reb','ast'):
            avg=sum(x[st] or 0 for x in prev)/len(prev)
            if avg>0: agg[(se,tier,key)][st].append((g[st] or 0)/avg)
for k in sorted(agg):
    v=agg[k]; print(k, ' '.join(f"{st} {100*(sum(v[st])/len(v[st])-1):+5.1f}%" for st in ('min','pts','reb','ast')), 'n',len(v['min']))
