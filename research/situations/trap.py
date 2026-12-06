import json,glob,math,sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from datetime import date, timedelta
b=dataio.load_box()
seasons=sorted(b['season'].unique().to_list()); cur=seasons[-1]
tg=(b.filter(pl.col('season')==cur).group_by(['team','date','game_id']).agg(pl.col('opp').first(),pl.col('home').first(),pl.col('team_score').first(),pl.col('opp_score').first()).sort(['team','date']))
sched={}
for r in tg.iter_rows(named=True):
    sched.setdefault(r['team'],[]).append(r)
def idx(team,d):
    s=sched.get(team,[])
    for i,g in enumerate(s):
        if str(g['date'])==d: return s,i
    return s,None
def wpct(team,d):
    s=sched.get(team,[]); w=l=0
    for g in s:
        if str(g['date'])>=d: break
        if g['team_score']>g['opp_score']: w+=1
        else: l+=1
    return (w/(w+l) if w+l else 0.5), w+l
rows=[]
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/team_predictions/*.json')):
    for k,v in json.load(open(f)).items():
        if v.get('market')!='moneyline' or v.get('market_side') is None or not v.get('scores'): continue
        ms=v['market_side']; pick=v['pick']; other=v['away'] if pick==v['home'] else v['home']
        fav,dog,p=(pick,other,ms) if ms>=0.5 else (other,pick,1-ms)
        hs,as_=v['scores']   # [home, away]? check
        rows.append(dict(date=v['date'],home=v['home'],away=v['away'],fav=fav,dog=dog,p=p,final=v['final'],scores=v['scores'],hit=v['hit'],pick=pick))
# determine winner from box (safer)
out=[]
for r in rows:
    s,i=idx(r['fav'],r['date'])
    if i is None: continue
    g=s[i]; won=g['team_score']>g['opp_score']
    d0=date.fromisoformat(r['date'])
    prev=s[i-1] if i>0 else None; prev2=s[i-2] if i>1 else None; nxt=s[i+1] if i+1<len(s) else None
    ds,j=idx(r['dog'],r['date']); dprev=ds[j-1] if j else None
    days=lambda g:(d0-date.fromisoformat(str(g['date']))).days
    f=dict(won=won,p=r['p'],date=r['date'],fav=r['fav'],dog=r['dog'])
    f['road']=not g['home']
    f['b2b']=prev is not None and days(prev)==1
    f['3in4']=prev2 is not None and days(prev2)<=3
    f['dog_rested']=dprev is None or days(dprev)>=2
    f['b2b_vs_rested']=f['b2b'] and f['dog_rested']
    f['letdown']=prev is not None and prev['team_score']-prev['opp_score']>=15
    st=0
    for gg in reversed(s[:i]):
        if gg['team_score']>gg['opp_score']: st+=1
        else: break
    f['streak4']=st>=4
    fw,fn=wpct(r['fav'],r['date']); dw,dn=wpct(r['dog'],r['date'])
    f['vs_bad']=dn>=8 and dw<0.40
    f['dog_hot']=dn>=8 and dw<0.45 and j is not None and sum(1 for gg in ds[max(0,j-5):j] if gg['team_score']>gg['opp_score'])>=3
    look=False
    if nxt and (date.fromisoformat(str(nxt['date']))-d0).days<=2:
        nw,nn=wpct(nxt['opp'],r['date']); look=nn>=8 and nw>=0.6
    f['lookahead']=look
    f['big_fav']=r['p']>=0.75
    out.append(f)
print('season',cur,'games',len(out))
def rep(name,sub):
    n=len(sub)
    if not n: print(f'{name:28s} n=0'); return
    w=sum(x['won'] for x in sub); e=sum(x['p'] for x in sub); var=sum(x['p']*(1-x['p']) for x in sub)
    z=(w-e)/math.sqrt(var) if var else 0
    # units betting the dog at fair no-vig price minus ~4.5% vig approx
    du=sum((x['p']/(1-x['p']))*0.955 if not x['won'] else -1 for x in sub)
    print(f'{name:28s} n={n:4d}  fav won {100*w/n:5.1f}%  priced {100*e/n:5.1f}%  diff {100*(w-e)/n:+5.1f}  z={z:+.2f}  dog flat ~{du:+.1f}U')
rep('ALL favorites',out)
for k in ['road','b2b','3in4','b2b_vs_rested','letdown','streak4','vs_bad','dog_hot','lookahead','big_fav']:
    rep(k,[x for x in out if x[k]]); 
print()
rep('any trap (b2b|letdown|lookahead|dog_hot)',[x for x in out if x['b2b'] or x['letdown'] or x['lookahead'] or x['dog_hot']])
rep('2+ trap factors',[x for x in out if sum([x['b2b'],x['letdown'],x['lookahead'],x['dog_hot'],x['road']])>=2])
rep('no trap factor',[x for x in out if not (x['b2b'] or x['letdown'] or x['lookahead'] or x['dog_hot'])])
# halves
mid=sorted(x['date'] for x in out)[len(out)//2]
for k in ['b2b','letdown','lookahead','dog_hot','road']:
    rep(k+' 1st half',[x for x in out if x[k] and x['date']<mid]); rep(k+' 2nd half',[x for x in out if x[k] and x['date']>=mid])
json.dump(out,open('/tmp/trap/out.json','w'),default=str)
