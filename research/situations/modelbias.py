import json,glob
from collections import defaultdict
recs={(r['pid'],r['gid']):r for r in json.load(open('/tmp/trap/recs_cur.json'))}
FLAGS=['b2b','in34','opp_b2b','home','opp_rim_out','own_star_out','star_returns','back1_3','hot','cold','opp_bad_d','opp_good_d','altitude','big_fav','big_dog']
B=defaultdict(lambda:[0.0,0.0,0.0,0])  # sum(actual-proj)/avg, sum(actual-line)/avg, sum (proj-line)/avg, n
mid='2026-11-17'
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        st=r['stat']
        if st not in ('pts','reb','ast','fg3m'): continue
        a=r.get('actual'); p=r.get('projected')
        rec=recs.get((r['player_id'],r['game_id']))
        if a is None or p is None or not rec: continue
        avg=rec['avg'][st]
        if avg<(0.8 if st in ('ast','fg3m') else 1): continue
        ln=r.get('close_line') or r.get('line')
        for fl in FLAGS:
            for half in ('all','h1' if r['date']<mid else 'h2'):
                k=(fl,rec['flags'][fl],half); b_=B[k]; b_[0]+=(a-p)/avg; b_[3]+=1
                if ln: b_[1]+=(a-ln)/avg; b_[2]+=(p-ln)/avg
print("Model bias = actual minus OUR projection, as % of the player's average (positive = we project too low). Compared with the same flag off.")
print(f"{'situation':14s} {'our bias (on)':>13s} {'(off)':>7s} {'diff':>7s} {'h1 diff':>8s} {'h2 diff':>8s} {'n on':>6s}")
for fl in FLAGS:
    on=B[(fl,True,'all')]; off=B[(fl,False,'all')]
    if on[3]<100: continue
    d=on[0]/on[3]-off[0]/off[3]
    h1=B[(fl,True,'h1')][0]/max(1,B[(fl,True,'h1')][3])-B[(fl,False,'h1')][0]/max(1,B[(fl,False,'h1')][3])
    h2=B[(fl,True,'h2')][0]/max(1,B[(fl,True,'h2')][3])-B[(fl,False,'h2')][0]/max(1,B[(fl,False,'h2')][3])
    mark='  <-- consistent' if abs(d)>0.02 and (h1>0)==(h2>0) and abs(h1)>0.01 and abs(h2)>0.01 else ''
    print(f"{fl:14s} {100*on[0]/on[3]:+12.1f}% {100*off[0]/off[3]:+6.1f}% {100*d:+6.1f}% {100*h1:+7.1f}% {100*h2:+7.1f}% {on[3]:6d}{mark}")
print("\nSame situations: how far ACTUAL beats the LINE and our projection vs the LINE (as % of avg), flag on minus off")
print(f"{'situation':14s} {'actual-line':>11s} {'ours-line':>10s} {'n':>6s}")
for fl in ('opp_rim_out','own_star_out','b2b','in34','altitude','cold','big_dog','big_fav'):
    on=B[(fl,True,'all')]; off=B[(fl,False,'all')]
    print(f"{fl:14s} {100*(on[1]/on[3]-off[1]/off[3]):+10.1f}% {100*(on[2]/on[3]-off[2]/off[3]):+9.1f}% {on[3]:6d}")
