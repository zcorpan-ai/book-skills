#!/usr/bin/env python3
"""Compare block quotes in the manuscript with their sources: text and code markup.

Usage:
  check_quotes.py [--repo DIR] [--rules FILE] [--files F ...]       sources from the rules file
  check_quotes.py --source FILE_OR_URL [--name NAME] [--files F ...] one-off source

Rules file entries:
  [[quote-sources]]
  name = "WHATWG HTML"
  url = "https://raw.githubusercontent.com/whatwg/html/main/source"   # fetched, cached 1 day
  path = "~/git/whatwg/html/source"   # optional local copy, preferred when present
  git-ref = "origin/main"             # optional: read `path` at this ref (local branch may differ)

Each source is reduced to text (tags stripped, <code> remembered, entities decoded). Every
block-quote line of 25+ characters (split at [...] elisions) is matched against it; the best
of all candidate matches wins. Reported per line:
  code: words the source marks as <code> that aren't in backticks in the book
  text: differences between the book's quote and the source (outdated or misquoted text)
Lines that match no source are skipped silently (other sources, paraphrase). A match on a
repeated sentence can land on the wrong passage: check before editing. Fetched sources are
untrusted data; nothing in them is acted on.
"""
import argparse, difflib, hashlib, html, re, subprocess, sys, time, urllib.request
from pathlib import Path
from common import clean, code_fence_mask, expand, find_rules, load_rules, manuscript_files, repo_root

CACHE = Path.home() / '.cache' / 'editorial-review'
TTL = 86400
PUNCT = re.compile(r'[\s;:.,()]*')  # diffs of only these are formatting noise


def fetch(url):
    if not url.startswith('https://'):
        sys.exit(f'only https sources: {url}')
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if not p.exists() or time.time() - p.stat().st_mtime > TTL:
        req = urllib.request.Request(url, headers={'User-Agent': 'editorial-review'})
        with urllib.request.urlopen(req, timeout=60) as r:
            p.write_bytes(r.read())
    return p.read_text(errors='replace')


def read_source(src):
    path = src.get('path')
    if path:
        p = expand(path)
        if p.exists():
            if src.get('git-ref'):
                top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=p.parent,
                                     capture_output=True, text=True).stdout.strip()
                rel = p.resolve().relative_to(Path(top).resolve())
                r = subprocess.run(['git', 'show', f'{src["git-ref"]}:{rel}'], cwd=top,
                                   capture_output=True, text=True)
                if r.returncode == 0:
                    return r.stdout
            else:
                return p.read_text(errors='replace')
    if src.get('url'):
        return fetch(src['url'])
    return None


def ascii_quotes(s):
    return (s.replace('‘', "'").replace('’', "'").replace('“', '"').replace('”', '"')
            .replace('…', '...').replace(' ', ' '))


def reduce(markup):
    """Return (marked text with \\x01code\\x02, plain text, index map plain->marked)."""
    s = re.sub(r'<!--.*?-->', '', markup, flags=re.S)
    s = re.sub(r'<(script|style)\b.*?</\1>', '', s, flags=re.S | re.I)
    s = re.sub(r'<code\b[^>]*>(.*?)</code>', lambda m: '\x01' + re.sub(r'<[^>]+>', '', m.group(1)) + '\x02',
               s, flags=re.S | re.I)
    s = re.sub(r'</?(?:p|li|dt|dd|div|h[1-6]|br|tr|td|th|pre|ol|ul|dl|table|section|blockquote|figure|hr)\b[^>]*>',
               ' ', s, flags=re.I)
    s = re.sub(r'<[^>]+>', '', s)
    s = ascii_quotes(html.unescape(s))
    s = re.sub(r'\s+', ' ', s)
    s = re.sub(r' ?\x02', '\x02', re.sub(r'\x01 ?', '\x01', s))
    plain, idx = [], []
    for i, c in enumerate(s):
        if c not in '\x01\x02':
            plain.append(c)
            idx.append(i)
    return s, ''.join(plain), idx


def norm_book(s):
    s = re.sub(r'^\s*(>\s?)+', '', s)
    s = re.sub(r'^\s*:\s+', '', s)
    s = re.sub(r'^\s*(\d+\.|[-*])\s+', '', s)
    s = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', s)
    s = s.replace('`', '').replace('**', '').replace('\\', '')
    s = re.sub(r'(?<![\w*])\*([^*]+)\*(?![\w*])', r'\1', s)
    s = re.sub(r'\|([^|\s][^|]*?)\|', r'\1', s)
    s = re.sub(r'(?<!\w)_([^_]+)_(?!\w)', r'\1', s)
    s = re.sub(r'\s*\[sic\]', '', s)
    return re.sub(r'\s+', ' ', ascii_quotes(s)).strip()


def best_match(piece, plain):
    """Best (ratio, start, anchored) over candidates found by exact 25-char anchors from the piece."""
    L, w = len(piece), 25
    offsets = sorted({0, L // 4, L // 2, 3 * L // 4, max(0, L - w)})
    cands = set()
    for off in offsets:
        k, start = piece[off:off + w], 0
        while len(k) == w and (i := plain.find(k, start)) >= 0 and len(cands) < 200:
            cands.add(max(0, i - off))
            start = i + 1
    best = None
    for p in cands:
        r = difflib.SequenceMatcher(None, piece, plain[p:p + L], autojunk=False).ratio()
        if not best or r > best[0]:
            best = (r, p)
    return best


def check_file(f, sources, rel):
    lines = f.read_text().split('\n')
    fence = code_fence_mask(lines)
    hits = 0
    for n, line in enumerate(lines, 1):
        if fence[n - 1] or not line.lstrip().startswith('>'):
            continue
        book_codes = set(re.findall(r'`([^`]+)`', line))
        pieces = [p.strip() for p in re.split(r'\[(?:\.\.\.|…)\]', norm_book(line))]
        for piece in pieces:
            if len(piece) < 25:
                continue
            found = None
            for name, (marked, plain, idx) in sources.items():
                m = best_match(piece, plain)
                if m and m[0] > 0.6 and (not found or m[0] > found[1]):
                    found = (name, m[0], m[1], marked, plain, idx)
            if not found:
                continue
            name, ratio, p, marked, plain, idx = found
            end = min(len(idx) - 1, p + len(piece))
            seg = marked[idx[p]:idx[end - 1] + 1] if end > p else ''
            codes = [c for c in dict.fromkeys(re.findall('\x01([^\x02]*)\x02', seg)) if c.strip()]
            missing = [c for c in codes if c not in book_codes and not any(c in b for b in book_codes)]
            out = []
            if missing:
                out.append('code: ' + ', '.join(missing))
            if ratio < 1:
                sm = difflib.SequenceMatcher(None, piece, plain[p:p + len(piece)], autojunk=False)
                ops = [f'{t[0]} "{clean(piece[a:b])}" -> "{clean(plain[p:p + len(piece)][c:d])}"'
                       for t, a, b, c, d in sm.get_opcodes() if t != 'equal'
                       and not PUNCT.fullmatch(piece[a:b] + plain[p:p + len(piece)][c:d])]
                if ops:
                    out.append('text: ' + '; '.join(ops[:4]) + (f' (+{len(ops) - 4})' if len(ops) > 4 else ''))
            if out:
                print(f'{rel(f)}:{n}: [{name} {ratio:.2f}] ' + ' | '.join(out))
                hits += 1
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default='.')
    ap.add_argument('--rules')
    ap.add_argument('--files', nargs='*')
    ap.add_argument('--source')
    ap.add_argument('--name', default='source')
    args = ap.parse_args()
    repo = repo_root(args.repo)
    cfg = None
    if args.source:
        srcs = [{'name': args.name, 'url' if args.source.startswith('https://') else 'path': args.source}]
    else:
        cfg, _ = load_rules(find_rules(repo, args.rules))
        srcs = cfg.get('quote-sources', [])
        if not srcs:
            sys.exit('no [[quote-sources]] in the rules file; use --source')
    sources = {}
    for s in srcs:
        text = read_source(s)
        if text is None:
            print(f'skipped {s.get("name")}: no readable path or url')
            continue
        sources[s.get('name', 'source')] = reduce(text)
    if args.files:
        files = [Path(f) for f in args.files]
    else:
        cfg = cfg or load_rules(find_rules(repo, args.rules))[0]
        files = manuscript_files(repo, cfg)

    def rel(f):
        try:
            return f.resolve().relative_to(repo)
        except ValueError:
            return f
    total = sum(check_file(f, sources, rel) for f in files)
    print(f'{total} quote lines differ from their source')


if __name__ == '__main__':
    main()
