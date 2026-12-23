"""New ideas, week of Dec 23 2026. Definitions fixed before looking at results.
A big spread: starters (proj_min >= 28) on a 10+ point favorite -> UNDER (blowouts cut their minutes); starters on a 10+ point
  underdog -> UNDER too (they get pulled when it's out of hand). Priced test uses the closing spread (market_margin, home margin)
  from data/team_predictions. 3-season box proxy (no old spreads): rating gap = team's last-15 avg margin minus opponent's, >= +8 / <= -8.
B rematch: the two teams also met in the team's previous game, or within the last 7 days -> UNDER (defenses adjust, familiarity).
C early tip: tip before 21:00 UTC (before 4 pm ET; weekend matinees) -> UNDER (body clock, no normal shootaround day).
  No tip times in old box scores, so there is no 3-season check: C cannot pass the rule, reported for information only.
D minutes-limit posts in data/beatnews.json: counted only (too few posts to grade).
Passing = beats price in both halves (>+1 each, 30+ each) AND the 3-season box effect has the same sign every season.
Usage: python week_2026_12_23.py"""
from oos_leads import *
import re
def flags():
    b=dataio.load_box().filter(pl.col('season_type')!=3); F={}; box=defaultdict(lambda:[0.,0]); cur=b['season'].max()
    for se in sorted(b['season'].unique().to_list()):
        P=b.filter((pl.col('season')==se)&pl.col('played'))
        tg=defaultdict(list)
        for r in P.group_by(['team','opp','game_id','date']).agg(pl.col('team_score').first(),pl.col('opp_score').first()).sort('date').iter_rows(named=True): tg[r['team']].append(r)
        idx={(t,g['game_id']):i for t in tg for i,g in enumerate(tg[t])}
        def rating(t,i):
            g=tg[t][max(0,i-15):i]; return sum((x['team_score'] or 0)-(x['opp_score'] or 0) for x in g)/len(g) if len(g)>=8 else None
        hist=defaultdict(list)
        for r in P.sort('date').iter_rows(named=True):
            h=hist[r['player_id']]; t,o,d=r['team'],r['opp'],r['date']; i=idx[(t,r['game_id'])]
            if len(h)>=5 and i>0:
                L=h[-20:]; A={k:sum(x[k] or 0 for x in L)/len(L) for k in('min','pts','reb','ast','fg3m')}
                j=idx.get((o,r['game_id'])); ra,rb=rating(t,i),(rating(o,j) if j is not None else None)
                gap=(ra-rb) if ra is not None and rb is not None else None
                pv=tg[t][i-1]; wk=[g for g in tg[t][:i] if (d-g['date']).days<=7]
                f=dict(fav=gap is not None and gap>=8,dog=gap is not None and gap<=-8,
                       rematch=pv['opp']==o or any(g['opp']==o for g in wk))
                if se==cur: F[(r['player_id'],r['game_id'])]=f
                elif len(h)>=10 and A['min']>=28:
                    for k,v in f.items():
                        for st in('min','pts','reb','ast','fg3m'):
                            if A[st]>=.8: e=box[(k,v,st,se)]; e[0]+=(r[st] or 0)/A[st]; e[1]+=1
            h.append(r)
    return F,box
def report(R,nm,f,combos,box,key,MID):
    for side,sn,ss in combos:
        s=[x for x in R if x['priced'] and f(x) and (ss is None or x['stat'] in ss)]
        g=grade(s,side); a=grade([x for x in s if x['d']<MID],side); c=grade([x for x in s if x['d']>=MID],side)
        if not g or not a or not c: print(f"{nm:30s}{side} {sn}: n={g['n'] if g else 0} one half empty"); continue
        ok=min(a['edge'],c['edge'])>1 and min(a['n'],c['n'])>=30; bx=''
        if box is not None:
            st=ss[0] if ss and ss[0] in('pts','reb','ast','fg3m') else 'pts'; e=[]
            for k2 in ('min',st):
                e=[]
                for se in(2024,2025,2026):
                    T,N=box[(key,True,k2,se)],box[(key,False,k2,se)]; e.append(100*(T[0]/T[1]-N[0]/N[1]) if T[1]>50 else float('nan'))
                sg=1 if side=='over' else -1
                bx+=f" | box {k2} "+'/'.join(f'{v:+.1f}%' for v in e)+(' SAME' if all(v*sg>0 for v in e) else ' no')
        print(line(f'{nm} {side} {sn}',g),f"halves {a['edge']:+.1f}({a['n']})/{c['edge']:+.1f}({c['n']})",'BOTH' if ok else '',bx)
if __name__=='__main__':
    R=build(); F,box=flags(); E={}
    ds=sorted({x['d'] for x in R if x['priced']}); MID=ds[len(ds)//2]; print('season priced',ds[0],'->',ds[-1],'halves split at',MID)
    mm={}
    for fn in glob.glob(ROOT+'/data/team_predictions/*.json'):
        for v in json.load(open(fn)).values():
            if v['market']=='moneyline' and v.get('market_margin') is not None: mm[v['game_id']]=(v['home'],v['market_margin'])
    for x in R:
        x['f']=F.get((x['pid'],x['gid']),E); h=mm.get(x['gid'])
        x['spr']=None if not h else (h[1] if x['team']==h[0] else -h[1])
        tu=x['raw'].get('tip_utc'); x['early']=bool(tu) and int(tu[11:13])<21 and int(tu[11:13])>=12
    st=lambda x:x['pm']>=28
    sc=[('under','all',None),('over','all',None),('under','pts',('pts',)),('under','pra',('pra',)),('under','reb',('reb',)),('under','ast',('ast',))]
    print('A big spread (priced: closing spread; box: rating gap)')
    report(R,'fav10',lambda x:st(x) and x['spr'] is not None and x['spr']>=10,sc,box,'fav',MID)
    report(R,'dog10',lambda x:st(x) and x['spr'] is not None and x['spr']<=-10,sc,box,'dog',MID)
    report(R,'fav7',lambda x:st(x) and x['spr'] is not None and x['spr']>=7,sc[:3],box,'fav',MID)
    print('B rematch')
    report(R,'rematch',lambda x:st(x) and x['f'].get('rematch'),sc,box,'rematch',MID)
    report(R,'rematch_all',lambda x:x['f'].get('rematch'),sc[:3],None,'rematch',MID)
    print('C early tip (no box check possible)')
    report(R,'early',lambda x:x['early'],sc,None,None,MID)
    print('n flagged: fav10',sum(1 for x in R if x['priced'] and st(x) and (x['spr'] or 0)>=10),'rematch',sum(1 for x in R if x['priced'] and x['f'].get('rematch')),'early',sum(1 for x in R if x['priced'] and x['early']))
    b=json.load(open(ROOT+'/data/beatnews.json'))['posts']
    k=[p for p in b if p.get('status')=='minutes_limit' or re.search(r'minutes? (restriction|limit)',p['text'],re.I)]
    print('D minutes-limit posts:',len(k),'of',len(b),'posts,',min(p['date'] for p in b),'->',max(p['date'] for p in b))
