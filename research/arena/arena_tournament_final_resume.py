"""Academic mock contests only. Shared engine with matched deals and both seats."""
import csv, json, math, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import combinations, product
from pathlib import Path
from engine.engine import run_match
from engine.rules import Game

root=Path(__file__).resolve().parent
out,stage,seeds_arg,contestants,*rest=sys.argv[1:]
seeds=[int(x) for x in seeds_arg.split(',')]
names=contestants.split(',')
opps=rest[0].split(',') if rest else []
pairs=list(product(names,opps)) if opps else list(combinations(names,2))
assert all(a!=b for a,b in pairs)
paths={}
for seed in seeds:
    folder=root/'arena_test_copies'/stage/str(seed)
    folder.mkdir(parents=True,exist_ok=True)
    for n in sorted(set(names+opps)):
        src=(root/'bots'/f'{n}.py').read_text()
        assert src.count('self.rng = Random()')==1,n
        # identical RNG seed per deck for replayable policies; no edit to originals.
        path=folder/(n+'.py')
        src=src.replace('self.rng = Random()',f'self.rng = Random({seed+718811})')
        src=src.replace('self.plan_rng = Random()',f'self.plan_rng = Random({seed+271828})')
        if 'trust = .38*count/(count+11)*(.45+.55*n/(n+6))' in src:
            src=src.replace('    trust = .38*count/(count+11)*(.45+.55*n/(n+6))','    trust = .38*count/(count+11)*(.45+.55*n/(n+6))\n    print("ARENA_D_BLEND",flush=True)')
        if '                if river_raise_allowed(s,p,original,action):' in src:
            src=src.replace('                if river_raise_allowed(s,p,original,action):','                allowed=river_raise_allowed(s,p,original,action)\n                print("ARENA_E_RAISE",int(allowed),flush=True)\n                if allowed:')
        if '# ARENA_A4_ISO_EXTRA_ACTIVATION' in src:
            k='            if probe < ordinary + .80*extra:'
            assert src.count(k)==1
            src=src.replace(k,'            legacy_extra=clip((p.rate("limp_fold",.44,8)-.54)/.28)\n            if (probe<ordinary+.80*extra)!=(probe<ordinary+.80*legacy_extra): print("ARENA_A4_CHANGED",flush=True)\n'+k)
        if '# G4_ACTIVATION: exact conditional posterior' in src:
            k='            self.result=self.exposed_outcome(s,p)'
            assert src.count(k)==1
            src=src.replace(k,k+'\n            print("ARENA_B4_EXACT",int(self.result is not None),flush=True)')
        if 'self.draw_weight_changed=0' in src:
            k='    def on_hand_end(self, game_info, current_state):'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if game_info.round_num==1000: print("ARENA_C4_COUNTS", self.profile.draw_weight_rows,self.profile.draw_weight_changed,self.profile.draw_weight_streets,self.profile.draw_weight_gain,flush=True)')
        if '# ARENA_D4_REFINE:' in src:
            k='        if should_refine_turn(s,p,draws,eq,ms):'
            assert src.count(k)==1
            src=src.replace(k,k+'\n            print("ARENA_D4_REFINED",flush=True)')
        if '# ARENA_E4_ELIGIBLE' in src:
            for tag in ('ELIGIBLE','CHECK_MIN','CHECK_EDGE','CAP'):
                k='# ARENA_E4_'+tag
                assert src.count(k)==1
                src=src.replace(k,'print("ARENA_E4_'+tag+'",flush=True) # '+k)
        for tag in ('A5_OPEN_SIZE_CHANGED','D5_CHANGED','E5_ELIGIBLE','E5_COMPARE','E5_CHEAP_PROBE','E5_DOWNSIZE'):
            import re
            pattern=r'^( +)# ARENA_'+tag+r'[^\n]*$'
            src=re.sub(pattern,lambda m:m.group(1)+'print("ARENA_'+tag+'",flush=True) # telemetry',src,flags=re.M)
        if 'self.drop_calibration_active=False' in src:
            k='            self.result = (points/weight, self.full and mine >= hi, self.full and mine <= lo)'
            assert src.count(k)==1
            src=src.replace(k,k+'\n            if given: print("ARENA_B5_EXPOSED",int(self.drop_calibration_active),flush=True)')
        for tag in ('A6_DEAD_LIMP_CHANGED','D6_CHANGED','E6_ELIGIBLE','E6_ESTIMATED','E6_FOLD_CALL','E6_CALL_FOLD'):
            import re
            pattern=r'^( +)# ARENA_'+tag+r'[^\n]*$'
            src=re.sub(pattern,lambda m:m.group(1)+'print("ARENA_'+tag+'",flush=True) # telemetry',src,flags=re.M)
        if '# B6_COUNTERFACTUAL' in src:
            k='        public = self.full'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        b6_hit=False')
            k='            if public:  # B6_ELIGIBLE: actual decision, full reference support'
            v='                improvement = sr.rank(best,x,y,of) - cr.rank(oc,x,y,oc)  # B6_COUNTERFACTUAL'
            assert src.count(k)==1 and src.count(v)==1
            src=src.replace(k,k+'\n                if not b6_hit: b6_old=clip(.15+3.1*improvement,.035,.93)').replace(v,v+'\n                if not b6_hit: b6_hit=(b6_old != clip(.15+3.1*improvement,.035,.93))')
            k='        alternatives = []'
            assert src.count(k)==1
            src=src.replace(k,'        if public: print("ARENA_B6",int(b6_hit),flush=True)\n'+k)
        if 'self.c6_range_streets = self.c6_range_rows = self.c6_range_changed = 0' in src:
            k='    def on_hand_end(self, game_info, current_state):'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if game_info.round_num==1000: print("ARENA_C6_COUNTS", self.profile.c6_range_streets,self.profile.c6_range_rows,self.profile.c6_range_changed,flush=True)')
        for tag in ('A7_VALUE_LIMP_CHANGED','D7_CHANGED','E7_ELIGIBLE','E7_ESTIMATED','E7_CHECK_BET','E7_BET_CHECK'):
            import re
            pattern=r'^( +)# ARENA_'+tag+r'[^\n]*$'
            src=re.sub(pattern,lambda m:m.group(1)+'print("ARENA_'+tag+'",flush=True) # telemetry',src,flags=re.M)
        if '# B7_CACHE_ELIGIBLE:' in src:
            import re
            src=re.sub(r'^( +)# B7_CACHE_ELIGIBLE:[^\n]*$',lambda m:m.group(1)+'print("ARENA_B7_CACHE",flush=True) # telemetry',src,flags=re.M)
        if 'self.c7_lead_calls = self.c7_lead_changed = 0' in src:
            k='    def on_hand_end(self, game_info, current_state):'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if game_info.round_num==1000: print("ARENA_C7_COUNTS",self.profile.c7_lead_calls,self.profile.c7_lead_changed,self.profile.c7_lead_abs,flush=True)')
        for tag in ('A8_OPEN_TO_PROTECTED_LIMP','A8_LIMP_TO_OPEN','A8_LIMP_TO_FOLD','D8_CHANGED','E8_ELIGIBLE','E8_ESTIMATED','E8_CHECK_BET','E8_BET_CHECK'):
            import re
            pattern=r'^( +)# ARENA_'+tag+r'[^\n]*$'
            src=re.sub(pattern,lambda m:m.group(1)+'print("ARENA_'+tag+'",flush=True) # telemetry',src,flags=re.M)
        if '# B8_PUBLIC_UPDATE' in src:
            k='                    if guesses is not None:  # B8_PUBLIC_UPDATE'
            assert src.count(k)==1
            src=src.replace(k,k+'\n                        print("ARENA_B8_UPDATE",flush=True)')
        if 'self.c8_lead_calls = self.c8_lead_changed = 0' in src:
            k='    def on_hand_end(self, game_info, current_state):'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if game_info.round_num==1000: print("ARENA_C8_COUNTS",self.profile.c8_lead_calls,self.profile.c8_lead_changed,self.profile.c8_lead_abs,flush=True)')
        for tag in ('A9_FLAT_TO_FOLD','A9_FOLD_TO_FLAT','D9_CHANGED','E9_ELIGIBLE','E9_CALIBRATED','E9_OBSERVED','E9_FOLD_CALL','E9_CALL_FOLD','E10_PRICE_ELIGIBLE','E10_RECALIBRATED','E10_CALL_LEAVE','D10_CHANGED','A11_WEIGHTED_PRICE_LIMP','E11_ELIGIBLE','E11_SUPPORTED','E11_FOLD_CALL','A12_FOLD_TO_CALL','A12_FOLD_TO_CHECK'):
            import re
            pattern=r'^( +)# ARENA_'+tag+r'[^\n]*$'
            src=re.sub(pattern,lambda m:m.group(1)+('print("ARENA_A12_PRICE",info.round_num if info else 0,s.opp_wager,s.cost_to_call,flush=True) # ARENA_A12_FOLD_TO_CALL' if tag=='A12_FOLD_TO_CALL' else 'print("ARENA_'+tag+'",flush=True) # telemetry'),src,flags=re.M)
        if '# B9_DROP_USED:' in src:
            import re
            src=re.sub(r'^( +)# B9_DROP_USED:[^\n]*$',lambda m:m.group(1)+'print("ARENA_B9_DROP_USED",flush=True) # telemetry',src,flags=re.M)
        if 'self.c9_checks = self.c9_leads = self.c9_shape_changes = self.c9_rows = 0' in src:
            k='    def on_hand_end(self, game_info, current_state):'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if game_info.round_num==1000: print("ARENA_C9_COUNTS",self.profile.c9_checks,self.profile.c9_leads,self.profile.c9_shape_changes,self.profile.c9_rows,flush=True)')
        if '# B10_CONTEXT_MIX:' in src:
            k='        observed = p.b10_offer_rate(s.board,s.doomed_card,global_observed)'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if abs(observed-global_observed)>1e-9 and p.counts["offer"][1]>0: print("ARENA_B10_CHANGED",flush=True)')
        if 'self.c10_turn_calls_seen = self.c10_price_adjusted = self.c10_rows = 0' in src:
            k='    def on_hand_end(self, game_info, current_state):'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if game_info.round_num==1000: print("ARENA_C10_COUNTS",self.profile.c10_turn_calls_seen,self.profile.c10_price_adjusted,self.profile.c10_rows,flush=True)')
        if '# B13_EARLY_SAC_GUARD' in src:
            k='        policy = p.guillotine_policy()  # B13_EARLY_SAC_GUARD'
            assert src.count(k)==1
            src=src.replace(k,k+'\n        if policy != p.policies: print("ARENA_B13_GUARD",flush=True)')
        path.write_text(src)
        paths[n,seed]=path

def features(r,seat):
    cnt=Counter()
    for h in r.hands:
        pf=[e for e in h.history if e['street']==0 and e['action']!='blind']
        own_limp=False; opp_raised=False; own_raised=False
        for e in pf:
            if e['seat']!=seat:
                if e['action']=='raise':opp_raised=True
                continue
            action=e['action']
            if opp_raised and action in ('fold','call','raise'):
                cnt['face_raise']+=1;cnt['fold_raise']+=action=='fold'
                if own_limp and not own_raised:
                    cnt['face_raise_after_limp']+=1;cnt['fold_raise_after_limp']+=action=='fold'
                opp_raised=False
            if action=='call' and not own_raised and not any(x['action']=='raise' for x in pf[:pf.index(e)]):
                own_limp=True
            if action=='raise':own_raised=True;cnt['preflop_raise']+=1
            if action=='fold':cnt['preflop_fold']+=1
        if len(h.dealt_board)>=3:cnt['flop_seen']+=1
        if len(h.dealt_board)>=5:cnt['river_seen']+=1
        if h.showdown:cnt['showdown_net']+=h.net[seat]
        elif any(e['seat']==seat and e['action']=='fold' for e in pf):cnt['preflop_fold_net']+=h.net[seat]
    return {k:cnt[k] for k in ['face_raise','fold_raise','face_raise_after_limp','fold_raise_after_limp','preflop_raise','preflop_fold','flop_seen','river_seen','showdown_net','preflop_fold_net']}

def play(job):
    a,b,seed,swap=job
    if swap:a,b=b,a
    start=time.monotonic()
    r=run_match(paths[a,seed],paths[b,seed],seed,game=Game(hands=1000))
    st=r.stats();net=st['net']['a']
    row=dict(stage=stage,a=a,b=b,seed=seed,swapped=int(swap),hands=st['hands'],net_a=net,score_a=1/(1+math.exp(-net/7000)),time_a_ms=st['time_ms']['a'],time_b_ms=st['time_ms']['b'],illegal_a=st['illegal']['a'],illegal_b=st['illegal']['b'],timeouts_a=st['timeouts']['a'],timeouts_b=st['timeouts']['b'],outcome_a=r.outcome['a'].category,outcome_b=r.outcome['b'].category,showdowns=st['showdowns'],sacs_a=st['sacrifices']['a'],sacs_b=st['sacrifices']['b'],elapsed_s=round(time.monotonic()-start,3))
    for seat in ('a','b'):
        out=r.output[seat]
        if not isinstance(out,bytes):out=str(out).encode()
        row[f'{seat}_d_blend_activations']=out.count(b'ARENA_D_BLEND')
        row[f'{seat}_e_raise_gate_proposals']=out.count(b'ARENA_E_RAISE')
        row[f'{seat}_e_raise_gate_pass']=out.count(b'ARENA_E_RAISE 1')
        row[f'{seat}_a4_changed']=out.count(b'ARENA_A4_CHANGED')
        row[f'{seat}_b4_exact']=out.count(b'ARENA_B4_EXACT 1')
        import re
        m=re.search(rb'ARENA_C4_COUNTS (\d+) (\d+) (\d+) ([0-9.eE+-]+)',out)
        row[f'{seat}_c4_rows']=int(m.group(1)) if m else 0
        row[f'{seat}_c4_changed']=int(m.group(2)) if m else 0
        row[f'{seat}_c4_streets']=int(m.group(3)) if m else 0
        row[f'{seat}_d4_refined']=out.count(b'ARENA_D4_REFINED')
        for tag in ('A5_OPEN_SIZE_CHANGED','D5_CHANGED','E5_ELIGIBLE','E5_COMPARE','E5_CHEAP_PROBE','E5_DOWNSIZE'):
            row[f'{seat}_{tag.lower()}']=out.count(('ARENA_'+tag).encode())
        row[f'{seat}_b5_exposed']=out.count(b'ARENA_B5_EXPOSED')
        row[f'{seat}_b5_active']=out.count(b'ARENA_B5_EXPOSED 1')
        for tag in ('A6_DEAD_LIMP_CHANGED','D6_CHANGED','E6_ELIGIBLE','E6_ESTIMATED','E6_FOLD_CALL','E6_CALL_FOLD'):
            row[f'{seat}_{tag.lower()}']=out.count(('ARENA_'+tag).encode())
        row[f'{seat}_b6_eligible']=out.count(b'ARENA_B6 ')
        row[f'{seat}_b6_changed']=out.count(b'ARENA_B6 1')
        for tag in ('A7_VALUE_LIMP_CHANGED','D7_CHANGED','E7_ELIGIBLE','E7_ESTIMATED','E7_CHECK_BET','E7_BET_CHECK'):
            row[f'{seat}_{tag.lower()}']=out.count(('ARENA_'+tag).encode())
        row[f'{seat}_b7_cache_eligible']=out.count(b'ARENA_B7_CACHE')
        for tag in ('A8_OPEN_TO_PROTECTED_LIMP','A8_LIMP_TO_OPEN','A8_LIMP_TO_FOLD','D8_CHANGED','E8_ELIGIBLE','E8_ESTIMATED','E8_CHECK_BET','E8_BET_CHECK'):
            row[f'{seat}_{tag.lower()}']=out.count(('ARENA_'+tag).encode())
        row[f'{seat}_b8_updates']=out.count(b'ARENA_B8_UPDATE')
        for tag in ('A9_FLAT_TO_FOLD','A9_FOLD_TO_FLAT','D9_CHANGED','E9_ELIGIBLE','E9_CALIBRATED','E9_OBSERVED','E9_FOLD_CALL','E9_CALL_FOLD','E10_PRICE_ELIGIBLE','E10_RECALIBRATED','E10_CALL_LEAVE','D10_CHANGED','A11_WEIGHTED_PRICE_LIMP','E11_ELIGIBLE','E11_SUPPORTED','E11_FOLD_CALL','A12_FOLD_TO_CALL','A12_FOLD_TO_CHECK'):
            row[f'{seat}_{tag.lower()}']=out.count(('ARENA_'+tag).encode())
        row[f'{seat}_b9_drop_used']=out.count(b'ARENA_B9_DROP_USED')
        row[f'{seat}_b10_changed']=out.count(b'ARENA_B10_CHANGED')
        row[f'{seat}_b13_guard']=out.count(b'ARENA_B13_GUARD')
        price_rows=[(int(h),int(price),int(cost)) for h,price,cost in re.findall(rb'ARENA_A12_PRICE (\d+) (\d+) (\d+)',out)]
        row[f'{seat}_a12_fold_to_call']=len(price_rows)
        hand_max={}
        for h,price,cost in price_rows:
            hand_max[h]=max(hand_max.get(h,0),price)
        for name,lo,hi in [('lt250',0,250),('250_499',250,500),('500_999',500,1000)]:
            pts=[(h,p,c) for h,p,c in price_rows if lo<=p<hi]
            row[f'{seat}_a12_price_{name}']=len(pts)
            row[f'{seat}_a12_cost_{name}']=sum(c for h,p,c in pts)
            row[f'{seat}_a12_realized_handnet_{name}']=sum(r.hands[h-1].net[seat] for h,p in hand_max.items() if lo<=p<hi and 1<=h<=len(r.hands))

        m10=re.search(rb'ARENA_C10_COUNTS (\d+) (\d+) (\d+)',out)
        for i,key in enumerate(('calls_seen','price_adjusted','rows'),1):row[f'{seat}_c10_{key}']=int(m10.group(i)) if m10 else 0

        m9=re.search(rb'ARENA_C9_COUNTS (\d+) (\d+) (\d+) (\d+)',out)
        for i,key in enumerate(('checks','leads','shape_changes','rows'),1):row[f'{seat}_c9_{key}']=int(m9.group(i)) if m9 else 0
        m8=re.search(rb'ARENA_C8_COUNTS (\d+) (\d+) ([0-9.eE+-]+)',out)
        row[f'{seat}_c8_lead_calls']=int(m8.group(1)) if m8 else 0
        row[f'{seat}_c8_lead_changed']=int(m8.group(2)) if m8 else 0
        m7=re.search(rb'ARENA_C7_COUNTS (\d+) (\d+) ([0-9.eE+-]+)',out)
        row[f'{seat}_c7_lead_calls']=int(m7.group(1)) if m7 else 0
        row[f'{seat}_c7_lead_changed']=int(m7.group(2)) if m7 else 0
        m=re.search(rb'ARENA_C6_COUNTS (\d+) (\d+) (\d+)',out)
        for i,key in enumerate(('streets','rows','changed'),1):row[f'{seat}_c6_{key}']=int(m.group(i)) if m else 0
        for tag in ('ELIGIBLE','CHECK_MIN','CHECK_EDGE','CAP'):
            row[f'{seat}_e4_{tag.lower()}']=out.count(('ARENA_E4_'+tag).encode())
    row.update({f'a_{k}':v for k,v in features(r,'a').items()})
    row.update({f'b_{k}':v for k,v in features(r,'b').items()})
    return row

jobs=[(a,b,s,sw) for a,b in pairs for s in seeds for sw in (False,True)]
existing=[]
outpath=Path(out)
if outpath.exists() and outpath.stat().st_size:
    with outpath.open(newline='') as old:existing=list(csv.DictReader(old))
    expected={(b if sw else a,a if sw else b,int(seed),int(sw)) for a,b,seed,sw in jobs}
    prior={(r['a'],r['b'],int(r['seed']),int(r['swapped'])) for r in existing}
    assert len(prior)==len(existing) and prior.issubset(expected)
    assert all(r['stage']==stage and int(r['hands'])==1000 and None not in r and all(v is not None for v in r.values()) for r in existing)
    jobs=[(a,b,seed,sw) for a,b,seed,sw in jobs if (b if sw else a,a if sw else b,int(seed),int(sw)) not in prior]
    print("Resuming:",len(existing),"completed,",len(jobs),"left",flush=True)
with open(out,'a' if existing else 'w',newline='') as f,ThreadPoolExecutor(max_workers=1) as ex:
    writer=csv.DictWriter(f,fieldnames=existing[0].keys()) if existing else None
    for fut in as_completed([ex.submit(play,j) for j in jobs]):
        row=fut.result()
        if writer is None:writer=csv.DictWriter(f,fieldnames=row.keys());writer.writeheader()
        writer.writerow(row);f.flush()
        print(row,flush=True)
