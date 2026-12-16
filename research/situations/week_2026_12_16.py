"""New ideas, week of Dec 16 2026. Definitions were fixed before looking at results.
A tipster consensus: 2+ different tracked tipsters on the same player/stat/side (accounts of one person merged).
B body clock: 2+ time zones crossed since last game with <=2 days between; Pacific team in the East; Eastern team in the Pacific.
C shot diet: high-volume 3pt shooters vs opponents allowing the most/fewest 3PA; free-throw scorers vs the most foul-prone.
D shortened last game: last game's minutes <=70% of his average, split by blowout (20+) or not.
Passing = beats price in both halves (>+1 each, 30+ props each) AND the 3-season box effect has the same sign every season."""
from oos_leads import *
TZ={**{t:0 for t in 'ATL BKN BOS CHA CLE DET IND MIA NYK ORL PHI TOR WAS'.split()},**{t:1 for t in 'CHI DAL HOU MEM MIL MIN NOP OKC SAS'.split()},**{t:2 for t in 'DEN UTA PHX'.split()},**{t:3 for t in 'GSW LAC LAL POR SAC'.split()}}
MID='2026-11-17'
def flags():
    b=dataio.load_box().filter(pl.col('season_type')!=3); F={}; box=defaultdict(lambda:[0.,0]); cur=b['season'].max()
    for se in sorted(b['season'].unique().to_list()):
        bs=b.filter(pl.col('season')==se); P=bs.filter(pl.col('played'))
        tg=defaultdict(list)
        for r in P.group_by(['team','opp','game_id','date']).agg(pl.col('home').first(),pl.col('fg3a').sum(),pl.col('fta').sum(),pl.col('team_score').first(),pl.col('opp_score').first()).sort('date').iter_rows(named=True): tg[r['team']].append(r)
        allow=defaultdict(list)
        for t in tg:
            for r in tg[t]: allow[r['opp']].append((r['date'],r['fg3a'],r['fta']))
        for t in allow: allow[t].sort()
        def al(t,d,i):
            g=[x[i] for x in allow[t] if x[0]<d][-15:]; return sum(g)/len(g) if len(g)>=8 else None
        qc={}
        def quart(d,i):
            if (d,i) not in qc:
                v=sorted(x for x in (al(t,d,i) for t in allow) if x is not None); qc[(d,i)]=(v[len(v)//4],v[(3*len(v))//4]) if len(v)>=20 else None
            return qc[(d,i)]
        idx={(t,g['game_id']):i for t in tg for i,g in enumerate(tg[t])}
        hist=defaultdict(list)
        for r in P.sort('date').iter_rows(named=True):
            h=hist[r['player_id']]; t,o,d=r['team'],r['opp'],r['date']; i=idx[(t,r['game_id'])]
            if len(h)>=5 and i>0:
                L=h[-20:]; A={k:sum(x[k] or 0 for x in L)/len(L) for k in('min','pts','reb','ast','fg3m','fg3a','fga','fta')}
                pv=tg[t][i-1]; z0=TZ[t] if pv['home'] else TZ[pv['opp']]; z1=TZ[t] if r['home'] else TZ[o]; gap=(d-pv['date']).days
                f=dict(tz2=abs(z1-z0)>=2 and gap<=2,tz2east=z0-z1>=2 and gap<=2,pac_in_east=TZ[t]==3 and z1==0 and not r['home'],east_in_pac=TZ[t]==0 and z1==3 and not r['home'])
                s3=A['fg3a']>=6 and A['fg3a']>=.5*A['fga']; ftg=A['fta']>=5
                q3,qf=quart(d,1),quart(d,2); a3,af=al(o,d,1),al(o,d,2)
                f['three_hi']=bool(s3 and q3 and a3 is not None and a3>=q3[1]); f['three_lo']=bool(s3 and q3 and a3 is not None and a3<=q3[0])
                f['ft_hi']=bool(ftg and qf and af is not None and af>=qf[1])
                l=h[-1]; sh=A['min']>=24 and (l['min'] or 0)<=.7*A['min']; bl=abs((l['team_score'] or 0)-(l['opp_score'] or 0))>=20
                f['short']=sh; f['short_blow']=sh and bl; f['short_close']=sh and not bl
                pop=dict(three_hi=s3,three_lo=s3,ft_hi=ftg,short=A['min']>=24,short_blow=A['min']>=24,short_close=A['min']>=24)
                if se==cur: F[(r['player_id'],r['game_id'])]=f
                elif len(h)>=10 and A['min']>=20:
                    for k,v in f.items():
                        if not pop.get(k,True): continue
                        for st in('min','pts','reb','ast','fg3m'):
                            if A[st]>=.8: e=box[(k,v,st,se)]; e[0]+=(r[st] or 0)/A[st]; e[1]+=1
            h.append(r)
    return F,box
def report(R,nm,f,combos,box,key):
    for side,sn,ss in combos:
        s=[x for x in R if x['priced'] and f(x) and (ss is None or x['stat'] in ss)]
        g=grade(s,side); a=grade([x for x in s if x['d']<MID],side); c=grade([x for x in s if x['d']>=MID],side)
        if not g or not a or not c: print(f"{nm:34s}{side} {sn}: n={g['n'] if g else 0} one half empty"); continue
        ok=min(a['edge'],c['edge'])>1 and min(a['n'],c['n'])>=30; bx=''
        if box is not None:
            st=ss[0] if ss and ss[0] in('pts','reb','ast','fg3m') else 'pts'; e=[]
            for se in(2024,2025,2026):
                T,N=box[(key,True,st,se)],box[(key,False,st,se)]; e.append(100*(T[0]/T[1]-N[0]/N[1]) if T[1]>50 else float('nan'))
            bx=f" | box {st} "+'/'.join(f'{v:+.1f}%' for v in e); sg=1 if side=='over' else -1
            bx+=' SAME SIGN' if all(v*sg>0 for v in e) else ' no'
        print(line(f'{nm} {side} {sn}',g),f"halves {a['edge']:+.1f}({a['n']})/{c['edge']:+.1f}({c['n']})",'BOTH' if ok else '',bx)
if __name__=='__main__':
    R=build(); F,box=flags(); E={}
    for x in R: x['f']=F.get((x['pid'],x['gid']),E)
    sc=[('over','all',None),('under','all',None),('over','pts',('pts',)),('under','pts',('pts',)),('over','fg3m',('fg3m',)),('under','fg3m',('fg3m',)),('under','reb',('reb',))]
    print('B body clock')
    for k in('tz2','tz2east','pac_in_east','east_in_pac'): report(R,k,lambda x:x['f'].get(k),sc,box,k)
    print('C shot diet')
    for k,c in(('three_hi',[('over','fg3m',('fg3m',)),('over','pts',('pts',))]),('three_lo',[('under','fg3m',('fg3m',)),('under','pts',('pts',))]),('ft_hi',[('over','pts',('pts',))])): report(R,k,lambda x:x['f'].get(k),c,box,k)
    print('D shortened last game')
    for k in('short','short_blow','short_close'): report(R,k,lambda x:x['f'].get(k),sc[:6],box,k)
    print('A tipster consensus')
    ONE={'wizv':'wiz','gobpm':'gob','samb':'sam','samd':'sam'}; T=defaultdict(set)
    for p in json.load(open(ROOT+'/data/tipsters/picks.json'))['picks']:
        if p['kind']!='prop' or len(p.get('legs',[]))!=1: continue
        l=p['legs'][0]
        if l.get('side') in('over','under'): T[(p['date'],l['player'],l['stat'],l['side'])].add(ONE.get(p['tipster'],p['tipster']))
    for nm,f in(('1 tipster',lambda s:len(s)==1),('2+ tipsters',lambda s:len(s)>=2),('3+ tipsters',lambda s:len(s)>=3)):
        for side in('over','under'):
            S=[x for x in R if x['priced'] and f(T.get((x['d'],x['player'],x['stat'],side),()))]
            g=grade(S,side)
            if not g: continue
            hs=[grade([x for x in S if a<=x['d']<z],side) for a,z in(('2026',MID),(MID,'2026-12-06'),('2026-12-06','2099'))]
            print(line(nm+' '+side,g),' parts',' '.join(f"{h['edge']:+.1f}({h['n']})" if h else '-' for h in hs))
    print('props with flags',sum(1 for x in R if x['priced'] and x['f']),'of',sum(x['priced'] for x in R),'| tipster keys',len(T),'with 2+',sum(len(v)>1 for v in T.values()))
