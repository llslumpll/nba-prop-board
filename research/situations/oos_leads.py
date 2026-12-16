"""Grade the six Dec 5-6 leads out of sample (games from START on). Usage: python oos_leads.py [START] [END]
Identity averages (rim protector, season average) use only games BEFORE the date, so nothing looks ahead.
build() is also imported by the weekly idea scripts."""
import json,glob,math,sys,os,random
ROOT=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..'))
sys.path.insert(0,ROOT+'/scripts')
import dataio, polars as pl
from datetime import date
from collections import defaultdict
P3=('pts','reb','pra','pr')
CK={'pts':('pts',),'reb':('reb',),'ast':('ast',),'fg3m':('fg3m',),'pra':('pts','reb','ast'),'pr':('pts','reb'),'pa':('pts','ast'),'ra':('reb','ast')}
def val(g,st): return sum(g[k] or 0 for k in CK[st])
def fee(p): return 0.07*p*(1-p)
def build():
    b=dataio.load_box(); bc=b.filter(pl.col('season')==b['season'].max())
    td=defaultdict(list)
    for r in bc.group_by(['team','date']).agg(pl.len()).sort('date').iter_rows(named=True): td[r['team']].append(str(r['date']))
    ph=defaultdict(list); byname=defaultdict(list)
    for r in bc.filter(pl.col('played')).sort('date').iter_rows(named=True):
        r['d']=str(r['date']); ph[r['player_id']].append(r); byname[r['player']].append(r)
    tot={}
    for f in glob.glob(ROOT+'/data/team_predictions/*.json'):
        for v in json.load(open(f)).values():
            if v['market']=='total' and v.get('close_line'): tot[v['game_id']]=v['close_line']
    rows=[];outs=defaultdict(dict)
    for f in sorted(glob.glob(ROOT+'/data/predictions/*.json')):
        for r in json.load(open(f)).values():
            outs[r['game_id']].setdefault(r['team'],r.get('out_ctx') or []); rows.append(r)
    rimc={}
    def team_on(n,d):
        g=[x for x in byname.get(n,[]) if x['d']<d]
        return g[-1]['team'] if g else None
    def rim(gid,opp,d):
        k=(gid,opp)
        if k not in rimc:
            hit=[]
            for n in outs[gid].get(opp,[]):
                if team_on(n,d)!=opp: continue   # out_ctx lists BOTH teams' absences
                g=[x for x in byname.get(n,[]) if x['d']<d]
                if len(g)>=5 and sum(x['blk'] or 0 for x in g)/len(g)>=1.3 and sum(x['min'] or 0 for x in g)/len(g)>=22: hit.append(n)
            rimc[k]=hit
        return rimc[k]
    R=[]
    for r in rows:
        a=r.get('actual')
        if a is None or r['stat'] not in CK: continue
        d=r['date'];t=r['team'];st=r['stat']
        mk=r.get('mkt') or {}; src=r.get('line_source')
        if src=='prizepicks' or src not in mk: src=next((q for q in mk if q!='prizepicks'),None)
        m=mk.get(src) if src else None
        priced=bool(m and m[0] is not None and m[1] and m[2] and not (float(m[0]).is_integer() and a==m[0]))
        g=[x for x in td[t] if x<d]; d0=date.fromisoformat(d)
        tired=bool(g) and ((d0-date.fromisoformat(g[-1])).days==1 or (len(g)>=2 and (d0-date.fromisoformat(g[-2])).days<=3))
        h=[x for x in ph.get(r['player_id'],[]) if x['d']<d]
        x=dict(d=d,gid=r['game_id'],pid=r['player_id'],player=r['player'],team=t,opp=r['opp'],home=r.get('home'),stat=st,pm=r.get('proj_min') or 0,proj=r.get('projected'),
               a=a,src=src,priced=priced,ln=m[0] if m else None,po=m[1] if m else None,pu=m[2] if m else None,over=(a>m[0]) if m and m[0] is not None else None,
               kl=r.get('kladder') or [],tired=tired,rim=bool(rim(r['game_id'],r['opp'],d)),rimwho=rim(r['game_id'],r['opp'],d),ownrim=bool(rim(r['game_id'],t,d)),outs=[(n,team_on(n,d)) for n in outs[r['game_id']].get(t,[])],tot=tot.get(r['game_id']),nh=len(h),raw=r,
               seas=None,last=None,missed=0,since=None)
        if len(h)>=5:
            x['seas']=sum(val(q,st) for q in h)/len(h); x['last']=val(h[-1],st); x['missed']=sum(1 for q in g if q>h[-1]['d'])
            for i in range(len(h)-1,0,-1):
                if sum(1 for q in td[h[i]['team']] if h[i-1]['d']<q<h[i]['d'])>=3: x['since']=len(h)-i; break
        R.append(x)
    ret={(x['team'],x['d'],x['pid']) for x in R if x['priced'] and x['stat']=='pts' and x['missed']>=3 and x['seas'] and x['seas']>=18}
    rt=defaultdict(set)
    for t,d,p in ret: rt[(t,d)].add(p)
    for x in R: x['mate_back']=bool(rt[(x['team'],x['d'])]-{x['pid']}) and x['seas'] is not None
    return R
LEADS=[
 ('1 rim protector out, OVER','over',lambda x:x['rim']),
 ('1x check: OWN rim protector out, OVER','over',lambda x:x['ownrim']),
 ('1y Dec 5 version (either team), OVER','over',lambda x:x['ownrim'] or x['rim']),
 ('2 tired star 34+, UNDER p/r/pra/pr','under',lambda x:x['tired'] and x['pm']>=34 and x['stat'] in P3),
 ('2b tired star 32+, UNDER p/r/pra/pr','under',lambda x:x['tired'] and x['pm']>=32 and x['stat'] in P3),
 ('2c tired star 32+, UNDER reb only','under',lambda x:x['tired'] and x['pm']>=32 and x['stat']=='reb'),
 ('3 star teammate returns, UNDER','under',lambda x:x['mate_back']),
 ('4 own games 1-3 back, UNDER p/r/pra/pr','under',lambda x:((x['since'] is not None and x['since']<=2) or x['missed']>=3) and x['stat'] in P3),
 ('4y as coded Dec 6 (games 2-4 back)','under',lambda x:x['since'] is not None and x['since']<=3 and x['stat'] in P3),
 ('4z first game back only','under',lambda x:x['missed']>=3 and x['stat'] in P3),
 ('5 star 32+ after huge game, OVER','over',lambda x:x['pm']>=32 and x['seas'] is not None and x['seas']>2 and x['last']>=1.6*x['seas']),
 ('6 star 32+ total 235+, OVER','over',lambda x:x['pm']>=32 and x['tot'] is not None and x['tot']>=235),
]
def grade(s,side):
    s=[x for x in s if x['priced']]
    if not s: return None
    q=[((x['po'],x['over']) if side=='over' else (x['pu'],not x['over'])) for x in s]
    n=len(q);w=sum(h for _,h in q);e=sum(p for p,_ in q)
    G=defaultdict(lambda:[0,0])
    for x,(p,h) in zip(s,q): G[x['gid']][0]+=h-p; G[x['gid']][1]+=1
    g=list(G.values()); rng=random.Random(1); B=[]
    for _ in range(1000):
        z=[g[rng.randrange(len(g))] for _ in g]; B.append(sum(a for a,_ in z)/sum(c for _,c in z))
    B.sort()
    return dict(n=n,games=len(g),hit=100*w/n,price=100*e/n,edge=100*(w-e)/n,u=sum((1/p-1) if h else -1 for p,h in q),lo=100*B[100],hi=100*B[900])
def kal(s,side):
    o=[]
    for x in s:
        for rung,bid,ask in x['kl']:
            if not ask or not bid or ask>=.99 or bid<=.01: continue
            hit=x['a']>=rung; p,h=(ask,hit) if side=='over' else (1-bid,not hit); c=p+fee(p); o.append((c,h))
    if not o: return None
    n=len(o); return dict(n=n,hit=100*sum(h for _,h in o)/n,price=100*sum(c for c,_ in o)/n,u=sum((1/c-1) if h else -1 for c,h in o))
def line(nm,g):
    if not g: return f"{nm:42s} n=0"
    return f"{nm:42s} n={g['n']:4d} ({g['games']:2d} gms) hit {g['hit']:5.1f}% price {g['price']:5.1f}% edge {g['edge']:+5.1f} [{g['lo']:+.1f},{g['hi']:+.1f}] {g['u']:+6.1f}U (${100*g['u']:+,.0f})"
if __name__=='__main__':
    S=sys.argv[1] if len(sys.argv)>1 else '2026-12-06'; E=sys.argv[2] if len(sys.argv)>2 else '2099'
    R=build(); ds=sorted({x['d'] for x in R if S<=x['d']<=E}); last=ds[-1]
    wk=date.fromordinal(date.fromisoformat(last).toordinal()-6).isoformat()
    print('out of sample',ds[0],'->',last,len(ds),'dates; priced props',sum(x['priced'] for x in R if S<=x['d']<=E),'| [80% range, resampling whole games]')
    for nm,side,f in LEADS:
        old=[x for x in R if x['d']<'2026-12-06' and f(x)]; new=[x for x in R if S<=x['d']<=E and f(x)]
        print(); print(line(nm+' | FOUND ON',grade(old,side))); print(line('   OUT OF SAMPLE',grade(new,side))); print(line(f'   last 7 days (from {wk})',grade([x for x in new if x['d']>=wk],side)))
        k=0
        while True:
            a=date.fromordinal(date.fromisoformat(S).toordinal()+14*k).isoformat(); z=date.fromordinal(date.fromisoformat(a).toordinal()+13).isoformat()
            if a>last: break
            print(line(f'   block {a}..{z}',grade([x for x in new if a<=x['d']<=z],side))); k+=1
        q=kal(new,side)
        if q: print(f"   Kalshi rungs (fee in) n={q['n']} hit {q['hit']:.1f}% cost {q['price']:.1f}% edge {q['hit']-q['price']:+.1f} {q['u']:+.1f}U (${100*q['u']:+,.0f})")
    new=[x for x in R if S<=x['d']<=E]
    print(); print(line('BASELINE all overs',grade(new,'over'))); print(line('BASELINE all unders',grade(new,'under')))
    c=defaultdict(set)
    for x in new:
        if x['rim']: c[(x['d'],x['opp'],tuple(x['rimwho']))].add(x['team'])
    print('rim-out games:',[' '.join([k[0],k[1],'/'.join(k[2])]) for k in sorted(c)])
