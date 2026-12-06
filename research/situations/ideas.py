import json,glob,math,sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from datetime import date, timedelta
b=dataio.load_box()
cur=b['season'].max()
tg=b.group_by(['season','team','date']).agg(pl.col('home').first(),pl.col('opp').first()).sort(['season','team','date'])
games={}
for r in tg.filter(pl.col('season')==cur).iter_rows(named=True): games.setdefault(r['team'],[]).append((str(r['date']),r['home']))
def rest(team,d):
    g=[x for x in games.get(team,[]) if x[0]<d]
    if not g: return None,0,False
    rd=(date.fromisoformat(d)-date.fromisoformat(g[-1][0])).days
    awayrun=0
    for x in reversed(g):
        if not x[1]: awayrun+=1
        else: break
    in34=len(g)>=2 and (date.fromisoformat(d)-date.fromisoformat(g[-2][0])).days<=3
    return rd,awayrun,in34
# player's past teams (prior seasons) for revenge
pt={}
for r in b.filter(pl.col('season')<cur).group_by(['player_id','team']).agg(pl.len()).iter_rows(named=True):
    if r['len']>=20: pt.setdefault(r['player_id'],set()).add(r['team'])
# game spreads/totals
gl={}
for f in glob.glob('/home/claude/nba-prop-board/data/team_predictions/*.json'):
    for v in json.load(open(f)).values():
        gid=v['game_id']; e=gl.setdefault(gid,{})
        if v['market']=='spread' and v.get('close_line') is not None:
            # line for pick team
            e['spread']=(v['pick'],v['close_line'])
        if v['market']=='total' and v.get('close_line') is not None: e['total']=v['close_line']
R=[]
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        a=r.get('actual')
        if a is None: continue
        mk=r.get('mkt') or {}; src=r.get('line_source')
        if src=='prizepicks' or src not in mk: src=next((k for k in mk if k!='prizepicks'),None)
        m=mk.get(src) if src else None
        if not m or m[0] is None or not m[1] or not m[2]: continue
        ln=m[0]
        if float(ln).is_integer() and a==ln: continue
        d=r['date']; t=r['team']; o=r['opp']
        rd,ar,in34=rest(t,d); ord_,_,oin34=rest(o,d)
        e=gl.get(r['game_id'],{})
        sp=None
        if 'spread' in e:
            pk,l=e['spread']; sp=l if pk==t else -l   # player's team spread (negative = favored)
        x=dict(d=d,stat=r['stat'],pm=r.get('proj_min') or 0,over=a>ln,po=m[1],pu=m[2],
               b2b=rd==1,orest=ord_,ob2b=ord_==1,rest3=(rd or 0)>=3,in34=in34,awayrun=ar,home=r.get('home'),
               alt=(o in ('DEN','UTA') and not r.get('home')),revenge=o in pt.get(r['player_id'],set()) and t not in pt.get(r['player_id'],set()),
               sp=sp,tot=e.get('total'))
        R.append(x)
print('props',len(R))
mid='2026-11-17'
res=[]
def test(name,f):
    for side in ('over','under'):
        for grp,g in (('all',lambda x:True),('stars32',lambda x:x['pm']>=32),('bench<24',lambda x:0<x['pm']<24)):
            for sg,sf in (('any',lambda x:True),('pts/reb/pra',lambda x:x['stat'] in ('pts','reb','pra','pr'))):
                sub=[x for x in R if f(x) and g(x) and sf(x)]
                if len(sub)<120: continue
                def st(s):
                    w=sum((x['over'] if side=='over' else not x['over']) for x in s); e=sum((x['po'] if side=='over' else x['pu']) for x in s)
                    v=sum(p*(1-p) for p in [(x['po'] if side=='over' else x['pu']) for x in s])
                    u=sum(((1/(x['po'] if side=='over' else x['pu'])-1) if (x['over'] if side=='over' else not x['over']) else -1) for x in s)
                    return len(s),100*(w-e)/len(s),(w-e)/math.sqrt(v),u
                n,dd,z,u=st(sub); a=[x for x in sub if x['d']<mid]; bb=[x for x in sub if x['d']>=mid]
                if len(a)<40 or len(bb)<40: continue
                n1,d1,_,_=st(a); n2,d2,_,_=st(bb)
                res.append((z,name,side,grp,sg,n,dd,u,d1,d2,n1,n2))
test('own B2B',lambda x:x['b2b'])
test('own 3-in-4',lambda x:x['in34'])
test('own rest 3+ days',lambda x:x['rest3'])
test('opp on B2B',lambda x:x['ob2b'])
test('opp B2B & own rested',lambda x:x['ob2b'] and not x['b2b'])
test('road trip 3+ away',lambda x:x['awayrun']>=3 and not x['home'])
test('at altitude DEN/UTA',lambda x:x['alt'])
test('revenge (vs old team)',lambda x:x['revenge'])
test('big fav (spread <= -10)',lambda x:x['sp'] is not None and x['sp']<=-10)
test('big dog (spread >= +10)',lambda x:x['sp'] is not None and x['sp']>=10)
test('close game (|spread|<=3)',lambda x:x['sp'] is not None and abs(x['sp'])<=3)
test('high total 235+',lambda x:x['tot'] is not None and x['tot']>=235)
test('low total <=215',lambda x:x['tot'] is not None and x['tot']<=215)
res.sort(key=lambda r:-abs(r[0]))
print('ALL rows baseline over:',)
for r in res[:40]:
    z,name,side,grp,sg,n,dd,u,d1,d2,n1,n2=r
    flag='BOTH' if (d1>0)==(d2>0) and abs(d1)>=2 and abs(d2)>=2 else ''
    print(f"{name:26s} {side:5s} {grp:8s} {sg:11s} n={n:5d} diff {dd:+5.1f} z={z:+.2f} units {u:+6.1f}  halves {d1:+5.1f}({n1})/{d2:+5.1f}({n2}) {flag}")
json.dump(res,open('/tmp/trap/ideas_res.json','w'))
