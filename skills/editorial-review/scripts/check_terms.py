#!/usr/bin/env python3
"""Flag names from code that appear outside code spans in the manuscript.

Usage: check_terms.py [--repo DIR] [--rules FILE] [--files F ...] [--no-quotes]

Term lists come from the rules file's [[code-terms]] entries:
  name = "elements"
  words = ["p", "div", ...]
  followed-by = "elements?|start tags?|end tags?|tags?"   # optional regex; word must precede it
Without `followed-by`, the word itself is flagged wherever it stands alone.
Skips fenced code, code spans, link targets, shortcodes ({% %}, {{ }}), HTML tags and image
lines. Q marks a block-quote line: check the quote's source before adding backticks there, since
quotes are verbatim and the source may have had no code markup (email, plain-text posts).
"""
import argparse, re
from pathlib import Path
from common import clean, code_fence_mask, die, find_rules, load_rules, manuscript_files, repo_root


def compile_terms(cfg):
    out = []
    for t in cfg.get('code-terms', []):
        words = sorted(t.get('words', []), key=len, reverse=True)
        if not words:
            continue
        alt = '|'.join(map(re.escape, words))
        follow = t.get('followed-by')
        pat = rf"(?<![\w`<./'\u2019-])({alt})" + (rf'\s+({follow})\b' if follow else r'(?![\w`-])')
        out.append((t.get('name', 'terms'), re.compile(pat)))
    if not out:
        die('no [[code-terms]] in the rules file')
    return out


def strip(line):
    t = re.sub(r'`[^`]*`', 'CODE', line)
    t = re.sub(r'\]\([^)]*\)', ']', t)
    t = re.sub(r'\{%.*?%\}|\{\{.*?\}\}', '', t)
    t = re.sub(r'<[^>\s][^>]*>', '', t)
    t = re.sub(r'https?://\S+', '', t)
    return t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default='.')
    ap.add_argument('--rules')
    ap.add_argument('--files', nargs='*')
    ap.add_argument('--no-quotes', action='store_true')
    args = ap.parse_args()
    repo = repo_root(args.repo)
    cfg, _ = load_rules(find_rules(repo, args.rules))
    terms = compile_terms(cfg)
    files = [Path(f) for f in args.files] if args.files else manuscript_files(repo, cfg)
    total = 0
    for f in files:
        lines = f.read_text().split('\n')
        fence = code_fence_mask(lines)
        for n, line in enumerate(lines, 1):
            if fence[n - 1] or line.lstrip().startswith('!['):
                continue
            q = line.lstrip().startswith('>')
            if q and args.no_quotes:
                continue
            t = strip(line)
            for name, rx in terms:
                for m in rx.finditer(t):
                    ctx = t[max(0, m.start() - 40):m.end() + 25]
                    print(f'{f.relative_to(repo) if f.is_absolute() else f}:{n}: {"Q" if q else " "} '
                          f'[{name}] …{clean(ctx)}…')
                    total += 1
    print(f'{total} hits')


if __name__ == '__main__':
    main()
