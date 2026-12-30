"""New ideas, week of Dec 30 2026. Definitions fixed before looking at results.
A overtime hangover: the team's previous game went to overtime (team minutes > 250) and was 1-2 days ago -> its starters (proj_min >= 28)
  UNDER (extra 5+ minutes of legs, often more for the stars). A2: the player himself logged 40+ minutes in that OT game.
B cold shooter, normal volume: over his last 3 games the player's true shooting (pts / 2(FGA + .44 FTA)) is 6+ points below his
  last-20 average while his FGA stayed >= 90% of normal -> points/pra OVER (shooting luck regresses; volume, which drives the line, is
  intact, but books and the public lean on the recent low points).
C long homestand: the team's 4th+ straight home game -> OVER (routine, own bed; road trips were a dead end, this is the other side).
Passing = beats price in both halves (>+1 each, 30+ each) AND the 3-season box effect has the same sign every season.
Usage: python week_2026_12_30.py"""
from oos_leads import *
from week_2026_12_23 import report
import re
def ts(g):
    d=2*((g['fga'] or 0)+.44*(g['fta'] or 0)); return (g['pts'] or 0)/d if d>0 else None
def flags():
    b=dataio.load_box().filter(pl.col('season_type')!=3); F={}; box=defaultdict(lambda:[0.,0]); cur=b['season'].max()
    for se in sorted(b['season'].unique().to_list()):
        P=b.filter((pl.col('season')==se)&pl.col('played'))
        tg=defaultdict(list)
        for r in P.group_by(['team','game_id','date']).agg(pl.col('home').first(),pl.col('min').sum().alias('tmin')).sort('date').iter_rows(named=True): tg[r['team']].append(r)
        idx={(t,g['game_id']):i for t in tg for i,g in enumerate(tg[t])}
        hist=defaultdict(list)
        for r in P.sort('date').iter_rows(named=True):
            h=hist[r['player_id']]; t,d=r['team'],r['date']; i=idx[(t,r['game_id'])]
            if len(h)>=8 and i>0:
                L=h[-20:]; A={k:sum(x[k] or 0 for x in L)/len(L) for k in('min','pts','reb','ast','fg3m','fga')}
                pv=tg[t][i-1]; gap=(d-pv['date']).days
                ot=pv['tmin'] is not None and pv['tmin']>250 and gap<=2
                mine=[x for x in h if x['game_id']==pv['game_id']]
                t20=[v for v in (ts(x) for x in L) if v is not None]; t3=[v for v in (ts(x) for x in h[-3:]) if v is not None]
                cold=len(t3)==3 and len(t20)>=8 and sum(t3)/3<=sum(t20)/len(t20)-.06 and sum((x['fga'] or 0) for x in h[-3:])/3>=.9*A['fga'] and A['fga']>=8
                k=0
                while i-k>=0 and tg[t][i-k]['home']: k+=1
                f=dict(ot=ot,ot40=ot and bool(mine) and (mine[0]['min'] or 0)>=40,cold=cold,homestand=k>=4)
                if se==cur: F[(r['player_id'],r['game_id'])]=f
                elif len(h)>=10:
                    for kk,v in f.items():
                        if kk=='cold' and A['fga']<8: continue
                        if kk!='cold' and A['min']<28: continue
                        for st in('min','pts','reb','ast','fg3m'):
                            if A[st]>=.8: e=box[(kk,v,st,se)]; e[0]+=(r[st] or 0)/A[st]; e[1]+=1
            h.append(r)
    return F,box
if __name__=='__main__':
    R=build(); F,box=flags(); E={}
    ds=sorted({x['d'] for x in R if x['priced']}); MID=ds[len(ds)//2]; print('season priced',ds[0],'->',ds[-1],'halves split at',MID)
    for x in R: x['f']=F.get((x['pid'],x['gid']),E)
    st=lambda x:x['pm']>=28
    sc=[('under','all',None),('over','all',None),('under','pts',('pts',)),('under','pra',('pra',)),('under','reb',('reb',))]
    print('A overtime hangover (starters)')
    report(R,'ot',lambda x:st(x) and x['f'].get('ot'),sc,box,'ot',MID)
    report(R,'ot40',lambda x:x['f'].get('ot40'),sc[:3],box,'ot40',MID)
    print('B cold shooter, normal volume')
    so=[('over','pts',('pts',)),('over','pra',('pra',)),('over','fg3m',('fg3m',)),('under','pts',('pts',))]
    report(R,'cold',lambda x:x['f'].get('cold'),so,box,'cold',MID)
    print('C homestand game 4+')
    report(R,'home4',lambda x:x['f'].get('homestand'),[('over','all',None),('under','all',None),('over','pts',('pts',))],box,'homestand',MID)
    report(R,'home4st',lambda x:st(x) and x['f'].get('homestand'),[('over','all',None),('over','pts',('pts',))],box,'homestand',MID)
    for k in('ot','ot40','cold','homestand'): print('n priced',k,sum(1 for x in R if x['priced'] and x['f'].get(k)),'games',len({x['gid'] for x in R if x['priced'] and x['f'].get(k)}))
    b=json.load(open(ROOT+'/data/beatnews.json'))['posts']
    k=[p for p in b if p.get('status')=='minutes_limit' or re.search(r'minutes? (restriction|limit)',p['text'],re.I)]
    print('D minutes-limit posts:',len(k),'of',len(b),'posts,',min(p['date'] for p in b),'->',max(p['date'] for p in b))
