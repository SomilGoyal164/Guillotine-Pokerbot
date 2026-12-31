import csv,gzip,math,statistics as st,collections,sys,json
from pathlib import Path
from zipfile import ZipFile
from pkbot import tell
from eval7 import Card,evaluate

p=Path(__file__).resolve().parents[1]
inputs=p/'ladder_inputs';out=p/'ladder_analysis_a12';out.mkdir(exist_ok=True)
names={'v11':'A12'}
C=collections.Counter
stats=collections.defaultdict(C)
matchrows=[]
# anonymous stable labels for comparison; exact official version ID retained, not names
opp_ids={}
def get_opp(n):
 if n not in opp_ids:opp_ids[n]=f'P{len(opp_ids)+1:03d}'
 return opp_ids[n]
def pair(v):return v['a'],v['b']
def metric(s,key,value=1):s[key]+=value
def hand_strength(cards):return evaluate([Card(c) for c in cards])
# Preserve exact anonymous opponent grouping from prior parser's same archive order.
for ver in ('v5','v6','v7','v10'):
 with ZipFile(inputs/f'pokerbots_{ver}_logs.zip') as z:
  for filename in z.namelist():
   if not filename.endswith('.tell.gz'):continue
   lines=gzip.decompress(z.read(filename)).decode().splitlines()
   h=tell._header(iter(lines[:3]))
   own=[k for k in ('a','b') if h[k].strip().casefold()=='your player name']
   assert len(own)==1
   get_opp(h['b' if own[0]=='a' else 'a'])
for ver,name in names.items():
 for archive in [inputs/f'pokerbots_{ver}_logs.zip']:
  with ZipFile(archive) as z:
   for filename in z.namelist():
    if not filename.endswith('.tell.gz'):continue
    lines=gzip.decompress(z.read(filename)).decode().splitlines()
    header=tell._header(iter(lines[:3]));footer=tell.parse_fields(lines[-1][3:]) if lines[-1].startswith('#= ') else None
    assert footer is not None,(ver,filename)
    own=[k for k in ('a','b') if header[k].strip().casefold()=='your player name']
    assert len(own)==1,(filename,own)
    seat=own[0];opp='b' if seat=='a' else 'a';sign=1 if seat=='a' else -1
    versions=header['versions'];op=get_opp(header[opp]);stt=stats[name];m=C()
    n=footer['net'][seat];score=1/(1+math.exp(-n/7000))
    row=dict(bot=name,log=ver,match=header['match'],started=header['started'],seat=seat,own_version=versions[seat],opp_version=versions[opp],opp_id=op,net=n,score=score,hands=footer['hands'],showdowns=footer['showdowns'],time_ms=footer['time_ms'][seat],illegal=footer['illegal'][seat],timeouts=footer['timeouts'][seat])
    net_check=0;hands=0
    for line in lines[3:-1]:
     if not line or line.startswith('#'):continue
     h=tell.parse_hand(line);net=h.net*sign;net_check+=net;hands+=1
     m['hands']+=1;m['net']+=net
     btn=h.button.lower();sb=header['sb'];bb=header['bb'];stack=header['stack']
     invested={btn:sb,('b' if btn=='a' else 'a'):bb};w=invested.copy();street=0
     pf=h.segments[0].actions;pre_raises=0;own_limp=False;own_raised=False
     if btn==seat:
      m['sb_hands']+=1
      if pf and pf[0].by==seat:m['sb_'+pf[0].action]+=1
     else:m['bb_hands']+=1
     if len(h.board)>=3:m['flop_seen']+=1
     if len(h.board)>=4:m['turn_seen']+=1
     if len(h.board)==5:m['river_seen']+=1
     g=h.guillotine
     if g:
      a=getattr(g,seat);b=getattr(g,opp);m['guillotine']+=1;m['own_offer']+=a!='k';m['opp_offer']+=b!='k'
      m['g_'+('both' if a!='k' and b!='k' else 'mine' if a!='k' else 'theirs' if b!='k' else 'neither')]+=1
     for i,seg in enumerate(h.segments):
      if seg.kind=='guillotine':continue
      street=0 if i==0 else 3 if i==1 else 4 if i==2 else 5
      if i:w={'a':0,'b':0}
      previous=None;previous_opp_action=None
      for a in seg.actions:
       me=a.by;other='b' if me=='a' else 'a';cost=max(w[other]-w[me],0);pot=sum(invested.values())
       fraction=cost/max(1,pot-cost)
       if street==0:
        if me==seat and a.action=='call' and pre_raises==0 and btn==seat:own_limp=True
        if me==seat and cost and pre_raises:
         m['pf_raise_faced']+=1;m['pf_raise_'+a.action]+=1
         if own_limp and not own_raised:
          m['limp_raise_faced']+=1;m['limp_raise_'+a.action]+=1
          psize=w[opp];bucket='80' if psize==80 else 'small' if psize<80 else '120' if psize<=120 else 'large'
          m[f'limp_{bucket}_faced']+=1;m[f'limp_{bucket}_{a.action}']+=1
         if own_raised and pre_raises>=2:
          m['reraised_faced']+=1;m['reraised_'+a.action]+=1
        if me==seat and a.action=='fold':
         m['pf_fold_net']+=net;m['pf_folds']+=1
         if own_limp and pre_raises:m['limp_fold_net']+=net
        if a.action=='raise':
         pre_raises+=1
         if me==seat:own_raised=True
       elif me==seat and cost:
        lab={3:'flop',4:'turn',5:'river'}[street]
        m[lab+'_faced']+=1;m[lab+'_'+a.action]+=1
        if street==4 and fraction>=1.08:
         m['turn_over_faced']+=1;m['turn_over_'+a.action]+=1
         if a.action=='call':
          m['turn_over_call_net_delta']+=net+invested[seat]
        if street==4 and .65<=fraction<1.08:
         m['turn_near_faced']+=1;m['turn_near_'+a.action]+=1
        if street==5 and (invested[opp]==stack or cost>=stack-invested[seat]):
         m['river_allin_faced']+=1;m['river_allin_'+a.action]+=1
         if a.action=='call':m['river_allin_call_delta']+=net+invested[seat]
       # True counterfactual check on river when checked-to and both original cards known.
       if street==5 and me==seat and cost==0 and a.action=='raise' and g and getattr(g,opp)!='k' and previous_opp_action=='check':
        h1=list(h.holes[seat]);h2=list(h.holes[opp]);board=h.final_board
        if '??' not in h1+h2:
         if not g.cut:
          if getattr(g,seat)!='k':h1.remove(getattr(g,seat))
          if getattr(g,opp)!='k':h2.remove(getattr(g,opp))
         x=hand_strength(board+h1);y=hand_strength(board+h2)
         share=1 if x>y else 0 if x<y else .5
         checknet=share*pot-invested[seat]
         m['river_offer_check_bets']+=1;m['river_offer_check_bet_delta']+=net-checknet
       if a.action=='raise':
        inc=a.to-w[me];invested[me]+=inc;w[me]=a.to
       elif a.action=='call':invested[me]+=cost;w[me]+=cost
       if me==opp:previous_opp_action=a.action
       previous=a
     if any(a.forced=='x' for seg in h.segments if seg.kind=='bet' for a in seg.actions if a.by==seat):m['crash_forced_hands']+=1
    assert hands==footer['hands'] and net_check==n,(filename,hands,net_check,n)
    stt.update(m);matchrows.append({**row,**dict(m)})
    # progress every 25 files
    if len(matchrows)%25==0:print('parsed',len(matchrows),flush=True)
# Fill absent per-match counters as zeros, export anonymous rows
cols=list(dict.fromkeys(k for row in matchrows for k in row))
with (out/'match_summary.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols,restval=0);w.writeheader();w.writerows(matchrows)
(out/'totals.json').write_text(json.dumps({k:dict(v) for k,v in stats.items()},indent=2))
print('Done',len(matchrows),sum(r['hands'] for r in matchrows),'hands')
