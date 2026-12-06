import json,glob
from collections import defaultdict
recs={(r['pid'],r['gid']):r for r in json.load(open('/tmp/trap/recs_cur.json'))}
eff={tuple(k.split('|')):v for k,v in json.load(open('/tmp/trap/effects.json')).items()}
FLAGS=['b2b','in34','opp_b2b','home','opp_rim_out','own_star_out','star_returns','back1_3','hot','cold','opp_bad_d','opp_good_d','altitude','big_fav','big_dog']
A=defaultdict(lambda:[0.0,0]); H=defaultdict(lambda:[0,0.0,0])  # adj ratio ; (overhits, price sum, n)
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        st=r['stat']
        if st not in ('pts','reb','ast','fg3m'): continue
        rec=recs.get((r['player_id'],r['game_id']))
        if not rec: continue
        mk=r.get('mkt') or {}; src=r.get('line_source')
        if src=='prizepicks' or src not in mk: src=next((k for k in mk if k!='prizepicks'),None)
        m=mk.get(src) if src else None
        if not m or m[0] is None: continue
        avg=rec['avg'][st]
        if avg<(0.8 if st in ('ast','fg3m') else 1): continue
        # line in "mean" terms: over/under line ~ median; use ratio line/avg
        ratio=m[0]/avg
        for fl in FLAGS:
            k=(fl,rec['tier'],st,rec['flags'][fl]); a=A[k]; a[0]+=ratio; a[1]+=1
            a_=r.get('actual')
            if a_ is not None and m[1] and not (float(m[0]).is_integer() and a_==m[0]):
                h=H[k]; h[0]+= a_>m[0]; h[1]+=m[1]; h[2]+=1
print("Effect = real change in the stat over 3 past seasons (vs last-20 avg). Book move = how much this season's line moves vs last-20 avg (flag vs no flag). Gap = effect - book move (positive = books under-adjust -> OVER; negative -> UNDER).")
print(f"{'situation':14s} {'tier':6s} {'stat':5s} {'effect':>7s} {'book':>7s} {'gap':>7s}  {'n lines':>7s}  {'overs vs price (this season)':>30s}")
rows=[]
for fl in FLAGS:
    for tier in ('20-28','28-34','34+'):
        for st in ('pts','reb','ast','fg3m'):
            e=eff.get((fl,tier,st))
            T=A[(fl,tier,st,True)]; F=A[(fl,tier,st,False)]
            if not e or T[1]<40 or F[1]<40: continue
            book=T[0]/T[1]-F[0]/F[1]; gap=e[0]-book
            h=H[(fl,tier,st,True)]
            hv=f"{100*h[0]/h[2]:5.1f}% vs {100*h[1]/h[2]:5.1f}% (n {h[2]})" if h[2] else ''
            rows.append((abs(gap) if e[2] else 0,fl,tier,st,e[0],book,gap,T[1],hv,e[2]))
rows.sort(key=lambda r:-r[0])
for _,fl,tier,st,e,bk,gap,n,hv,cons in rows[:30]:
    print(f"{fl:14s} {tier:6s} {st:5s} {100*e:+6.1f}% {100*bk:+6.1f}% {100*gap:+6.1f}%  {n:7d}  {hv:>30s} {'(consistent)' if cons else ''}")

# does the historical gap predict this season's realized over edge?
import math
xs=[];ys=[];ws=[]
for k,(_,fl,tier,st,e,bk,gap,n,hv,cons) in enumerate(rows):
    h=H[(fl,tier,st,True)]
    if h[2]>=40:
        xs.append(gap); ys.append(h[0]/h[2]-h[1]/h[2]); ws.append(h[2])
mx=sum(x*w for x,w in zip(xs,ws))/sum(ws); my=sum(y*w for y,w in zip(ys,ws))/sum(ws)
cov=sum(w*(x-mx)*(y-my) for x,y,w in zip(xs,ys,ws)); vx=sum(w*(x-mx)**2 for x,w in zip(xs,ws)); vy=sum(w*(y-my)**2 for y,w in zip(ys,ws))
print('\ncells',len(xs),'weighted corr(gap, realized over edge) =',round(cov/math.sqrt(vx*vy),3))
agree=sum(1 for x,y in zip(xs,ys) if abs(x)>0.03 and (x>0)==(y>0)); tot=sum(1 for x in xs if abs(x)>0.03)
print('cells with |gap|>3%: direction agreed',agree,'of',tot)
