import sys,dataclasses,datetime as dt
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import polars as pl, dataio, model, tune, backtest, live
box=dataio.load_box()
fit=live.load_fit(box) if 'box' in live.load_fit.__code__.co_varnames else live.load_fit()
p0=fit[0] if isinstance(fit,tuple) else fit
p0=p0 if isinstance(p0,model.Params) else model.Params()
print('current',p0.b2b_rate,p0.b2b_min,p0.b2b_min_threshold)
W=tune._windows(box); tg=tune._targets(box,W)
# add a big window: whole current season + 2 recent seasons' B2B coverage via windows A,B,C
def run(p):
    out={}
    for w in ('A','B','C'):
        if tg.get(w) is None: continue
        df=backtest.run_projection(box,tg[w],p).filter(pl.col('proj_min')>=backtest.PROP_MIN)
        # b2b flag from model rest: recompute via dates
        out[w]={}
        for s in ('min','pts','reb','ast','pra'):
            col='proj_min' if s=='min' else f'proj_{s}'
            out[w][s]=df.select((pl.col(col)-pl.col(s)).abs().mean()).item()
        out[w]['n']=df.height
        out[w]['df']=df
    return out
def b2bcut(df):
    # rows where team played the previous day
    tg_=box.group_by(['team','date']).agg(pl.len()).select('team','date')
    prev=tg_.with_columns((pl.col('date')+pl.duration(days=1)).alias('date'),pl.lit(True).alias('b2b'))
    return df.join(prev,on=['team','date'],how='left').with_columns(pl.col('b2b').fill_null(False))
variants={'now':p0,'b2b_rate 0':dataclasses.replace(p0,b2b_rate=0.0),'b2b_min -0.01':dataclasses.replace(p0,b2b_min=-0.01),
          'both soft (0, -0.01)':dataclasses.replace(p0,b2b_rate=0.0,b2b_min=-0.01),'off (0,0)':dataclasses.replace(p0,b2b_rate=0.0,b2b_min=0.0)}
base=None
for name,p in variants.items():
    r=run(p)
    line=[]
    for w in r:
        df=b2bcut(r[w]['df']); d=df.filter(pl.col('b2b'))
        sc=sum(r[w][s] for s in ('min','pts','reb','ast','pra'))
        bias=d.select((pl.col('pts')-pl.col('proj_pts')).mean()).item() if d.height else 0
        mae_b=d.select((pl.col('proj_pts')-pl.col('pts')).abs().mean()).item() if d.height else 0
        line.append(f"{w}: sumMAE {sc:.4f} | B2B rows {d.height} pts bias {bias:+.2f} MAE {mae_b:.3f}")
    print(f"{name:22s} "+' || '.join(line))
