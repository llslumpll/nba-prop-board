import json,glob,math,sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from datetime import date
b=dataio.load_box()
cur=b['season'].max()
tg=b.filter(pl.col('season')==cur).group_by(['team','date']).agg(pl.len()).sort(['team','date'])
played={}
for r in tg.iter_rows(named=True): played.setdefault(r['team'],set()).add(str(r['date']))
mins={(str(r['date']),r['player_id']):r['min'] for r in b.filter(pl.col('season')==cur).select('date','player_id','min').iter_rows(named=True)}
from datetime import timedelta
R=[]
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        a=r.get('actual')
        if a is None: continue
        d=r['date']; prev=(date.fromisoformat(d)-timedelta(days=1)).isoformat()
        b2b=prev in played.get(r['team'],set())
        mk=r.get('mkt') or {}; src=r.get('line_source')
        if src=='prizepicks' or src not in mk: src=next((k for k in mk if k!='prizepicks'),None)
        m=mk.get(src) if src else None
        pm=r.get('proj_min') or 0
        am=mins.get((d,r['player_id']))
        R.append(dict(d=d,b2b=b2b,stat=r['stat'],pm=pm,am=am,proj=r.get('projected'),a=a,m=m,star=pm>=32))
print('rows',len(R),'b2b',sum(x['b2b'] for x in R))
def rep(name,sub):
    o=[(x['m'][1],x['a']>x['m'][0]) for x in sub if x['m'] and x['m'][1] and not (float(x['m'][0]).is_integer() and x['a']==x['m'][0])]
    n=len(o)
    if n<50: print(name,'n',n); return
    w=sum(h for _,h in o); e=sum(p for p,_ in o); var=sum(p*(1-p) for p,_ in o)
    # minutes
    mm=[(x['am']-x['pm']) for x in sub if x['am'] is not None and x['pm']]
    pe=[(x['a']-x['proj']) for x in sub if x['proj'] is not None]
    print(f"{name:34s} n={n:6d} OVER hit {100*w/n:5.1f}% vs price {100*e/n:5.1f}% diff {100*(w-e)/n:+5.1f} z={(w-e)/math.sqrt(var):+.2f} | min vs proj {sum(mm)/len(mm):+.2f} | stat vs proj {sum(pe)/len(pe):+.2f}")
for star in (None,True):
    for st in (None,'pts','reb','ast','fg3m','pra'):
        sub=[x for x in R if (st is None or x['stat']==st) and (star is None or x['star'])]
        tag=f"{'stars 32+min ' if star else 'all '}{st or 'all stats'}"
        rep(tag+' B2B',[x for x in sub if x['b2b']]); rep(tag+' rested',[x for x in sub if not x['b2b']])

print('\n--- UNDER side at its own price ---')
def rep_u(name,sub):
    o=[(x['m'][2],x['a']<x['m'][0],x) for x in sub if x['m'] and x['m'][2] and not (float(x['m'][0]).is_integer() and x['a']==x['m'][0])]
    n=len(o)
    if n<30: print(name,'n',n); return
    w=sum(h for _,h,_ in o); e=sum(p for p,_,_ in o); var=sum(p*(1-p) for p,_,_ in o)
    u=sum((1/p-1) if h else -1 for p,h,_ in o)
    print(f"{name:40s} n={n:5d} UNDER hit {100*w/n:5.1f}% vs price {100*e/n:5.1f}% diff {100*(w-e)/n:+5.1f} z={(w-e)/math.sqrt(var):+.2f} units {u:+.1f}U")
dates=sorted({x for x in []})
for thr in (30,32,34):
    S=[x for x in R if x['b2b'] and x['pm']>=thr]
    rep_u(f'stars {thr}+ B2B all',S); rep_u(f'stars {thr}+ B2B pts/reb/pra',[x for x in S if x['stat'] in ('pts','reb','pra','pr','pa','ra')])
S=[x for x in R if x['b2b'] and x['pm']>=32]
import itertools
ds=sorted(set(json.load(open(f)) and f[-15:-5] for f in glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')))

mid='2026-11-17'
for nm,f in [('1st half (<Nov 17)',lambda x:x['d']<mid),('2nd half',lambda x:x['d']>=mid)]:
    rep_u('stars 32+ B2B all '+nm,[x for x in S if f(x)])
    rep_u('stars 32+ rested all '+nm,[x for x in R if not x['b2b'] and x['pm']>=32 and f(x)])
# road vs home b2b
