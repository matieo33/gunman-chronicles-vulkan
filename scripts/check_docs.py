#!/usr/bin/env python3
"""Check that every relative link and heading anchor in the project's Markdown files resolves.

    python -I scripts/check_docs.py
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = subprocess.run(['git', '-C', ROOT, 'ls-files', '-co', '--exclude-standard', '*.md'], capture_output=True, text=True).stdout.split('\n')
files = [f for f in files if f and os.path.exists(os.path.join(ROOT, f))]

def body(path):
    with open(path, encoding='utf-8') as f:
        return re.sub(r'^```.*?^```', '', f.read(), flags=re.S | re.M)

def anchors(path):
    out = set()
    for h in re.findall(r'^#+ +(.+?)\s*$', body(path), re.M):
        out.add(re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-'))
    return out

bad = links = 0
for f in files:
    for target in re.findall(r'\]\(([^)\s]+)\)', body(os.path.join(ROOT, f))):
        if re.match(r'[a-z]+:', target): continue
        links += 1
        rel, _, anchor = target.partition('#')
        path = os.path.normpath(os.path.join(ROOT, os.path.dirname(f), rel)) if rel else os.path.join(ROOT, f)
        if not os.path.exists(path) or (anchor and path.endswith('.md') and anchor not in anchors(path)):
            print('%s: broken link %s' % (f, target)); bad += 1
print('docs: %d files, %d relative links, %d broken' % (len(files), links, bad))
sys.exit(1 if bad else 0)
