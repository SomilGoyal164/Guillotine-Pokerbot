import csv, statistics as st, json, collections, random
from zipfile import ZipFile
def rd(p):return list(csv.DictReader(open(p)))
old=rd('ladder_analysis/match_summary.csv')+rd('ladder_analysis_a8/match_summary.csv')+rd('ladder_analysis_a12/match_summary.csv');new=rd('ladder_analysis_a13/match_summary.csv')
with ZipFile('ladder_inputs/pokerbots_v12_logs.zip') as z:
 a={'m_'+str(r['match_id']):r for r in csv.DictReader(z.read('index.csv').decode().splitlines())}
assert len(a)==len(new)==36 and all(int(a[r['match']]['net'])==int(r['net']) and a[r['match']]['my_seat'].lower()==r['seat'] and a[r['match']]['my_outcome']=='ok' for r in new)
for name in ['V7','V8','D1','A8','A12','A13']:
 group=[r for r in old+new if r['bot']==name];n=len(group); nets=[int(r['net']) for r in group];g=lambda k:sum(int(r.get(k,0) or 0) for r in group)
 print(name,n,'version',set(r['own_version'] for r in group),'wins',sum(x>0 for x in nets),'score',round(st.mean(float(r['score']) for r in group),4),'net',sum(nets),'median',st.median(nets),'deep',sum(x< -15000 for x in nets),'mean_loss',st.mean(x for x in nets if x<0),'time',st.mean(int(r['time_ms']) for r in group),max(int(r['time_ms']) for r in group),'errors',g('illegal'),g('timeouts'),g('crash_forced_hands'))
 print('fold pre',g('pf_raise_fold'),g('pf_raise_faced'),'limp',g('limp_raise_fold'),g('limp_raise_faced'),'80',g('limp_80_fold'),g('limp_80_faced'),'limp fold loss',g('limp_fold_net')/n,'SB open',g('sb_raise'),g('sb_call'),g('sb_fold'),g('sb_hands'))
 print('turn over',g('turn_over_fold'),g('turn_over_faced'),g('turn_over_call'),g('turn_over_call_net_delta'),'river allin',g('river_allin_call'),g('river_allin_faced'),g('river_allin_call_delta'),'sac',g('own_offer'),g('guillotine'))
def gr(rows,k):
 d=collections.defaultdict(list)
 for r in rows:d[tuple(r[x] for x in k)].append(float(r['score']))
 return {k:st.mean(v) for k,v in d.items()}
for name in ['V7','V8','D1','A8','A12']:
 for keys in [['opp_id','opp_version'],['opp_id']]:
  a=gr([r for r in old if r['bot']==name],keys);b=gr(new,keys);common=sorted(a.keys()&b.keys())
  if not common:continue
  dif=[b[k]-a[k] for k in common];rng=random.Random(127)
  bs=sorted(st.mean(rng.choices(dif,k=len(dif))) for _ in range(10000))
  print(name,keys,len(common),round(st.mean(a[k] for k in common),4),round(st.mean(b[k] for k in common),4),'delta',round(st.mean(dif),4),'CI',round(bs[250],4),round(bs[9749],4),'groups improved',sum(x>0 for x in dif))
print('worst A13',[(r['match'],r['net'],r['opp_id'],r['opp_version']) for r in sorted(new,key=lambda r:int(r['net']))[:8]])
print('best A13',[(r['match'],r['net'],r['opp_id'],r['opp_version']) for r in sorted(new,key=lambda r:int(r['net']),reverse=True)[:8]])
