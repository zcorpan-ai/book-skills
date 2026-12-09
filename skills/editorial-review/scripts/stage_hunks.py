#!/usr/bin/env python3
"""Stage only the hunks whose added or removed lines contain one of the given markers.

Usage: stage_hunks.py MARKER [MARKER ...]      or      stage_hunks.py -f MARKERFILE
Use it to split a working tree with many fixes into separate commits (copyedits vs. each
technical fix). Hunks come from `git diff -U0`, so nearby edits stay separate. A marker is
plain text (no regex) from the new or the old side of the hunk; one per line in MARKERFILE.
Fails without staging anything if a marker matches no hunk.
"""
import argparse, subprocess, sys

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('markers', nargs='*')
ap.add_argument('-f', '--file')
args = ap.parse_args()
markers = list(args.markers)
if args.file:
    markers += [m for m in open(args.file).read().split('\n') if m]
if not markers:
    ap.error('no markers')
diff = subprocess.run(['git', 'diff', '-U0', '--no-color'], capture_output=True, text=True, check=True).stdout

out, header, hunk, used = [], [], [], set()


def flush():
    global hunk
    if hunk:
        changed = '\n'.join(l[1:] for l in hunk if l.startswith(('+', '-')))
        hit = [m for m in markers if m in changed]
        if hit:
            used.update(hit)
            if header:
                out.extend(header)
                header.clear()
            out.extend(hunk)
    hunk = []


for line in diff.split('\n'):
    if line.startswith('diff --git'):
        flush()
        header = [line]
    elif line.startswith(('index ', '--- ', '+++ ', 'new file', 'deleted file', 'old mode', 'new mode')) and not hunk:
        header.append(line)
    elif line.startswith('@@'):
        flush()
        hunk = [line]
    elif hunk and line.startswith(('+', '-', ' ', '\\')):
        hunk.append(line)
flush()

missing = [m for m in markers if m not in used]
if missing:
    sys.exit('unmatched markers: ' + repr(missing))
subprocess.run(['git', 'apply', '--cached', '--unidiff-zero', '-'], input='\n'.join(out) + '\n', text=True, check=True)
print(f'staged hunks for {len(used)} markers')
