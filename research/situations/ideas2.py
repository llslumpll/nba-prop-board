import json,glob,math,sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from datetime import date, timedelta
from collections import defaultdict
b=dataio.load_box()
cur=b['season'].max()
bc=b.filter(pl.col('season')==cur)
# team game dates
tdates=defaultdict(list)
for r in bc.group_by(['team','date']).agg(pl.len()).sort('date').iter_rows(named=True): tdates[r['team']].append(str(r['date']))
# player history (played games) this season
ph=defaultdict(list)
for r in bc.filter(pl.col('played')).sort('date').iter_rows(named=True):
    ph[r['player_id']].append(dict(d=str(r['date']),team=r['team'],min=r['min'] or 0,pts=r['pts'],reb=r['reb'],ast=r['ast'],fg3m=r['fg3m']))
STAT={'pts':lambda g:g['pts'],'reb':lambda g:g['reb'],'ast':lambda g:g['ast'],'fg3m':lambda g:g['fg3m'],'pra':lambda g:g['pts']+g['reb']+g['ast'],'pr':lambda g:g['pts']+g['reb'],'pa':lambda g:g['pts']+g['ast'],'ra':lambda g:g['reb']+g['ast']}
# team stars by date: players averaging 20+ pts in prior games
R=[]
rows_by_team_date=defaultdict(list)
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        a=r.get('actual')
        if a is None or r['stat'] not in STAT: continue
        mk=r.get('mkt') or {}; src=r.get('line_source')
        if src=='prizepicks' or src not in mk: src=next((k for k in mk if k!='prizepicks'),None)
        m=mk.get(src) if src else None
        if not m or m[0] is None or not m[1] or not m[2]: continue
        ln=m[0]
        if float(ln).is_integer() and a==ln: continue
        d=r['date']; pid=r['player_id']; t=r['team']
        hist=[g for g in ph.get(pid,[]) if g['d']<d]
        if len(hist)<5: continue
        f_=STAT[r['stat']]
        seas=sum(f_(g) for g in hist)/len(hist); l5=sum(f_(g) for g in hist[-5:])/5; last=f_(hist[-1])
        mseas=sum(g['min'] for g in hist)/len(hist); m3=sum(g['min'] for g in hist[-3:])/3
        # missed team games before this one
        td=[x for x in tdates[t] if x<d]; lastp=hist[-1]['d']
        missed=sum(1 for x in td if x>lastp)
        # games since return (count of played games after a 3+ miss gap)
        gaps=0; since=None
        for i in range(len(hist)-1,0,-1):
            ms=sum(1 for x in tdates[hist[i]['team']] if hist[i-1]['d']<x<hist[i]['d'])
            if ms>=3: since=len(hist)-i; break
        tip=r.get('tip_utc') or ''
        try: hr=int(tip[11:13])
        except: hr=None
        x=dict(d=d,pid=pid,team=t,gid=r['game_id'],stat=r['stat'],pm=r.get('proj_min') or 0,over=a>ln,po=m[1],pu=m[2],ln=ln,
               seas=seas,l5=l5,last=last,mseas=mseas,m3=m3,missed=missed,since=since,early=hr is not None and hr<22,  # tip before 5pm ET
               proj=r.get('projected'))
        R.append(x); rows_by_team_date[(t,d)].append(x)
# teammate star returning: on this team/date, a player with season avg pts >= 20 who missed 3+ previous team games
star_ret=set()
for (t,d),xs in rows_by_team_date.items():
    for x in xs:
        if x['stat']=='pts' and x['missed']>=3 and x['seas']>=18: star_ret.add((t,d,x['pid']))
for x in R:
    x['mate_back']=any(k[0]==x['team'] and k[1]==x['d'] and k[2]!=x['pid'] for k in star_ret)
print('props',len(R))
mid='2026-11-17'
res=[]
def st(s,side):
    w=sum((x['over'] if side=='over' else not x['over']) for x in s); e=sum((x['po'] if side=='over' else x['pu']) for x in s)
    v=sum(p*(1-p) for p in [(x['po'] if side=='over' else x['pu']) for x in s])
    u=sum(((1/(x['po'] if side=='over' else x['pu'])-1) if (x['over'] if side=='over' else not x['over']) else -1) for x in s)
    return len(s),100*w/len(s),100*e/len(s),(w-e)/math.sqrt(v) if v else 0,u
def test(name,f,minn=80):
    for side in ('over','under'):
        for grp,g in (('all',lambda x:True),('stars32',lambda x:x['pm']>=32),('bench<24',lambda x:0<x['pm']<24)):
            for sg,sf in (('any',lambda x:True),('pts/reb/pra',lambda x:x['stat'] in ('pts','reb','pra','pr')),('ast/3pm',lambda x:x['stat'] in ('ast','fg3m'))):
                sub=[x for x in R if f(x) and g(x) and sf(x)]
                if len(sub)<minn: continue
                a=[x for x in sub if x['d']<mid]; bb=[x for x in sub if x['d']>=mid]
                if len(a)<30 or len(bb)<30: continue
                n,h,p,z,u=st(sub,side); _,h1,p1,_,_=st(a,side); _,h2,p2,_,_=st(bb,side)
                res.append(dict(z=z,name=name,side=side,grp=grp,sg=sg,n=n,hit=h,price=p,u=u,d1=h1-p1,d2=h2-p2,n1=len(a),n2=len(bb)))
test('first game back (missed 3+)',lambda x:x['missed']>=3,40)
test('games 1-3 back from 3+ miss',lambda x:x['since'] is not None and x['since']<=3,60)
test('star teammate returning',lambda x:x['mate_back'],60)
test('minutes up: last3 >= season+4',lambda x:x['m3']>=x['mseas']+4)
test('minutes down: last3 <= season-4',lambda x:x['m3']<=x['mseas']-4)
test('slump: line < season avg -15%',lambda x:x['seas']>0 and x['ln']<0.85*x['seas'])
test('hot: line > season avg +15%',lambda x:x['seas']>0 and x['ln']>1.15*x['seas'])
test('last game huge (>=1.6x avg)',lambda x:x['seas']>2 and x['last']>=1.6*x['seas'])
test('last game dud (<=0.5x avg)',lambda x:x['seas']>2 and x['last']<=0.5*x['seas'])
test('L5 well above season (+25%)',lambda x:x['seas']>2 and x['l5']>=1.25*x['seas'])
test('L5 well below season (-25%)',lambda x:x['seas']>2 and x['l5']<=0.75*x['seas'])
test('early tip (before 5pm ET)',lambda x:x['early'])
test('line far above our proj (+15%)',lambda x:x['proj'] and x['ln']>1.15*x['proj'])
test('line far below our proj (-15%)',lambda x:x['proj'] and x['ln']<0.85*x['proj'])
pos=[r for r in res if r['d1']>1 and r['d2']>1]; pos.sort(key=lambda r:-r['z'])
print('--- beat the price in BOTH halves (>+1 each) ---')
for r in pos[:30]:
    print(f"{r['name']:32s} {r['side']:5s} {r['grp']:8s} {r['sg']:11s} n={r['n']:5d} hit {r['hit']:5.1f}% price {r['price']:5.1f}% z={r['z']:+.2f} units {r['u']:+6.1f} halves {r['d1']:+5.1f}({r['n1']})/{r['d2']:+5.1f}({r['n2']})")
print('cells tested',len(res))
json.dump(res,open('/tmp/trap/ideas2_res.json','w'))
