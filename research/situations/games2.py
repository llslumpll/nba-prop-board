import json,glob,math,sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from datetime import date
from collections import defaultdict
b=dataio.load_box(); cur=b['season'].max()
td=defaultdict(list)
for r in b.filter(pl.col('season')==cur).group_by(['team','date']).agg(pl.len()).sort('date').iter_rows(named=True): td[r['team']].append(str(r['date']))
def tired(t,d):
    g=[x for x in td[t] if x<d]
    if not g: return False,False,None
    d0=date.fromisoformat(d); rd=(d0-date.fromisoformat(g[-1])).days
    return rd==1, len(g)>=2 and (d0-date.fromisoformat(g[-2])).days<=3, rd
G=[]
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/team_predictions/*.json')):
    for v in json.load(open(f)).values():
        if v.get('hit') is None or v['market'] not in ('total','spread') or v.get('close_line') is None: continue
        be=v.get('break_even'); bo=v.get('be_other')
        if not be or not bo: continue
        hb,hi,hr=tired(v['home'],v['date']); ab,ai,ar=tired(v['away'],v['date'])
        hs,as_=v['scores'][0],v['scores'][1]
        if v['market']=='total':
            tot=hs+as_; ln=v['close_line']
            if tot==ln: continue
            over=tot>ln
            po,pu=(be,bo) if v['pick']=='OVER' else (bo,be)
            G.append(dict(m='total',d=v['date'],over=over,po=po,pu=pu,hb=hb,ab=ab,hi=hi,ai=ai,hr=hr,ar=ar,ln=ln))
        else:
            # pick team spread: close_line for pick; did pick cover = hit
            G.append(dict(m='spread',d=v['date'],pick=v['pick'],home=v['home'],away=v['away'],line=v['close_line'],hit=v['hit'],be=be,bo=bo,hb=hb,ab=ab,hi=hi,ai=ai,hr=hr,ar=ar))
mid='2026-11-17'
def rep(name,sub,side):
    if len(sub)<20: print(name,side,'n',len(sub)); return
    w=sum((x['over'] if side=='over' else not x['over']) for x in sub); e=sum((x['po'] if side=='over' else x['pu']) for x in sub)
    u=sum(((1/(x['po'] if side=='over' else x['pu'])-1) if (x['over'] if side=='over' else not x['over']) else -1) for x in sub)
    a=[x for x in sub if x['d']<mid]; c=[x for x in sub if x['d']>=mid]
    dd=lambda s:100*(sum((x['over'] if side=='over' else not x['over']) for x in s)-sum((x['po'] if side=='over' else x['pu']) for x in s))/max(1,len(s))
    print(f"TOTAL {name:34s} {side:5s} n={len(sub):4d} hit {100*w/len(sub):5.1f}% price {100*e/len(sub):5.1f}% units {u:+5.1f} halves {dd(a):+5.1f}({len(a)})/{dd(c):+5.1f}({len(c)})")
T=[x for x in G if x['m']=='total']
for side in ('over','under'):
    rep('all games',T,side)
    rep('both teams on B2B',[x for x in T if x['hb'] and x['ab']],side)
    rep('either team on B2B',[x for x in T if x['hb'] or x['ab']],side)
    rep('either 3-in-4',[x for x in T if x['hi'] or x['ai']],side)
    rep('both rested 2+ days',[x for x in T if (x['hr'] or 0)>=2 and (x['ar'] or 0)>=2],side)
    rep('high line 235+',[x for x in T if x['ln']>=235],side)
    rep('low line <=215',[x for x in T if x['ln']<=215],side)
# spreads: bet team that is rested vs B2B opponent
S=[x for x in G if x['m']=='spread']
def srep(name,rows):
    # rows: list of (won_bool, price)
    if len(rows)<20: print('SPREAD',name,'n',len(rows)); return
    w=sum(h for h,_,_ in rows); e=sum(p for _,p,_ in rows); u=sum((1/p-1) if h else -1 for h,p,_ in rows)
    a=[r for r in rows if r[2]<mid]; c=[r for r in rows if r[2]>=mid]
    dd=lambda s:100*(sum(h for h,_,_ in s)-sum(p for _,p,_ in s))/max(1,len(s))
    print(f"SPREAD {name:36s} n={len(rows):4d} cover {100*w/len(rows):5.1f}% price {100*e/len(rows):5.1f}% units {u:+5.1f} halves {dd(a):+5.1f}/{dd(c):+5.1f}")
def side_rows(cond):
    out=[]
    for x in S:
        for team in (x['home'],x['away']):
            if not cond(x,team): continue
            if team==x['pick']: out.append((x['hit'],x['be'],x['d']))
            else: out.append((not x['hit'],x['bo'],x['d']))
    return out
srep('rested team vs B2B opponent',side_rows(lambda x,t:(x['hb'] if t==x['away'] else x['ab']) and not (x['hb'] if t==x['home'] else x['ab'])))
srep('B2B team vs rested opponent',side_rows(lambda x,t:(x['hb'] if t==x['home'] else x['ab']) and not (x['ab'] if t==x['home'] else x['hb'])))
srep('home team',side_rows(lambda x,t:t==x['home']))
srep('away team on 3-in-4',side_rows(lambda x,t:t==x['away'] and x['ai']))
