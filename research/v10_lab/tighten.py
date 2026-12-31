from pathlib import Path
src=Path('guillotine_v10.py').read_text()
key='    evidence = clip(n/6)'
assert src.count(key)==1
Path('strict.py').write_text(src.replace(key,'''    # Require repeated shown hands before reacting to the strength label.
    # Folded hands can establish a sizing habit, never a bluff label.
    evidence = clip((n-2)/6)''').replace('if size >= 1.2:', 'if size >= 1.2 and repeats >= 7:'))
