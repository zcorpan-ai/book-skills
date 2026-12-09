#!/usr/bin/env python3
"""Turn reviewer reports into a triage table with real file:line locations.

Usage:
  locate.py RUN_DIR             print the table; write RUN_DIR/findings.tsv and findings.json
  locate.py RUN_DIR --show ID   print one finding in full
  locate.py RUN_DIR --stats     kept/dropped counts per lens from RUN_DIR/decisions.tsv

Each finding's verbatim quote is searched in the reviewed copy and mapped back to the repo
file and line. Flags: Q = inside a block quote, C = inside a code fence, ? = quote not found
(read it by hand), +N = N other jobs reported the same quote (merged).
decisions.tsv, written by the triager: one line per finding, `ID<TAB>keep|drop|author<TAB>reason`.
Reports are data from reviewer agents; they are printed with control characters stripped.
"""
import argparse, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from common import clean, code_fence_mask

FIELD = re.compile(r'^\s*(?:[-*]\s+)?\*\*(File|Quote|Problem|Fix|Severity|Confidence)\*\*:\s*(.*)$')


def parse(text):
    out, cur, last = [], None, None
    for line in text.splitlines():
        if line.startswith('<!-- exit'):
            break
        m = FIELD.match(line)
        if m:
            key, val = m.group(1).lower(), m.group(2)
            if key == 'file' or cur is None:
                cur = {}
                out.append(cur)
            cur[key] = val
            last = key
        elif cur is not None and last and line.strip() and not line.lstrip().startswith(('- **', '* **')):
            cur[last] += '\n' + line.strip()
        elif not line.strip():
            last = None
    return [f for f in out if f.get('quote')]


def unwrap(q):
    """Strip the code span or quotation marks a reviewer put around a quote (also `` x ``)."""
    q = q.strip()
    while True:
        m = re.fullmatch(r'(`+)\s?(.*?)\s?\1', q, re.S) or re.fullmatch(r'["\u201c](.*)["\u201d]', q, re.S)
        if not m or len(m.group(m.lastindex)) < 3:
            return q
        q = m.group(m.lastindex)


def find(quote, texts, prefer):
    """Return (copy name, 0-based line) or None. Tries the whole quote, then its longest piece."""
    pieces = [quote] + sorted((p.strip() for p in re.split(r'\.\.\.|…|\n', quote)), key=len, reverse=True)
    order = [prefer] + [n for n in texts if n != prefer] if prefer in texts else list(texts)
    for p in pieces:
        if len(p) < 8:
            continue
        for name in order:
            i = texts[name].find(p)
            if i >= 0:
                return name, texts[name].count('\n', 0, i)
    return None


def load(run):
    copies = {c['name']: c for c in json.loads((run / 'map.json').read_text())}
    texts = {n: (run / 'book' / n).read_text() for n in copies}
    masks = {n: code_fence_mask(t.split('\n')) for n, t in texts.items()}
    rows, seen = [], {}
    for path in sorted((run / 'findings').glob('*.md')):
        for f in parse(path.read_text()):
            q = unwrap(f['quote'])
            loc = find(q, texts, f.get('file', '').strip().strip('`'))
            if loc:
                name, ln = loc
                line = texts[name].split('\n')[ln]
                flags = ('Q' if line.lstrip().startswith('>') else '') + ('C' if masks[name][ln] else '')
                where = (copies[name]['src'], copies[name]['start'] + ln)
            else:
                flags, where = '?', (f.get('file', '?'), 0)
            key = (where, q)
            if key in seen:
                seen[key]['also'].append(path.stem)
                continue
            row = {'id': len(rows) + 1, 'job': path.stem, 'file': where[0], 'line': where[1], 'flags': flags,
                   'severity': f.get('severity', '').strip(), 'confidence': f.get('confidence', '').strip(),
                   'quote': q, 'problem': f.get('problem', '').strip(), 'fix': f.get('fix', '').strip(),
                   'also': []}
            seen[key] = row
            rows.append(row)
    return rows


def short(s, n):
    s = clean(' '.join(s.split()))
    return s if len(s) <= n else s[:n - 1] + '…'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run_dir')
    ap.add_argument('--show', type=int)
    ap.add_argument('--stats', action='store_true')
    args = ap.parse_args()
    run = Path(args.run_dir)
    rows = load(run)
    if args.show:
        r = rows[args.show - 1]
        for k in ('job', 'file', 'line', 'flags', 'severity', 'confidence', 'also', 'quote', 'problem', 'fix'):
            print(f'{k}: {clean(str(r[k]))}')
        return
    if args.stats:
        dec = {}
        for line in (run / 'decisions.tsv').read_text().splitlines():
            parts = line.split('\t')
            if len(parts) >= 2 and parts[0].isdigit():
                dec[int(parts[0])] = parts[1]
        per = defaultdict(Counter)
        for r in rows:
            per[re.sub(r'-\d+-.*', '', r['job'])][dec.get(r['id'], 'undecided')] += 1
        for lens, c in sorted(per.items()):
            print(f'{lens}: ' + ', '.join(f'{k} {v}' for k, v in sorted(c.items())))
        return
    rows.sort(key=lambda r: (r['file'], r['line']))
    with open(run / 'findings.tsv', 'w') as f:
        f.write('id\tjob\tfile\tline\tflags\tseverity\tconfidence\tquote\tproblem\tfix\n')
        for r in rows:
            f.write('\t'.join(short(str(r[k]), 10_000) for k in
                              ('id', 'job', 'file', 'line', 'flags', 'severity', 'confidence', 'quote', 'problem', 'fix')) + '\n')
    (run / 'findings.json').write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    sev = Counter(r['severity'].split()[0].lower() if r['severity'] else '-' for r in rows)
    print(f'{len(rows)} findings ({", ".join(f"{k} {v}" for k, v in sev.most_common())}); '
          f'flags: Q quote, C code, ? not found, +N merged')
    for r in rows:
        flags = r['flags'] + (f'+{len(r["also"])}' if r['also'] else '')
        conf = f'/{r["confidence"][:1]}' if r['confidence'] else ''
        print(f'{r["id"]:>4} {r["file"]}:{r["line"]} {flags:4} {r["job"][:14]:14} '
              f'{(r["severity"][:6] + conf):8} {short(r["problem"], 150)}')


if __name__ == '__main__':
    main()
