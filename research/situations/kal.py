import json,glob,math
B={}
mid='2026-11-17'
def fee(p): return 0.07*p*(1-p)
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        a=r.get('actual')
        if a is None: continue
        for rung,bid,ask in r.get('kladder') or []:
            if not ask or not bid or ask>=0.99 or bid<=0.01: continue
            hit=a>=rung
            # YES at ask
            k=('yes',int(ask*100)//5*5,r['stat'] if False else 'all')
            B.setdefault(('yes',int(ask*100)//5*5),[]).append((ask,hit,r['date']))
            p_no=1-bid
            B.setdefault(('no',int(p_no*100)//5*5),[]).append((p_no,not hit,r['date']))
print(f"{'side':4s} {'price':>6s} {'n':>6s} {'hit':>6s} {'paid':>6s} {'edge':>6s} {'per$ after fee':>14s} halves")
for key in sorted(B):
    rows=B[key]; n=len(rows)
    if n<200: continue
    w=sum(h for _,h,_ in rows); e=sum(p for p,_,_ in rows)
    roi=sum(((1-p-fee(p)) if h else (-p-fee(p)))/p for p,h,_ in rows)/n
    a=[x for x in rows if x[2]<mid]; b=[x for x in rows if x[2]>=mid]
    dd=lambda s:100*(sum(h for _,h,_ in s)-sum(p for p,_,_ in s))/max(1,len(s))
    print(f"{key[0]:4s} {key[1]:>3d}-{key[1]+5:<3d} {n:6d} {100*w/n:5.1f}% {100*e/n:5.1f}% {100*(w-e)/n:+5.1f} {100*roi:+10.1f}%    {dd(a):+5.1f}/{dd(b):+5.1f}")
