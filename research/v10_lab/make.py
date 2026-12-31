from pathlib import Path
def make(name,read,cfr,trap):
 t=Path('guillotine_v9.py').read_text()
 def edit(a,b):
  nonlocal t
  assert t.count(a)==1,a
  t=t.replace(a,b)
 edit('Guillotine V9 | adaptive opening and river play','Guillotine V10 | CFR+ river prior and adaptive defense')
 edit('Built on D1','Built on V9')
 edit('class Profile:',f'USE_READS, USE_CFR, USE_TRAP = {read}, {cfr}, {trap}\n'+Path('table.inc').read_text()+'\n'+Path('defense.inc').read_text()+'class Profile:')
 edit('        last_bet = big_action = None','        last_bet = big_action = first_size = None')
 edit('                            self.observe("limp_fold", act == "fold")','''                            self.observe("limp_fold", act == "fold")
                            self.observe("backraise", act == "raise")''')
 edit('                        if extra > 0:', '''                        if extra > 0 and not raises and base > 0:
                            first_size = signature(extra/base)
                            self.observe(('seen_size',first_size),True)
                        if extra > 0:''')
 edit('            weak = final_rank < .48','''            weak = final_rank < .48
            if first_size is not None and key == "lead":
                self.observe(('show_size',first_size), weak)''')
 edit('            extra = clip((give_up-.46)/.24)','''            extra = clip((give_up-.46)/.24)
            if USE_TRAP and p.counts['backraise'][1] >= 5:
                risk = clip((p.rate('backraise',.08,6)-.16)/.31)
                if pct > .36-.24*risk and risk > 0 and rng.random() < risk:
                    return ActionCheck()''')
 edit('        if eq < odds + margin and not unbeaten:', '''        if final and not reraise and not closed and not unbeaten:
            margin -= response_shift(p, original, fraction,
                                     s.opp_sacrificed_card or s.my_sacrificed_card)
        if eq < odds + margin and not unbeaten:''')
 Path(name+'.py').write_text(t)
make('guillotine_v10',True,True,True)
make('cfr_only',False,True,False)
make('reads',True,True,False)
