import csv,json,statistics as st,random,zipfile,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1]; eng=root/'engine-guillotine'; night=root/'night3'
screen=list(csv.DictReader(open(eng/'n3_fixed_screen.csv')))
hold=list(csv.DictReader(open(eng/'n3_runtime_holdout.csv')))
assert len(screen)==12 and len(hold)==24
rows=screen+hold
assert all(int(r['hands'])==1000 for r in rows)
assert all(int(r['calls'])>0 and int(r['groups'])>0 for r in rows)
def stats(r):
    return (len(r),st.mean(float(x['payoff']) for x in r),sum(int(x['net']) for x in r),sum(int(x['net'])>0 for x in r),st.mean(int(x['time_ms']) for x in r)/1000,max(int(x['time_ms']) for x in r)/1000,sum(int(x['groups']) for x in r)/sum(int(x['calls']) for x in r),sum(int(x['illegal']) for x in r),sum(int(x['timeouts']) for x in r),sum(x['outcome']!='ok' or x['opp_outcome']!='ok' for x in r))
def line(c,r):
    n,m,net,w,t,mx,g,i,to,err=stats(r)
    return f'| {c} | {n} | {m:.4f} | {net:+,} | {w}/{n} | {t:.3f} | {mx:.3f} | {g:.2f} | {i} | {to} | {err} |'
def table(rows):
    return '\n'.join(['| Candidate | Matches | Score | Chips | Wins | Mean sec | Max sec | Groups/call | Illegal | Timeouts | Non-ok outcomes |','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']+[line(c,[r for r in rows if r['candidate']==c]) for c in sorted({r['candidate'] for r in rows})])
b='guillotine_v5_grouped';c='guillotine_n3_exactrank'
d={}
for r in hold:
    d.setdefault((r['seed'],r['opponent']),{}).setdefault(r['candidate'],[]).append(float(r['payoff']))
paired=[st.mean(v[c])-st.mean(v[b]) for v in d.values()]
rr=random.Random(11093)
boot=sorted(st.mean(rr.choices(paired,k=len(paired))) for _ in range(20000))
delta=st.mean(paired);lo,hi=boot[500],boot[19499]
bys=[]
for o in sorted(set(r['opponent'] for r in hold)):
    v=[r for r in hold if r['opponent']==o]
    bas=stats([r for r in v if r['candidate']==b]);can=stats([r for r in v if r['candidate']==c])
    bys.append((o,bas[1],can[1],can[1]-bas[1]))
bs=stats([r for r in hold if r['candidate']==b]);cs=stats([r for r in hold if r['candidate']==c])
issues=sum(int(x['illegal'])+int(x['timeouts'])+(x['outcome']!='ok' or x['opp_outcome']!='ok') for x in rows)
promote=delta>0 and lo>0 and all(z[3]>=0 for z in bys) and not issues and cs[5]<29
decision=('Promote exact-rank candidate provisionally; sample remains small.' if promote else 'Retain V5 as provisional champion; exact-reference challenger is not proven stronger.')
report=f'''# Overnight pass 3 — exact rank reference for opponent inference
30 Dec 2026, IST; academic Guillotine mock competition with simulated chips only.

Inspired by [Opponent Modeling in Poker (AAAI 1998)](https://cdn.aaai.org/AAAI/1998/AAAI98-070.pdf) and [Bayes' Bluff](https://arxiv.org/abs/1207.1411), we change one component of V5: the percentile used to compute likelihood weights for a possible opposing holding after a flop/turn action. V5 estimates it from the current Monte Carlo sample; N3 enumerates all legal pairs conditional on the public board at that action and our two known cards (1,081 on the flop, 1,035 on the turn). Equal scores receive midrank. The reference is cached across subsequent actions (bounded size four). The existing probabilistic action curves, grouped rollout, sacrifice, and betting rules stay unchanged. This is not a full Bayesian solver. Fixed reference avoids Monte Carlo noise in the action weights; the model can still mis-specify an opponent.

Both candidate and new synthetic opponent passed official 100-hand checks; exact enumeration and cache behavior verified independently. Screening uses 12 seat-swapped full matches across V4, a polarized check/bet and a varying small/large sizing opponent. Runtime holdout uses 24 matches on 2 new seeds with V4, polarized check/bet, and switching opponent. Only test copies seed the bot RNG and emit counters. Fixed logical effort in screen is 20.5ms; runtime holdout retains normal time adaptation.

## Fixed effort screening
{table(screen)}

## Fresh runtime holdout
{table(hold)}

## Matched holdout results by opponent
| Opponent | V5 | Exact rank | Difference |
|---|---:|---:|---:|
'''+'\n'.join(f'| {o} | {x:.4f} | {y:.4f} | {z:+.4f} |' for o,x,y,z in bys)+f'''

Paired mean difference {delta:+.4f}; descriptive seat-pair block bootstrap interval [{lo:+.4f},{hi:+.4f}] on {len(paired)} blocks. {sum(v>0 for v in paired)}/{len(paired)} blocks improved. Worst opponent average V5 {min(x[1] for x in bys):.4f}, N3 {min(x[2] for x in bys):.4f}. Mean charged time V5 {bs[4]:.3f}s, N3 {cs[4]:.3f}s. Host performance varies and the official cap is enforced.

**Decision:** {decision}

All 36 rows are complete 1,000-hand matches; aggregate recorded illegal/timeout/non-ok counts = {issues}. The test seeds and opponent assignments are preserved. The final overnight result does not claim unbeatable play or conflate simulations with the separate ChatGPT conversation's tests.

Reproduce by copying the script and bots to the official engine kit root/bots, with its Python 3.12 packages and root/bots on PYTHONPATH. Run `python night2_tournament.py output.csv fixed-or-runtime seeds candidates opponents`, with filename stems and comma-separated lists from the CSV.
'''
(night/'REPORT.md').write_text(report)
state=json.loads((root/'CHAMPION.json').read_text())
state.update(current_champion=c+'.py' if promote else b+'.py',challenger=c+'.py',recommendation=decision,current_cycle_matches=36,current_cycle_hands=36000,total_matches_since_V5_work=366,total_hands_since_V5_work=366000,next_action='Scheduled overnight work finished. Validate future integration against fresh external-style opponents before replacing baseline.')
(root/'CHAMPION.json').write_text(json.dumps(state,indent=2)+'\n')
summary=f'''# Overnight Guillotine research — morning checkpoint
Completed three scheduled experimental passes. Local ISTC mock simulator only; no live submissions or real money. Cumulative 366 full matches / 366,000 hands across Dot experiments, including 124 matches / 124,000 hands in these three overnight passes. Counts exclude 100-hand checks and the separate ChatGPT comparison.

| Cycle | Full matches | Finding |
|---|---:|---|
| Earlier V5 | 120 | Grouped rollout held-out score 0.5332 vs V4 0.4741, uncertain interval; preserve V4 |
| Earlier V6 | 122 | Eight candidate changes; no consistently superior challenger |
| Overnight 1 | 46 | Guard own important hole cards; V4 holdout gain +0.0033, inconclusive |
| Overnight 2 | 42 | Adaptive group allocation; holdout time 8.111s vs 8.769s (7.5% less), score 0.4949 vs 0.4892, inconclusive |
| Overnight 3 | 36 | Fixed exact rank references; score {cs[1]:.4f} vs {bs[1]:.4f}, time {cs[4]:.3f}s vs {bs[4]:.3f}s |

**{decision}** Original V4 remains fallback. New ideas are isolated and not automatically merged. Different panels are not directly comparable. The tests were local synthetic opponents, so no claim of a guaranteed winner.

This bundle contains all three overnight passes, the final code, exact raw CSVs, local checker logs and reproduction scripts. Earlier V5/V6 research bundles were already delivered separately. The user's separate integration conversation did not show a completed newer bot when checked before this pass. To evaluate a newly integrated source, use fresh seeds, the same opponents and matched seats.
'''
(night/'MORNING_SUMMARY.md').write_text(summary)
bundle=root/'Guillotine_overnight_morning.zip'
with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
    for p,arc in [(night/'MORNING_SUMMARY.md','README.md'),(root/'CHAMPION.json','CHAMPION.json'),(root/'Guillotine_overnight_pass1.zip','pass1.zip'),(root/'Guillotine_overnight_pass2.zip','pass2.zip'),(night/'REPORT.md','pass3/REPORT.md'),(night/'build_n3.py','pass3/build_n3.py'),(night/'report_n3.py','pass3/report_n3.py'),(eng/'night2_tournament.py','pass3/night2_tournament.py'),(eng/'n3_fixed_screen.csv','pass3/results/n3_fixed_screen.csv'),(eng/'n3_runtime_holdout.csv','pass3/results/n3_runtime_holdout.csv')]:
        z.write(p,arc)
    for p in night.glob('check_*.log'): z.write(p,'pass3/'+p.name)
    for k in (b,c,'guillotine_v4','n3_polar_check','n2_small_large','v6_holdout_switch2'):
        p=eng/'bots'/f'{k}.py';z.write(p,'pass3/bots/'+p.name)
    z.write(eng/'bots'/state['current_champion'],'recommended_bot.py')
    z.write(eng/'bots'/'guillotine_v4.py','fallback_v4.py')
with zipfile.ZipFile(bundle) as z: assert z.testzip() is None
print(report);print(summary);print('SHA256',hashlib.sha256(bundle.read_bytes()).hexdigest())
