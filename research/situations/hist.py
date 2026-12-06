import sys,math
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl, numpy as np
from datetime import date
b=dataio.load_box().filter(pl.col('season_type').cast(pl.Utf8).str.contains('(?i)reg|2') | True)
print(b.group_by('season').agg(pl.col('game_id').n_unique()).sort('season'))
tg=(b.group_by(['season','team','date','game_id']).agg(pl.col('opp').first(),pl.col('home').first(),pl.col('team_score').first(),pl.col('opp_score').first(),pl.col('season_type').first()).sort(['season','team','date']))
S={}
for r in tg.iter_rows(named=True): S.setdefault((r['season'],r['team']),[]).append(r)
pos={}
for k,s in S.items():
    for i,g in enumerate(s): pos[(k[0],k[1],g['game_id'])]=i
X=[];meta=[]
for (se,team),s in S.items():
    for i,g in enumerate(s):
        if not g['home'] or i<10: continue
        os_=S.get((se,g['opp']));j=pos.get((se,g['opp'],g['game_id']))
        if os_ is None or j is None or j<10: continue
        def net(ss,ii): 
            gg=ss[max(0,ii-30):ii]; return sum(x['team_score']-x['opp_score'] for x in gg)/len(gg)
        hn,an=net(s,i),net(os_,j)
        d0=date.fromisoformat(str(g['date']))
        def feats(ss,ii):
            prev=ss[ii-1];prev2=ss[ii-2];nxt=ss[ii+1] if ii+1<len(ss) else None
            dd=lambda x:(d0-date.fromisoformat(str(x['date']))).days
            st=0
            for x in reversed(ss[:ii]):
                if x['team_score']>x['opp_score']: st+=1
                else: break
            look=False
            if nxt and (date.fromisoformat(str(nxt['date']))-d0).days<=2:
                o=S.get((se,nxt['opp']));jj=pos.get((se,nxt['opp'],nxt['game_id']))
                if o and jj and jj>=10:
                    w=sum(1 for x in o[:jj] if x['team_score']>x['opp_score'])/jj  # their record entering next game approx
                    look=w>=0.6
            return dict(b2b=dd(prev)==1, in34=dd(prev2)<=3, letdown=prev['team_score']-prev['opp_score']>=15, streak4=st>=4, lookahead=look, rest=dd(prev))
        fh,fa=feats(s,i),feats(os_,j)
        X.append([hn-an]); meta.append(dict(se=se,hw=g['team_score']>g['opp_score'],fh=fh,fa=fa,dnet=hn-an))
X=np.array(X)[:,0]; y=np.array([m['hw'] for m in meta],float)
# fit logistic p=sig(a+b*dnet) by simple Newton
a,bb=0.0,0.1
for _ in range(50):
    p=1/(1+np.exp(-(a+bb*X))); W=p*(1-p)
    g=np.array([np.sum(y-p),np.sum((y-p)*X)]); H=np.array([[np.sum(W),np.sum(W*X)],[np.sum(W*X),np.sum(W*X*X)]])
    a,bb=np.array([a,bb])+np.linalg.solve(H,g)
p=1/(1+np.exp(-(a+bb*X)))
print('games',len(y),'home a',round(a,3),'b',round(bb,4))
# favorite-centric rows
R=[]
for m,ph in zip(meta,p):
    if ph>=0.5: R.append(dict(p=ph,won=m['hw'],f=m['fh'],o=m['fa'],road=False,se=m['se']))
    else: R.append(dict(p=1-ph,won=not m['hw'],f=m['fa'],o=m['fh'],road=True,se=m['se']))
def rep(name,sub):
    n=len(sub)
    if n<30: print(f'{name:30s} n={n}'); return
    w=sum(x['won'] for x in sub); e=sum(x['p'] for x in sub); var=sum(x['p']*(1-x['p']) for x in sub)
    print(f'{name:30s} n={n:5d} fav won {100*w/n:5.1f}% expected {100*e/n:5.1f}% diff {100*(w-e)/n:+5.1f} z={(w-e)/math.sqrt(var):+.2f}')
rep('ALL',R)
for k in ['b2b','in34','letdown','streak4','lookahead']:
    rep(k,[x for x in R if x['f'][k]])
rep('b2b & opp rested 2+',[x for x in R if x['f']['b2b'] and x['o']['rest']>=2])
rep('road fav',[x for x in R if x['road']])
rep('road fav b2b',[x for x in R if x['road'] and x['f']['b2b']])
rep('letdown+lookahead',[x for x in R if x['f']['letdown'] and x['f']['lookahead']])
rep('2+ of b2b/letdown/look/streak',[x for x in R if sum(x['f'][k] for k in ['b2b','letdown','lookahead','streak4'])>=2])
rep('none',[x for x in R if not any(x['f'][k] for k in ['b2b','in34','letdown','streak4','lookahead'])])
for se in sorted({x['se'] for x in R}):
    sub=[x for x in R if x['se']==se]
    print(se, end=' '); rep(' b2b',[x for x in sub if x['f']['b2b']]); print(se,end=' '); rep(' letdown',[x for x in sub if x['f']['letdown']]); print(se,end=' '); rep(' lookahead',[x for x in sub if x['f']['lookahead']]); print(se,end=' ');rep(' b2b&opp rested',[x for x in sub if x['f']['b2b'] and x['o']['rest']>=2])
