"""Shared helpers: rules file parsing, repo discovery, text cleaning."""
import os, re, subprocess, sys, tomllib
from pathlib import Path

RULES_NAME = 'editorial-review.md'
SKILL_DIR = Path(__file__).resolve().parent.parent

DEFAULTS = {
    'manuscript': 'manuscript',
    'exclude': [],
    'slice-lines': 1200,
    'small-change-lines': 150,
    'model': 'opus',
    'jobs': 8,
    'build': '',
    'rendered': [],
    'style-guide': [],
    'pass-note': 'This is an editorial pass before publication.',
}


def die(msg):
    sys.exit(f'error: {msg}')


def repo_root(start='.'):
    r = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=start,
                       capture_output=True, text=True)
    return Path(r.stdout.strip()) if r.returncode == 0 else Path(start).resolve()


def load_rules(path):
    """Return (config dict, Markdown body) from a rules file with +++ TOML front matter."""
    text = Path(path).read_text()
    m = re.match(r'\+\+\+\n(.*?)\n\+\+\+\n?(.*)', text, re.S)
    if not m:
        die(f'{path}: expected TOML front matter between +++ lines')
    try:
        cfg = tomllib.loads(m.group(1))
    except tomllib.TOMLDecodeError as e:
        die(f'{path}: {e}')
    return {**DEFAULTS, **cfg}, m.group(2).strip()


def find_rules(repo, rules=None):
    p = Path(rules) if rules else Path(repo) / RULES_NAME
    if not p.exists():
        die(f'no rules file at {p}; see reference/first-use.md')
    return p


def manuscript_files(repo, cfg):
    """Chapter paths in reading order."""
    mdir = Path(repo) / cfg['manuscript']
    if 'files' in cfg:
        names = cfg['files']
    elif 'order' in cfg:
        names = [l.strip() for l in (Path(repo) / cfg['order']).read_text().splitlines()
                 if l.strip() and not l.lstrip().startswith('#')]
    else:
        names = sorted(p.name for p in mdir.glob('*.md'))
    names = [n for n in names if n not in cfg['exclude']]
    missing = [n for n in names if not (mdir / n).exists()]
    if missing:
        die(f'missing manuscript files: {missing}')
    return [mdir / n for n in names]


_ANSI = re.compile(r'\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\\\)?')
_CTRL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁦-⁩﻿]')


def clean(s):
    """Strip control, bidi and zero-width characters before printing third-party text."""
    return _CTRL.sub('', _ANSI.sub('', s))


def code_fence_mask(lines):
    """For each line, True if it is a fence line or inside a fenced block (also in block quotes)."""
    mask, inside = [], False
    for line in lines:
        if re.match(r'\s*(>\s?)*\s*(```|~~~)', line):
            mask.append(True)
            inside = not inside
        else:
            mask.append(inside)
    return mask


def expand(p):
    return Path(os.path.expanduser(os.path.expandvars(p)))
