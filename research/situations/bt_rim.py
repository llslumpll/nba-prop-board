import sys
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import polars as pl, dataio, model, tune, backtest, live
from collections import defaultdict
box=dataio.load_box()
p0=model.Params()
try:
    ov=tune.overrides(); p0=tune.apply(p0,ov)
except Exception as e: print('no overrides',e)
W=tune._windows(box); tg=tune._targets(box,W)
reg=box.filter(pl.col('season_type')==model.REGULAR)
P=reg.filter(pl.col('played'))
def rim_absent_games(season):
    bs=P.filter(pl.col('season')==season)
    av=bs.group_by(['player_id','team']).agg(pl.col('blk').mean(),pl.col('min').mean(),pl.len(),pl.col('date').min().alias('a'),pl.col('date').max().alias('z'))
    rims=[r for r in av.iter_rows(named=True) if r['len']>=15 and r['blk']>=1.3 and r['min']>=22]
    played=set((r[0],r[1]) for r in bs.select('player_id','game_id').iter_rows())
    tg_=reg.filter(pl.col('season')==season).select('team','game_id','date').unique()
    out=set()
    for r in tg_.iter_rows(named=True):
        for rp in rims:
            if rp['team']==r['team'] and rp['a']<=r['date']<=rp['z'] and (rp['player_id'],r['game_id']) not in played:
                out.add((r['team'],r['game_id']))
    return out
cache={}
for w in ('A','B','C'):
    if tg.get(w) is None: continue
    df=backtest.run_projection(box,tg[w],p0).filter(pl.col('proj_min')>=backtest.PROP_MIN)
    rows=[]
    for se in df['season'].unique().to_list():
        if se not in cache: cache[se]=rim_absent_games(se)
    flag=[(r['opp'],r['game_id']) in cache[r['season']] for r in df.select('opp','game_id','season').iter_rows(named=True)]
    df=df.with_columns(pl.Series('rimout',flag))
    for v in (True,False):
        d=df.filter(pl.col('rimout')==v)
        s=' '.join(f"{st} bias {d.select(((pl.col(st)-pl.col('proj_'+st))/pl.col('proj_'+st).clip(1,None)).mean()).item()*100:+5.1f}%" for st in ('pts','reb','ast','fg3m'))
        print(f"window {w} rim_out={str(v):5s} n={d.height:5d} {s}")
