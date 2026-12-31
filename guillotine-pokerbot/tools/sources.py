"""Verify indexed files or rebuild one historical source tree without executing it."""
import argparse
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inside(root, relative):
    target = (root / relative).resolve()
    if not target.is_relative_to(root) or target == root:
        raise ValueError(relative)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restore', metavar='ARCHIVE')
    args = parser.parse_args()
    with (ROOT / 'SOURCES.csv').open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    data = {}
    for row in rows:
        name = row['path']
        if name not in data:
            data[name] = inside(ROOT, name).read_bytes()
        if hashlib.sha256(data[name]).hexdigest() != row['published_sha256']:
            raise SystemExit(f'Changed file: {name}')
    print(f'Validated {len(data)} files across {len(rows)} source entries.')
    if args.restore:
        selected = [r for r in rows if r['source'] == args.restore]
        if not selected:
            parser.error('Use an exact archive name from SOURCES.csv')
        scratch = inside(ROOT, 'scratch')
        dest = inside(scratch, Path(args.restore).stem)
        dest.mkdir(parents=True, exist_ok=False)
        for row in selected:
            out = inside(dest, row['member'])
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open('xb') as handle:
                handle.write(data[row['path']])
        print(f'Restored {len(selected)} files to {dest}')


if __name__ == '__main__':
    main()
