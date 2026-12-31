from pathlib import Path
root=Path(__file__).resolve().parents[1]/'engine-guillotine'
base=(root/'bots/guillotine_v5_grouped.py').read_text()
needle='    groups=max(6,int(budget*(50 if draw==2 else 55)))'
assert base.count(needle)==1
for name,low,high in [('guillotine_n2_efficient',.48,1.15),('guillotine_n2_reinvest',.48,1.75)]:
    replacement=f'''    # Allocate fewer boards to routine small pots, preserving full
    # opponent groups. Spend saved effort on consequential decisions.
    # This is a heuristic computation budget, not a confidence guarantee.
    exposure=s.pot+2*s.cost_to_call
    importance=clip((exposure-45)/215)
    scale={low}+({high}-{low})*importance
    groups=max(6,int(budget*scale*(50 if draw==2 else 55)))'''
    src=base.replace(needle,replacement).replace('Guillotine V5', 'Guillotine N2 resource allocation',1)
    (root/'bots'/f'{name}.py').write_text(src)
