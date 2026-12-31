from pathlib import Path
root=Path(__file__).resolve().parents[1]/'engine-guillotine'
src=(root/'bots/guillotine_v4.py').read_text()
needle='    if cost:\n        if cannot_win and eq == 0:'
assert src.count(needle)==1
src=src.replace(needle,'''    # Synthetic stress bot: vary sizing by board and hand strength,
    # frequent quarter-pot pressure on flop and polarized turn raises.
    if not final and not cost:
        if street==3 and eq>.28 and rng.random()<.76:
            return mixed_bet(s,rng,.28)
        if street==4 and (eq>.78 or (eq<.30 and rng.random()<.34)):
            return mixed_bet(s,rng,1.25)
    if cost:
        if cannot_win and eq == 0:''')
(root/'bots/n2_small_large.py').write_text(src)
h=(root/'night1_guard_tournament.py').read_text().replace('night1_test_copies','night2_test_copies')
needle='        p=folder/(s+\'.py\');p.write_text(src);paths[s,seed]=p'
assert h.count(needle)==1
h=h.replace(needle,'''        if '    group_size=8' in src:
            src=src.replace('def runout_equity(s, p, rng, budget, draws=None):','N2_COUNTS=[0,0,0,0]\\n\\ndef runout_equity(s, p, rng, budget, draws=None):')
            src=src.replace('    samples=[]\\n','    N2_COUNTS[0]+=1\\n    N2_COUNTS[1]+=groups\\n    N2_COUNTS[2]+=int(s.pot+2*s.cost_to_call<=45)\\n    N2_COUNTS[3]+=int(s.pot+2*s.cost_to_call>=260)\\n    samples=[]\\n',1)
            src=src.replace('    def on_hand_end(self, game_info, current_state):','    def on_hand_end(self, game_info, current_state):\\n        if game_info.round_num==1000: print("N2_COUNTS",*N2_COUNTS,flush=True)')
        p=folder/(s+'.py');p.write_text(src);paths[s,seed]=p''')
h=h.replace('    return dict(candidate=c','    import re\n    m=re.search(rb"N2_COUNTS (\\d+) (\\d+) (\\d+) (\\d+)",output)\n    counts=list(map(int,m.groups())) if m else [0]*4\n    return dict(calls=counts[0],groups=counts[1],low=counts[2],high=counts[3],candidate=c')
(root/'night2_tournament.py').write_text(h)
