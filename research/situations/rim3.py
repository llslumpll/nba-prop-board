import sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import dataio, polars as pl
from collections import defaultdict
b=dataio.load_box().filter(pl.col('season_type').cast(pl.Utf8)!='3')
out=defaultdict(lambda: defaultdict(list))
for se in sorted(b['season'].unique().to_list()):
    bs=b.filter(pl.col('season')==se)
    pl_=bs.filter(pl.col('played'))
    av=pl_.group_by(['player_id','team']).agg(pl.col('blk').mean(),pl.col('min').mean(),pl.len())
    rims=defaultdict(set)
    for r in av.iter_rows(named=True):
        if r['len']>=15 and r['blk']>=1.3 and r['min']>=22: rims[r['team']].add(r['player_id'])
    # who played per team-game
    played=defaultdict(set); games=set()
    for r in pl_.select('team','game_id','player_id').iter_rows(): played[(r[0],r[1])].add(r[2]); games.add((r[0],r[1]))
    # team dates in which rim protector was on team (between first and last game) – approximate: absent if not in played set and team had that player during season
    first_last={}
    for r in pl_.group_by(['player_id','team']).agg(pl.col('date').min().alias('a'),pl.col('date').max().alias('z')).iter_rows(named=True): first_last[(r['player_id'],r['team'])]=(r['a'],r['z'])
    gdate={(r[0],r[1]):r[2] for r in bs.select('team','game_id','date').unique().iter_rows()}
    rows=pl_.sort('date').select('player_id','team','opp','game_id','date','min','pts','reb','ast','fg3m').iter_rows(named=True)
    hist=defaultdict(list)
    for r in rows:
        h=hist[r['player_id']]
        if len(h)>=10 and (sum(x['min'] or 0 for x in h[-20:])/len(h[-20:]))>=20:
            opp=r['opp']; gd=r['date']
            missing=[p for p in rims[opp] if p not in played.get((opp,r['game_id']),set()) and first_last[(p,opp)][0]<=gd<=first_last[(p,opp)][1]]
            key='rim_out' if missing else ('rim_in' if rims[opp] else 'no_rim')
            for st in ('pts','reb','ast','fg3m'):
                avg=sum(x[st] or 0 for x in h[-20:])/len(h[-20:])
                if avg>0.5: out[(se,key)][st].append((r[st] or 0)/avg)
        h.append(r)
for k in sorted(out):
    v=out[k]; print(k, ' '.join(f"{st} {100*(sum(v[st])/len(v[st])-1):+5.1f}%" for st in ('pts','reb','ast','fg3m')),'n',len(v['pts']))
