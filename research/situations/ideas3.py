import json,glob,math,sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from collections import defaultdict
b=dataio.load_box(); cur=b['season'].max()
bc=b.filter((pl.col('season')==cur)&pl.col('played'))
# per player season-to-date cumulative by date is costly; use full-season averages (slight look-ahead, only for "who is their key defender")
pav={}
for r in bc.group_by(['player']).agg(pl.col('min').mean(),pl.col('blk').mean(),pl.col('stl').mean(),pl.col('reb').mean(),pl.col('dpos').first(),pl.len()).iter_rows(named=True):
    pav[r['player']]=r
# team pace proxy per game: fga + 0.44 fta + tov - oreb (team totals), season-to-date average
tg=bc.group_by(['team','date']).agg((pl.col('fga').sum()+0.44*pl.col('fta').sum()+pl.col('tov').sum()-pl.col('oreb').sum()).alias('poss')).sort(['team','date'])
tp=defaultdict(list)
for r in tg.iter_rows(named=True): tp[r['team']].append((str(r['date']),r['poss']))
def pace(t,d):
    g=[p for dd,p in tp[t] if dd<d]
    return sum(g)/len(g) if len(g)>=5 else None
rows=[];by_game=defaultdict(dict)
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        by_game[r['game_id']].setdefault(r['team'],r.get('out_ctx') or [])
        rows.append(r)
allp=[]
for (t,d) in set((r['team'],r['date']) for r in rows): pass
P=[pace(t,d) for t in tp for d in ['2026-12-05']]; 
R=[]
for r in rows:
    a=r.get('actual')
    if a is None: continue
    mk=r.get('mkt') or {}; src=r.get('line_source')
    if src=='prizepicks' or src not in mk: src=next((k for k in mk if k!='prizepicks'),None)
    m=mk.get(src) if src else None
    if not m or m[0] is None or not m[1] or not m[2]: continue
    ln=m[0]
    if float(ln).is_integer() and a==ln: continue
    opp_out=by_game[r['game_id']].get(r['opp'],[])
    def isk(n,cond): x=pav.get(n); return bool(x and x['len']>=5 and cond(x))
    rim=any(isk(n,lambda x:x['blk']>=1.3 and x['min']>=22) for n in opp_out)
    stopper=any(isk(n,lambda x:x['stl']>=1.3 and x['min']>=26) for n in opp_out)
    bigout=any(isk(n,lambda x:x['reb']>=8 and x['min']>=24) for n in opp_out)
    starter_out=sum(1 for n in opp_out if isk(n,lambda x:x['min']>=28))
    pa,pb=pace(r['team'],r['date']),pace(r['opp'],r['date'])
    fl,cl=r.get('first_line'),r.get('close_line')
    mv=(cl-fl) if (fl is not None and cl is not None) else None
    s=r.get('snaps') or {}
    po_open=None
    R.append(dict(d=r['date'],stat=r['stat'],pm=r.get('proj_min') or 0,pos=(pav.get(r['player']) or {}).get('dpos'),over=a>ln,po=m[1],pu=m[2],
                  rim=rim,stopper=stopper,bigout=bigout,opp_starters_out=starter_out,gpace=(pa+pb)/2 if pa and pb else None,mv=mv,
                  proj=r.get('projected'),ln=ln))
ps=sorted(x['gpace'] for x in R if x['gpace']); q75=ps[int(.75*len(ps))]; q25=ps[int(.25*len(ps))]
print('props',len(R),'pace q25/q75',round(q25,1),round(q75,1))
mid='2026-11-17'; res=[]
def st(s,side):
    w=sum((x['over'] if side=='over' else not x['over']) for x in s); e=sum((x['po'] if side=='over' else x['pu']) for x in s)
    v=sum(p*(1-p) for p in [(x['po'] if side=='over' else x['pu']) for x in s])
    u=sum(((1/(x['po'] if side=='over' else x['pu'])-1) if (x['over'] if side=='over' else not x['over']) else -1) for x in s)
    return len(s),100*w/len(s),100*e/len(s),(w-e)/math.sqrt(v) if v else 0,u
STATS={'any':None,'pts':('pts',),'reb':('reb',),'ast':('ast',),'fg3m':('fg3m',),'combos':('pra','pr','pa','ra')}
def test(name,f,minn=80):
    for side in ('over','under'):
        for grp,g in (('all',lambda x:True),('stars32',lambda x:x['pm']>=32),('bench<24',lambda x:0<x['pm']<24),('bigs C/PF',lambda x:x['pos'] in ('C','PF'))):
            for sg,ss in STATS.items():
                sub=[x for x in R if f(x) and g(x) and (ss is None or x['stat'] in ss)]
                if len(sub)<minn: continue
                a=[x for x in sub if x['d']<mid]; bb=[x for x in sub if x['d']>=mid]
                if len(a)<30 or len(bb)<30: continue
                n,h,p,z,u=st(sub,side); _,h1,p1,_,_=st(a,side); _,h2,p2,_,_=st(bb,side)
                res.append(dict(z=z,name=name,side=side,grp=grp,sg=sg,n=n,hit=h,price=p,u=u,d1=h1-p1,d2=h2-p2,n1=len(a),n2=len(bb)))
test('opp rim protector out',lambda x:x['rim'])
test('opp perimeter stopper out',lambda x:x['stopper'])
test('opp big rebounder out',lambda x:x['bigout'])
test('opp 2+ starters out',lambda x:x['opp_starters_out']>=2)
test('fast game (top 25% pace)',lambda x:x['gpace'] and x['gpace']>=q75)
test('slow game (bottom 25%)',lambda x:x['gpace'] and x['gpace']<=q25)
test('line moved UP 1+ (open->close)',lambda x:x['mv'] is not None and x['mv']>=1)
test('line moved DOWN 1+',lambda x:x['mv'] is not None and x['mv']<=-1)
test('line moved up 0.5 (pts excl)',lambda x:x['mv'] is not None and 0.5<=x['mv']<1)
test('line moved down 0.5',lambda x:x['mv'] is not None and -1<x['mv']<=-0.5)
test('line unmoved',lambda x:x['mv']==0,200)
pos=[r for r in res if r['d1']>1 and r['d2']>1]; pos.sort(key=lambda r:-r['z'])
print('--- beat the price in BOTH halves ---')
for r in pos[:25]:
    print(f"{r['name']:30s} {r['side']:5s} {r['grp']:9s} {r['sg']:6s} n={r['n']:5d} hit {r['hit']:5.1f}% price {r['price']:5.1f}% z={r['z']:+.2f} units {r['u']:+6.1f} halves {r['d1']:+5.1f}({r['n1']})/{r['d2']:+5.1f}({r['n2']})")
print('cells',len(res))
# line-move summary
for nm,f in (('moved up 1+',lambda x:x['mv'] is not None and x['mv']>=1),('moved down 1+',lambda x:x['mv'] is not None and x['mv']<=-1)):
    for side in ('over','under'):
        sub=[x for x in R if f(x)]; n,h,p,z,u=st(sub,side); print(f"  {nm:14s} {side:5s} n={n} hit {h:.1f}% price {p:.1f}% z={z:+.2f}")
