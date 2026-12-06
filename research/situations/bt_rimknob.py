import sys,dataclasses
sys.path.insert(0,'/home/claude/nba-prop-board/scripts')
import polars as pl, dataio, model, tune
box=dataio.load_box()
p0=model.Params()
try: p0=tune.apply(p0,tune.overrides())
except Exception as e: print('ov',e)
W=tune._windows(box); tg=tune._targets(box,W)
base={w:tune._miss(box,tg[w],p0) for w in ('A','B','C') if tg.get(w) is not None}
for v in (0.02,0.04,0.06):
    p=dataclasses.replace(p0,rim_out_w=v)
    m={w:tune._miss(box,tg[w],p) for w in base}
    print(v,' '.join(f"{w}:{tune._score(m[w],base[w]):.5f}" for w in m), '| pts', ' '.join(f"{w}:{m[w]['pts']/base[w]['pts']:.5f}" for w in m))
