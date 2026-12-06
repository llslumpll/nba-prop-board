import sys,json,math
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from collections import defaultdict
from datetime import date
b=dataio.load_box().filter(pl.col('season_type').cast(pl.Utf8)!='3')
STATS=('min','pts','reb','ast','fg3m')
FLAGS=['b2b','in34','opp_b2b','home','opp_rim_out','own_star_out','star_returns','back1_3','hot','cold','opp_bad_d','opp_good_d','altitude','big_fav','big_dog']
eff=defaultdict(lambda: defaultdict(lambda:[0.0,0]))  # (season,tier,flag,val) -> stat -> [sum,n]
recs=[]  # current season records for market comparison
cur=b['season'].max()
for se in sorted(b['season'].unique().to_list()):
    bs=b.filter(pl.col('season')==se)
    P=bs.filter(pl.col('played'))
    # team games
    tg=bs.group_by(['team','game_id','date']).agg(pl.col('opp').first(),pl.col('home').first(),pl.col('team_score').first(),pl.col('opp_score').first()).sort('date')
    tgames=defaultdict(list)
    for r in tg.iter_rows(named=True): tgames[r['team']].append(r)
    tpos={(t,g['game_id']):i for t,gs in tgames.items() for i,g in enumerate(gs)}
    # season averages (identity only)
    av=P.group_by(['player_id','team']).agg(pl.col('blk').mean(),pl.col('min').mean(),pl.col('pts').mean(),pl.len(),pl.col('date').min().alias('a'),pl.col('date').max().alias('z'))
    rims=defaultdict(set); stars=defaultdict(set); span={}
    for r in av.iter_rows(named=True):
        span[(r['player_id'],r['team'])]=(r['a'],r['z'])
        if r['len']>=15 and r['blk']>=1.3 and r['min']>=22: rims[r['team']].add(r['player_id'])
        if r['len']>=15 and r['pts']>=20: stars[r['team']].add(r['player_id'])
    played=defaultdict(set)
    for r in P.select('team','game_id','player_id').iter_rows(): played[(r[0],r[1])].add(r[2])
    def absent(team,gid,gd,pid): a,z=span[(pid,team)]; return pid not in played[(team,gid)] and a<=gd<=z
    # team strength: points allowed / net to date
    def to_date(team,i,key):
        gs=tgames[team][max(0,i-20):i]
        if len(gs)<8: return None
        if key=='allowed': return sum(g['opp_score'] for g in gs)/len(gs)
        return sum(g['team_score']-g['opp_score'] for g in gs)/len(gs)
    # league allowed distribution per date approx: use quantiles over all teams' to-date at the time
    hist=defaultdict(list)
    rows=P.sort('date').select('player_id','team','opp','game_id','date','home',*STATS).iter_rows(named=True)
    allowed_cache={}
    for r in rows:
        h=hist[r['player_id']]
        t,o,gid,gd=r['team'],r['opp'],r['game_id'],r['date']
        if len(h)>=10:
            last=h[-20:]; avg={s:sum((x[s] or 0) for x in last)/len(last) for s in STATS}
            if avg['min']>=20:
                i=tpos.get((t,gid)); j=tpos.get((o,gid))
                if i is None or j is None or i<3 or j<3: h.append(r); continue
                d0=gd; tgs=tgames[t]; ogs=tgames[o]
                dd=lambda a,b_:(a-b_).days
                f={}
                f['b2b']=dd(d0,tgs[i-1]['date'])==1
                f['in34']=dd(d0,tgs[i-2]['date'])<=3
                f['opp_b2b']=dd(d0,ogs[j-1]['date'])==1
                f['home']=bool(r['home'])
                f['opp_rim_out']=any(absent(o,gid,gd,p) for p in rims[o])
                f['own_star_out']=any(p!=r['player_id'] and absent(t,gid,gd,p) for p in stars[t])
                # star teammate returning: star played this game but missed the team's previous 3+ games
                ret=False
                for p in stars[t]:
                    if p==r['player_id'] or p not in played[(t,gid)]: continue
                    prev=tgs[max(0,i-3):i]
                    if len(prev)==3 and all(p not in played[(t,g['game_id'])] for g in prev) and span[(p,t)][0]<prev[0]['date']: ret=True
                f['star_returns']=ret
                # own games back: player missed 3+ team games before his previous-3 window
                myd=[x['date'] for x in h]
                back=False
                for k_ in range(1,4):
                    if len(myd)>k_:
                        a_,b2=myd[-k_-1],myd[-k_] if k_>0 else gd
                        missed=sum(1 for g in tgs[:i] if a_<g['date']<b2)
                        if missed>=3: back=True;break
                    # also gap right before this game
                missed_now=sum(1 for g in tgs[:i] if myd[-1]<g['date']<gd)
                f['back1_3']=back or missed_now>=3
                lp=h[-1]['pts'] or 0
                f['hot']=avg['pts']>=8 and lp>=1.6*avg['pts']
                f['cold']=avg['pts']>=8 and lp<=0.5*avg['pts']
                al=to_date(o,j,'allowed')
                f['opp_bad_d']=al is not None and al>=118
                f['opp_good_d']=al is not None and al<=108
                f['altitude']=(o in ('DEN','UTA','UTAH')) and not r['home']
                nt,no=to_date(t,i,'net'),to_date(o,j,'net')
                gap=(nt-no+(3 if r['home'] else -3)) if nt is not None and no is not None else None
                f['big_fav']=gap is not None and gap>=10
                f['big_dog']=gap is not None and gap<=-10
                tier='34+' if avg['min']>=34 else ('28-34' if avg['min']>=28 else '20-28')
                for fl in FLAGS:
                    for s in STATS:
                        if avg[s]>=(0.8 if s in ('ast','fg3m') else 1):
                            ratio=(r[s] or 0)/avg[s]
                            e=eff[(se,tier,fl,f[fl])][s]; e[0]+=ratio; e[1]+=1
                if se==cur:
                    recs.append(dict(pid=r['player_id'],gid=gid,date=str(gd),avg={s:avg[s] for s in STATS},flags=f,tier=tier))
        h.append(r)
# report: effect = mean ratio(flag True) - mean ratio(flag False), pooled over seasons < cur, and per season sign consistency
out={}
for fl in FLAGS:
    for tier in ('20-28','28-34','34+'):
        line=[]
        for s in STATS:
            per=[]
            for se in sorted({k[0] for k in eff}):
                if se==cur: continue
                T=eff[(se,tier,fl,True)][s]; F=eff[(se,tier,fl,False)][s]
                if T[1]>=60 and F[1]>=60: per.append((T[0]/T[1]-F[0]/F[1],T[1]))
            if per:
                pooled=sum(x*n for x,n in per)/sum(n for _,n in per); cons=all(x>0 for x,_ in per) or all(x<0 for x,_ in per)
                out[(fl,tier,s)]=(pooled,sum(n for _,n in per),cons,[round(100*x,1) for x,_ in per])
for fl in FLAGS:
    print(f"\n{fl}")
    for tier in ('20-28','28-34','34+'):
        cells=[f"{s} {100*out[(fl,tier,s)][0]:+5.1f}%{'*' if out[(fl,tier,s)][2] else ' '}" for s in STATS if (fl,tier,s) in out]
        n=out.get((fl,tier,'pts'),(0,0))[1]
        print(f"  {tier:6s} n={n:6d}  "+'  '.join(cells))
json.dump({'|'.join(map(str,k)):v for k,v in out.items()},open('/tmp/trap/effects.json','w'))
json.dump(recs,open('/tmp/trap/recs_cur.json','w'),default=str)
print('\n* = same sign in all 3 past seasons; numbers = extra % vs the player\'s last-20 average, flag vs no flag')
