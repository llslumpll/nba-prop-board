import json,glob,statistics as S
recs={(r['pid'],r['gid']):r for r in json.load(open('/tmp/trap/recs_cur.json'))}
on={'pts':[],'reb':[],'ast':[],'fg3m':[]}; off={k:[] for k in on}; onp={k:[] for k in on}; offp={k:[] for k in on}
for f in sorted(glob.glob('/home/claude/nba-prop-board/data/predictions/*.json')):
    for r in json.load(open(f)).values():
        st=r['stat']; a=r.get('actual'); ln=r.get('close_line') or r.get('line'); p=r.get('projected')
        rec=recs.get((r['player_id'],r['game_id']))
        if st not in on or a is None or not ln or not rec or p is None: continue
        x=max(-1,min(1,(a-ln)/ln)); y=max(-1,min(1,(a-p)/max(p,0.5)))
        (on if rec['flags']['opp_rim_out'] else off)[st].append(x); (onp if rec['flags']['opp_rim_out'] else offp)[st].append(y)
for st in on:
    if len(on[st])<20: continue
    print(f"{st:5s} n={len(on[st]):4d}  actual vs line: median {100*S.median(on[st]):+5.1f}% (others {100*S.median(off[st]):+5.1f}%), mean(capped) {100*S.mean(on[st]):+5.1f}% (others {100*S.mean(off[st]):+5.1f}%) | vs our proj: median {100*S.median(onp[st]):+5.1f}% (others {100*S.median(offp[st]):+5.1f}%)")
