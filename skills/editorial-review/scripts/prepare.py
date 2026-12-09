#!/usr/bin/env python3
"""Prepare an editorial review run: copy the manuscript, slice it, and write the reviewer jobs.

Usage:
  prepare.py [--repo DIR] [--rules FILE] [--run-dir DIR]          whole book
  prepare.py --change BASE [...]     change from merge-base(BASE, HEAD) to the working tree
  prepare.py --pr N [...]            a pull request; it must be checked out (gh pr checkout N)

Writes RUN_DIR/book/ (the only directory reviewers can read), RUN_DIR/jobs.json,
RUN_DIR/map.json (copy file -> source file and first line) and an empty RUN_DIR/findings/.
Prints the run dir and the job list. Nothing in the repo is written.
"""
import argparse, datetime, json, re, subprocess, sys, tempfile
from pathlib import Path
from common import SKILL_DIR, code_fence_mask, die, find_rules, load_rules, manuscript_files, repo_root

PROMPTS = SKILL_DIR / 'prompts'


def prompt(name):
    return (PROMPTS / f'{name}.md').read_text().strip()


def split_chapter(lines, budget):
    """Split into ceil(len/budget) parts of similar size, cutting at the '##' or '###' heading
    (outside fences) nearest each target. Returns a list of (first index, last index exclusive)."""
    k = -(-len(lines) // budget)
    if k <= 1:
        return [(0, len(lines))]
    fence = code_fence_mask(lines)
    heads = [(i, len(m.group(1))) for i, l in enumerate(lines)
             if (m := re.match(r'(#{2,3}) ', l)) and not fence[i]]
    cuts = []
    for j in range(1, k):
        target = j * len(lines) // k
        # nearest heading; a '##' wins over a '###' up to 15% of a part further away
        best = min(heads, key=lambda h: abs(h[0] - target) - (0.15 * len(lines) / k if h[1] == 2 else 0),
                   default=None)
        if best and best[0] > (cuts[-1] if cuts else 0):
            cuts.append(best[0])
    bounds = [0, *cuts, len(lines)]
    return list(zip(bounds, bounds[1:]))


def git(repo, *args):
    r = subprocess.run(['git', *args], cwd=repo, capture_output=True, text=True)
    if r.returncode:
        die(f'git {" ".join(args)}: {r.stderr.strip()}')
    return r.stdout


def change_base(repo, args):
    if args.pr:
        r = subprocess.run(['gh', 'pr', 'view', str(args.pr), '--json', 'headRefOid,baseRefName'],
                           cwd=repo, capture_output=True, text=True)
        if r.returncode:
            die(f'gh pr view {args.pr}: {r.stderr.strip()}')
        info = json.loads(r.stdout)
        head = git(repo, 'rev-parse', 'HEAD').strip()
        if head != info['headRefOid']:
            die(f'PR {args.pr} is not checked out (HEAD {head[:9]}, PR head {info["headRefOid"][:9]}); '
                f'run gh pr checkout {args.pr}')
        base = f'origin/{info["baseRefName"]}'
    else:
        base = args.change
    return git(repo, 'merge-base', base, 'HEAD').strip(), base


def changed_lines(diff):
    """Map path -> set of 1-based new-file line numbers touched (a deletion marks the line after it)."""
    out, path, n = {}, None, 0
    for line in diff.splitlines():
        if line.startswith('+++ '):
            path = line[6:] if line.startswith('+++ b/') else None
        elif line.startswith('@@') and path:
            n = int(re.match(r'@@ -\S+ \+(\d+)', line).group(1))
        elif path and line.startswith('+') and not line.startswith('+++'):
            out.setdefault(path, set()).add(n)
            n += 1
        elif path and line.startswith('-') and not line.startswith('---'):
            out.setdefault(path, set()).add(max(n, 1))
        elif path and line.startswith(' '):
            n += 1
    return out


def ranges(nums):
    nums, out = sorted(nums), []
    for x in nums:
        if out and x <= out[-1][1] + 1:
            out[-1][1] = x
        else:
            out.append([x, x])
    return [f'{a}-{b}' if a != b else f'{a}' for a, b in out]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default='.')
    ap.add_argument('--rules')
    ap.add_argument('--run-dir')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--change', metavar='BASE')
    g.add_argument('--pr', type=int)
    args = ap.parse_args()

    repo = repo_root(args.repo)
    rules_path = find_rules(repo, args.rules)
    cfg, body = load_rules(rules_path)
    files = manuscript_files(repo, cfg)
    run = Path(args.run_dir) if args.run_dir else Path(tempfile.mkdtemp(prefix='editorial-review-'))
    book = run / 'book'
    book.mkdir(parents=True, exist_ok=False)
    (run / 'findings').mkdir()

    # Copy in reading order, splitting long chapters.
    copies = []  # dicts: name, src (repo-relative), start (1-based), lines
    len_of = {}
    for f in files:
        lines = f.read_text().split('\n')
        len_of[str(f.relative_to(repo))] = len(lines)
        parts = split_chapter(lines, cfg['slice-lines'])
        for k, (a, b) in enumerate(parts):
            stem = f.stem + (f'-part{k + 1}' if len(parts) > 1 else '')
            name = f'{len(copies) + 1:02d}-{stem}.md'
            (book / name).write_text('\n'.join(lines[a:b]) + '\n')
            copies.append({'name': name, 'src': str(f.relative_to(repo)), 'start': a + 1, 'lines': b - a})
    (run / 'map.json').write_text(json.dumps(copies, indent=1))

    # Parts of a split chapter are slices of their own; whole chapters are grouped greedily.
    slices, cur, size = [], [], 0
    for c in copies:
        part = c['lines'] < len_of[c['src']]
        if cur and (part or size + c['lines'] > cfg['slice-lines']):
            slices.append(cur)
            cur, size = [], 0
        cur.append(c)
        size += c['lines']
        if part:
            slices.append(cur)
            cur, size = [], 0
    if cur:
        slices.append(cur)

    def slice_key(i, s):
        stems = [re.sub(r'^\d+-', '', c['name'])[:-3] for c in s]
        return f'{i + 1}-' + (stems[0] if len(stems) == 1 else f'{stems[0]}-to-{stems[-1]}')

    context = prompt('context').format(date=datetime.date.today().isoformat(),
                                       pass_note=cfg['pass-note'], rules=body)
    output = prompt('output')
    extra = cfg.get('lenses', [])
    jobs = []

    def add(name, *parts):
        jobs.append({'name': name, 'prompt': '\n\n'.join([context, *parts, output])})

    base = None
    if args.change or args.pr:
        merge_base, base = change_base(repo, args)
        srcs = [str(f.relative_to(repo)) for f in files]
        diff = git(repo, 'diff', merge_base, '--', *srcs)
        if not diff.strip():
            die(f'no manuscript changes since {base}')
        touched = changed_lines(git(repo, 'diff', '-U0', merge_base, '--', *srcs))
        per_copy = {}
        for c in copies:
            hit = {n - c['start'] + 1 for n in touched.get(c['src'], ())
                   if c['start'] <= n < c['start'] + c['lines']}
            if hit:
                per_copy[c['name']] = hit
        (book / 'CHANGE.diff').write_text(diff)
        (book / 'CHANGED.md').write_text(
            '# Changed lines (in this directory\'s files)\n\n' +
            '\n'.join(f'- {n}: lines {", ".join(ranges(v))}' for n, v in per_copy.items()) + '\n')
        size = sum(len(v) for v in per_copy.values())
        changed_names = ', '.join(per_copy)
        change = prompt('change')
        if size < cfg['small-change-lines']:
            add('combined', change, prompt('combined') + f'\n\nChanged files: {changed_names}.')
        else:
            for i, s in enumerate(slices):
                names = [c['name'] for c in s if c['name'] in per_copy]
                if names:
                    fl = ', '.join(names)
                    add(f'copy-{slice_key(i, s)}', change, prompt('copy').format(files=fl))
                    add(f'tech-{slice_key(i, s)}', change, prompt('tech').format(files=fl))
            add('consistency', prompt('consistency'))
            add('reader', change, prompt('reader').format(scope=f'the changed files ({changed_names})'))
        for lens in extra:
            if lens.get('change', True):
                add(f'x-{lens["name"]}', change, lens['prompt'].strip())
    else:
        for i, s in enumerate(slices):
            fl = ', '.join(c['name'] for c in s)
            add(f'copy-{slice_key(i, s)}', prompt('copy').format(files=fl))
            add(f'tech-{slice_key(i, s)}', prompt('tech').format(files=fl))
        if len(slices) > 1:  # with one slice, copy and tech already read everything
            add('whole-book', prompt('whole'))
        add('reader', prompt('reader').format(scope='all the files'))
        for lens in extra:
            add(f'x-{lens["name"]}', lens['prompt'].strip())

    meta = {'repo': str(repo), 'rules': str(rules_path), 'model': cfg['model'], 'jobs': cfg['jobs'],
            'mode': f'change since {base}' if base else 'whole book'}
    (run / 'jobs.json').write_text(json.dumps({'meta': meta, 'jobs': jobs}, indent=1))
    print(f'run dir: {run}')
    print(f'mode: {meta["mode"]}; {len(copies)} files in {len(slices)} slices; '
          f'{len(jobs)} jobs on {cfg["model"]}, {cfg["jobs"]} at a time')
    for j in jobs:
        print(f'  {j["name"]}')


if __name__ == '__main__':
    main()
