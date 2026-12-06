import json,glob,math,sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from collections import defaultdict
from datetime import date
b=dataio.load_box(); cur=b['season'].max()
bc=b.filter((pl.col('season')==cur)&pl.col('played'))
pav={r['player']:r for r in bc.group_by('player').agg(pl.col('min').mean(),pl.col('pts').mean(),pl.col('ast').mean(),pl.col('reb').mean(),pl.col('blk').mean(),pl.col('dpos').first(),pl.len()).iter_rows(named=True)}
td=defaultdict(list)
for r in bc.group_by(['team','date']).agg(pl.len()).sort('date').iter_rows(named=True): td[r['team']].append(str(r['date']))
gl={}
for f in glob.glob('/home/claude/nba-prop-board/data/team_predictions/*.json'):
    for v in json.load(open(f)).values():
        if v['market']=='total' and v.get('close_line'): gl[v['game_id']]=v['close_line']
rows=[];outs=defaultdict(dict)
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        outs[r['game_id']].setdefault(r['team'],r.get('out_ctx') or []); rows.append(r)
def k(n,c): x=pav.get(n); return bool(x and x['len']>=5 and c(x))
R=[]
for r in rows:
    a=r.get('actual')
    if a is None: continue
    mk=r.get('mkt') or {}; src=r.get('line_source')
    if src=='prizepicks' or src not in mk: src=next((q for q in mk if q!='prizepicks'),None)
    m=mk.get(src) if src else None
    if not m or m[0] is None or not m[1] or not m[2]: continue
    ln=m[0]
    if float(ln).is_integer() and a==ln: continue
    own=outs[r['game_id']].get(r['team'],[]); opp=outs[r['game_id']].get(r['opp'],[])
    d=r['date']; g=[x for x in td[r['team']] if x<d]; d0=date.fromisoformat(d)
    tired=bool(g) and ((d0-date.fromisoformat(g[-1])).days==1 or (len(g)>=2 and (d0-date.fromisoformat(g[-2])).days<=3))
    R.append(dict(d=d,stat=r['stat'],pm=r.get('proj_min') or 0,pos=(pav.get(r['player']) or {}).get('dpos'),over=a>ln,po=m[1],pu=m[2],
        star_out=any(k(n,lambda x:x['pts']>=20) for n in own),pg_out=any(k(n,lambda x:x['ast']>=6) for n in own),big_out=any(k(n,lambda x:x['reb']>=8 and x['min']>=24) for n in own),
        rim_out=any(k(n,lambda x:x['blk']>=1.3 and x['min']>=22) for n in opp),tired=tired,tot=gl.get(r['game_id'])))
mid='2026-11-17'
def show(name,sub,side):
    if len(sub)<40: print(f"{name:58s} n={len(sub)}"); return
    w=sum((x['over'] if side=='over' else not x['over']) for x in sub); e=sum((x['po'] if side=='over' else x['pu']) for x in sub)
    v=sum(p*(1-p) for p in [(x['po'] if side=='over' else x['pu']) for x in sub])
    u=sum(((1/(x['po'] if side=='over' else x['pu'])-1) if (x['over'] if side=='over' else not x['over']) else -1) for x in sub)
    a=[x for x in sub if x['d']<mid]; c=[x for x in sub if x['d']>=mid]
    dd=lambda s:100*(sum((x['over'] if side=='over' else not x['over']) for x in s)-sum((x['po'] if side=='over' else x['pu']) for x in s))/max(1,len(s))
    print(f"{name:58s} n={len(sub):5d} hit {100*w/len(sub):5.1f}% price {100*e/len(sub):5.1f}% z={(w-e)/math.sqrt(v):+.2f} units {u:+6.1f} halves {dd(a):+5.1f}/{dd(c):+5.1f}")
print('-- usage vacuum (own teammate out) --')
for nm,f in (('20+ ppg teammate out',lambda x:x['star_out']),('6+ apg teammate out',lambda x:x['pg_out']),('8+ rpg big teammate out',lambda x:x['big_out'])):
    for side in ('over','under'):
        show(f'{nm} | all {side}',[x for x in R if f(x)],side)
    show(f'{nm} | stars32 over',[x for x in R if f(x) and x['pm']>=32],'over')
    show(f'{nm} | bench<24 over',[x for x in R if f(x) and 0<x['pm']<24],'over')
show('6+ apg teammate out | ast over',[x for x in R if x['pg_out'] and x['stat']=='ast'],'over')
show('8+ rpg big out | reb over',[x for x in R if x['big_out'] and x['stat']=='reb'],'over')
show('20+ ppg out | pts over',[x for x in R if x['star_out'] and x['stat']=='pts'],'over')
print('-- combos --')
show('rim out + total 230+ | over',[x for x in R if x['rim_out'] and x['tot'] and x['tot']>=230],'over')
show('rim out + star teammate out | over',[x for x in R if x['rim_out'] and x['star_out']],'over')
show('rim out + stars32 | over',[x for x in R if x['rim_out'] and x['pm']>=32],'over')
show('rim out + NOT tired | over',[x for x in R if x['rim_out'] and not x['tired']],'over')
show('rim out + tired | over',[x for x in R if x['rim_out'] and x['tired']],'over')
show('tired star 34+ + opp rim playing | p/r/pra under',[x for x in R if x['tired'] and x['pm']>=34 and not x['rim_out'] and x['stat'] in ('pts','reb','pra','pr')],'under')
show('tired star 34+ + opp rim OUT | p/r/pra under',[x for x in R if x['tired'] and x['pm']>=34 and x['rim_out'] and x['stat'] in ('pts','reb','pra','pr')],'under')
