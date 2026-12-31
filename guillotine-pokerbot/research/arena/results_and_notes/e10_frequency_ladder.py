"""Replay opponent first-river action prices from D1 ladder data; no private card use."""
import gzip,collections
from zipfile import ZipFile
from pkbot import tell
from arena_e10_v10 import signature,clip
c=collections.Counter();maxratio=0.;maxshift=0.
archive='../five_agent_arena/ladder_inputs/pokerbots_v7_logs.zip'
with ZipFile(archive) as z:
 for fn in z.namelist():
  if not fn.endswith('.tell.gz'):continue
  ls=gzip.decompress(z.read(fn)).decode().splitlines()
  head=tell._header(iter(ls[:3]))
  me='a' if head['a'].strip().casefold()=='your player name' else 'b'
  op='b' if me=='a' else 'a'
  old={};proper={};clock=0;total=0.
  c['matches']+=1
  for line in ls[3:-1]:
   if not line or line.startswith('#'):continue
   h=tell.parse_hand(line);c['hands']+=1
   if not h.guillotine or len(h.segments)<5:continue
   actions=h.segments[-1].actions
   if h.segments[-1].kind!='bet':continue
   first=next((a for a in actions if a.by==op),None)
   if first is None or first.action not in ('check','raise'):continue
   if first.action=='raise' and any(a.action=='raise' for a in actions[:actions.index(first)]):continue
   # Opponent's first possible lead: all prior betting rounds completed,
   # so both investments match. Reconstruct the public pot.
   base=0
   for j,prev in enumerate(h.segments[:-1]):
    if prev.kind!='bet':continue
    prev_target=head['bb'] if j==0 else 0
    for a in prev.actions:
     if a.action=='raise':prev_target=a.to
    base+=2*prev_target
   if base<=0:continue
   c['lead_opps']+=1
   sig=None
   if first.action=='raise':
    c['lead_bets']+=1
    size=first.to/base;sig=signature(size)
    if 1.2<=size<=2.0:
     c['relevant_bets']+=1
     prev=old.get(sig,0.);val,at=proper.get(sig,(0.,clock));recent=val*.992**(clock-at)
     # Exact frequency contribution before multiplying by unknown
     # weak-show evidence. Thus this is potential, not actual policy change.
     bonus=lambda n:(.065*clip((n-5)/9)*clip(((n+1)/(total+16)-.065)/.14)
                     if n>=7 else 0.)
     diff=bonus(prev)-bonus(recent)
     if diff>1e-9:c['frequency_diff']+=1;c['frequency_delta_sum']+=diff
     if diff>=.005:c['frequency_diff_ge_halfpoint']+=1
     if prev>=7 and recent<7:c['stale_repeat_gate']+=1
     maxshift=max(maxshift,diff)
   clock+=1;total=.992*total+1.
   if sig is not None:
    old[sig]=.992*old.get(sig,0.)+1
    val,at=proper.get(sig,(0.,clock));proper[sig]=(val*.992**(clock-at)+1.,clock)
   if total:
    ratio=sum(old.values())/total;maxratio=max(maxratio,ratio)
    if ratio>1+1e-12:c['old_sum_violations']+=1
    assert sum(v*.992**(clock-t) for v,t in proper.values())<=total+1e-9
print(dict(c))
print("max stale hit/opportunity ratio",maxratio,"max unscaled frequency adjustment difference",maxshift)
