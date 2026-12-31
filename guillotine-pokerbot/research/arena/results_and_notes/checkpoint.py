"""Save versioned archive with all completed arena results and live candidates."""
import csv,json,sys,zipfile,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1];p=root/'five_agent_arena';eng=root/'engine-guillotine'
tag=sys.argv[1]; state=json.loads((p/'STATE.json').read_text())
file=p/f'Guillotine_arena_{tag}.zip'
sources=[f for f in (eng/'bots').glob('arena_*.py') if not f.name.startswith('arena_test_')]
names=['guillotine_v4','guillotine_v5_grouped','guillotine_v6_lookahead','guillotine_v7','guillotine_v8','guillotine_v9','guillotine_v10_strict','n2_small_large','v6_holdout_switch2','v6_huge_polar','n3_polar_check','n1_sac_switch','arena_stress_v7_pressure']
sources += [eng/'bots'/f'{n}.py' for n in names]
with zipfile.ZipFile(file,'w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(p.glob('*')):
        if f.is_file() and f.suffix in ('.md','.csv','.txt','.json','.py') and f.stat().st_size>0:
            z.write(f,'results_and_notes/'+f.name)
    for f in sorted((p/'ladder_analysis_a13').glob('*')):
        if f.is_file() and f.suffix in ('.md','.csv','.txt','.json','.py'):z.write(f,'ladder_a13_analysis/'+f.name)
    for f in sorted((p/'ladder_analysis_a12').glob('*')):
        if f.is_file() and f.suffix in ('.md','.csv','.txt','.json','.py'):z.write(f,'ladder_a12_analysis/'+f.name)
    for f in sorted((p/'ladder_analysis_a8').glob('*')):
        if f.is_file() and f.suffix in ('.md','.csv','.txt','.json','.py'):z.write(f,'ladder_a8_analysis/'+f.name)
    for f in ['arena_tournament.py','arena_summary.py','arena_validate.py','arena_tournament_telemetry.py','arena_tournament_g4.py','arena_tournament_g5.py','arena_tournament_g6.py','arena_validate_v2.py','arena_tournament_g6_resume.py','arena_tournament_g7_resume.py','arena_tournament_g8_resume.py','arena_tournament_g9_resume.py','arena_tournament_g10_resume.py','arena_tournament_cap_resume.py','arena_tournament_final_resume.py','arena_validate_strict.py']:
        z.write(eng/f,f)
    for f in sorted(set(sources)):z.write(f,'bots/'+f.name)
    z.write(eng/'bots'/state['recommended'],'recommended_bot.py')
    z.write(eng/'bots'/'guillotine_v7.py','fallback_v7.py')
    if 'leading_challenger' in state:z.write(eng/'bots'/state['leading_challenger'],'leading_challenger.py')
with zipfile.ZipFile(file) as z:assert z.testzip() is None
print(file,file.stat().st_size,hashlib.sha256(file.read_bytes()).hexdigest())
