#!/usr/bin/env python3
"""Check built HTML for broken fragment links and Markdown that didn't render.

Usage: check_rendered.py [--repo DIR] [--rules FILE] [HTML_FILE ...]
With no files, checks the rules file's `rendered` paths (build the book first).
Reports: `#fragment` links without a matching id; leftover site-absolute links (for a
single-file build that should have none: set `rendered-absolute-links = true` to skip);
text outside code, pre and block quotes that looks like unrendered syntax. Prints at most
20 hits per pattern. Exit 1 if anything was reported.
"""
import argparse, re, sys
from html.parser import HTMLParser
from pathlib import Path
from common import clean, find_rules, load_rules, repo_root

PATTERNS = [r'\{%', r'%\}', r'\{\{', r'\*\*', r'(?<![\w/])_\w', r'\w_(?![\w/])', r'\|\w', r'\w\|',
            r'\]\(', r'\]\[', r'&[a-z]+;', r'(?m)^#{1,6} ', r'(?m)^\s*[-*] \S', r'(?m)^> ', r'```']
SKIP = {'code', 'pre', 'script', 'style', 'blockquote', 'kbd', 'samp'}


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.hrefs, self.text, self.skip = set(), [], [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'):
            self.ids.add(a['id'])
        if tag == 'a' and a.get('name'):
            self.ids.add(a['name'])
        if tag == 'a' and a.get('href'):
            self.hrefs.append(a['href'])
        if tag in SKIP:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip:
            self.text.append(d)


def check(path, absolute_ok):
    p = P()
    p.feed(Path(path).read_text())
    hits = []
    for h in p.hrefs:
        if h.startswith('#') and len(h) > 1 and h[1:] not in p.ids:
            hits.append(f'missing target: {h}')
        if not absolute_ok and h.startswith('/') and not h.startswith('//'):
            hits.append(f'site-absolute link: {h}')
    text = ''.join(p.text)
    for pat in PATTERNS:
        ms = list(re.finditer(pat, text))
        for m in ms[:20]:
            ctx = text[max(0, m.start() - 50):m.end() + 50].replace('\n', ' ')
            hits.append(f'pattern {pat!r}: …{clean(ctx)}…')
        if len(ms) > 20:
            hits.append(f'pattern {pat!r}: {len(ms) - 20} more')
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('files', nargs='*')
    ap.add_argument('--repo', default='.')
    ap.add_argument('--rules')
    args = ap.parse_args()
    repo = repo_root(args.repo)
    cfg, _ = load_rules(find_rules(repo, args.rules))
    files = args.files or [repo / f for f in cfg['rendered']]
    if not files:
        sys.exit('no rendered files configured')
    bad = 0
    for f in files:
        if not Path(f).exists():
            print(f'{f}: missing (build first)'); bad += 1; continue
        hits = check(f, cfg.get('rendered-absolute-links', False))
        print(f'{f}: {len(hits)} issues')
        for h in hits:
            print('  ' + h)
        bad += len(hits)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
