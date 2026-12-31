from pathlib import Path
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import csv
import verify
verify.BOT=Path('strict.py').resolve()
sha=sha256(verify.BOT.read_bytes()).hexdigest()
out=Path('strictrun')
out.mkdir(exist_ok=True)
with (out/'engine.csv').open('w',newline='') as f:
 for i,(seed,s) in enumerate((seed,s) for seed in (390712,93642) for s in 'ab'):
  row=verify.trial((out,'v9',seed,s,sha))
  if i==0:
   writer=csv.DictWriter(f,fieldnames=list(row))
   writer.writeheader()
  writer.writerow(row)
  f.flush()
  print(row,flush=True)
