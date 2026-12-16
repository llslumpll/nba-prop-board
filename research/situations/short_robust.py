"""Stress test of the Dec 16 'shortened last game' UNDER (direction flipped from the hypothesis, so treat as exploratory)."""
from oos_leads import *
from collections import Counter
R=build()
b=dataio.load_box(); bc=b.filter((pl.col('season')==b['season'].max())&pl.col('played')&(pl.col('season_type')!=3)).sort('date')
H=defaultdict(list)
for r in bc.iter_rows(named=True): H[r['player_id']].append((str(r['date']),r['min'] or 0,abs((r['team_score'] or 0)-(r['opp_score'] or 0))))
for x in R:
    h=[q for q in H[x['pid']] if q[0]<x['d']]; x['r']=None
    if len(h)>=5:
        L=h[-20:]; A=sum(q[1] for q in L)/len(L); x['A']=A; x['r']=h[-1][1]/A if A else None; x['bl']=h[-1][2]>=20
        P=[q[1] for q in h[:-1]][-20:]; x['r2']=h[-1][1]/(sum(P)/len(P)) if sum(P) else None
P=[x for x in R if x['priced'] and x['r'] is not None and x['A']>=24]
back=lambda x:(x['since'] is not None and x['since']<=3) or x['missed']>=3
def go(nm,f,ss=None):
    s=[x for x in P if f(x) and (ss is None or x['stat'] in ss)]; print(line(nm,grade(s,'under')),' parts',' '.join(f"{g['edge']:+.1f}({g['n']})" if g else '-' for g in (grade([x for x in s if a<=x['d']<z],'under') for a,z in(('2026','2026-11-17'),('2026-11-17','2026-12-06'),('2026-12-06','2099')))))
for ss,sn in((None,'all'),(('pts',),'pts')):
    for c in(.6,.65,.7,.75,.8,.85): go(f'{sn} last min <= {c:.2f} avg',lambda x:x['r']<=c,ss)
    go(f'{sn} <=.70 excluding games back',lambda x:x['r']<=.7 and not back(x),ss)
    go(f'{sn} <=.70 blowout',lambda x:x['r']<=.7 and x['bl'],ss)
    go(f'{sn} <=.80 blowout',lambda x:x['r']<=.8 and x['bl'],ss)
    go(f'{sn} <=.70 blowout excl. back',lambda x:x['r']<=.7 and x['bl'] and not back(x),ss)
    go(f'{sn} .85-1.15 (normal game)',lambda x:.85<x['r']<1.15,ss)
S=[x for x in P if x['r']<=.7 and x['bl']]
c=defaultdict(lambda:[0,0.]);
for x in S: c[(x['player'],x['d'])][0]+=1; c[(x['player'],x['d'])][1]+=(not x['over'])-x['pu']
print('blowout player-games',len(c),sorted(((round(v[1],1),v[0],k) for k,v in c.items()),reverse=True)[:6])
names={x['player'] for x in R}; K=json.load(open(ROOT+'/data/tipsters/picks.json'))['picks']
key={(x['d'],x['player'],x['stat']) for x in R}; um=Counter(); un=set()
for p in K:
    if p['kind']=='prop' and len(p['legs'])==1:
        l=p['legs'][0]; ok=(p['date'],l['player'],l['stat']) in key; um[ok]+=1
        if l['player'] not in names: un.add(l['player'])
print('tipster legs matched',um,'names never seen',sorted(un)[:25],len(un))
