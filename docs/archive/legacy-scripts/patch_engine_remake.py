#!/usr/bin/env python3
"""Apply the ported Remake engine patches (patches\\*.patch) to the Vulkan engine tree.

Usage: python -I patch_engine_remake.py <engine dir> <patches dir>

* Idempotent: a hunk whose result is already in the file is skipped, so it is safe to run on every build.
* Atomic per patch file: if any hunk of any file cannot be placed, nothing from that patch is written and
  the script exits with an error naming the hunk.
* Handles CRLF checkouts (matches on LF, writes the file back with its original line endings).
* Plain unified diffs (git style, a/ b/ prefixes, /dev/null for new files). Context must match exactly;
  the position may be off by any number of lines.
"""
import hashlib, os, re, subprocess, sys

def parse(text):
    files, cur = [], None
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith('--- '):
            old = l[4:].split('\t')[0].strip()
            new = lines[i + 1][4:].split('\t')[0].strip() if lines[i + 1].startswith('+++ ') else None
            if new is None:
                i += 1; continue
            cur = {'old': old, 'new': new, 'hunks': []}
            files.append(cur)
            i += 2
            continue
        if l.startswith('@@') and cur is not None:
            m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', l)
            h = {'start': int(m.group(1)), 'old': [], 'new': []}
            i += 1
            while i < len(lines) and (h_incomplete(h, m) or lines[i].startswith('\\')):
                s = lines[i]
                if s.startswith('\\'):
                    i += 1; continue
                if s.startswith('+'): h['new'].append(s[1:])
                elif s.startswith('-'): h['old'].append(s[1:])
                elif s.startswith(' '):
                    h['old'].append(s[1:]); h['new'].append(s[1:])
                elif s == '':
                    h['old'].append(''); h['new'].append('')
                else:
                    break
                i += 1
            cur['hunks'].append(h)
            continue
        i += 1
    return files

def h_incomplete(h, m):
    want_old = int(m.group(2)) if m.group(2) is not None else 1
    want_new = int(m.group(4)) if m.group(4) is not None else 1
    return len(h['old']) < want_old or len(h['new']) < want_new

def find(lines, block, hint):
    n = len(block)
    if n == 0:
        return hint
    best = None
    for off in range(0, len(lines)):
        for pos in ({hint + off, hint - off} if off else {hint}):
            if 0 <= pos <= len(lines) - n and lines[pos:pos + n] == block:
                return pos
    return best

def strip_prefix(p):
    if p == '/dev/null': return None
    return re.sub(r'^[ab]/', '', p)

MARKER = '.gc_remake_patches'

def targets(pdir):
    """(relative path, is_new) for every file the patches touch."""
    out = []
    for pf in sorted(f for f in os.listdir(pdir) if f.endswith('.patch')):
        with open(os.path.join(pdir, pf), encoding='latin-1', newline='') as f:
            text = f.read().replace('\r\n', '\n')
        for fe in parse(text):
            out.append((strip_prefix(fe['new']) or strip_prefix(fe['old']), fe['old'] == '/dev/null'))
    return out

def git(cwd, *args):
    r = subprocess.run(['git', '-C', cwd] + list(args), capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()

def reset_targets(root, pdir):
    """Patch set changed since the last run: put every file it touches back to the pristine checkout first."""
    for rel, is_new in targets(pdir):
        path = os.path.join(root, *rel.split('/'))
        if is_new:
            if os.path.exists(path): os.remove(path)
            continue
        if rel.startswith('3rdparty/mainui/'):
            cwd, sub = os.path.join(root, '3rdparty', 'mainui'), rel[len('3rdparty/mainui/'):]
        else:
            cwd, sub = root, rel
        rc, msg = git(cwd, 'checkout', '--', sub)
        if rc != 0:
            print('RESET FAILED %s: %s' % (rel, msg)); sys.exit(1)

def main():
    root, pdir = sys.argv[1], sys.argv[2]
    h = hashlib.sha1()
    for pf in sorted(f for f in os.listdir(pdir) if f.endswith('.patch')):
        h.update(pf.encode()); h.update(open(os.path.join(pdir, pf), 'rb').read())
    version = h.hexdigest()
    mpath = os.path.join(root, MARKER)
    old = open(mpath).read().strip() if os.path.exists(mpath) else ''
    if old != version and os.path.isdir(os.path.join(root, '.git')):
        print('patch set changed (%s -> %s): restoring the touched files before applying' % (old[:8] or 'none', version[:8]))
        reset_targets(root, pdir)
    ok_all = True
    for pf in sorted(f for f in os.listdir(pdir) if f.endswith('.patch')):
        with open(os.path.join(pdir, pf), encoding='latin-1', newline='') as f:
            text = f.read().replace('\r\n', '\n')
        writes, state = [], []
        failed = None
        for fe in parse(text):
            rel = strip_prefix(fe['new']) or strip_prefix(fe['old'])
            path = os.path.join(root, *rel.split('/'))
            is_new = fe['old'] == '/dev/null'
            if is_new:
                body = '\n'.join(fe['hunks'][0]['new'])
                if os.path.exists(path):
                    with open(path, encoding='latin-1', newline='') as f:
                        cur = f.read().replace('\r\n', '\n')
                    state.append((rel, 'present'))
                    if cur.rstrip('\n') != body.rstrip('\n'):
                        state[-1] = (rel, 'present (differs, left alone)')
                else:
                    writes.append((path, body if body.endswith('\n') else body + '\n', '\n'))
                    state.append((rel, 'created'))
                continue
            if not os.path.exists(path):
                failed = '%s: file missing' % rel; break
            with open(path, encoding='latin-1', newline='') as f:
                raw = f.read()
            eol = '\r\n' if '\r\n' in raw else '\n'
            lines = raw.replace('\r\n', '\n').split('\n')
            applied = skipped = 0
            delta = 0  # lines added so far by earlier hunks (applied now or already present)
            for h in fe['hunks']:
                hint = max(0, h['start'] - 1 + delta)
                pos2 = find(lines, h['new'], hint) if h['old'] != h['new'] else None
                if pos2 is not None and abs(pos2 - hint) <= 40:
                    skipped += 1; delta += len(h['new']) - len(h['old']); continue
                pos = find(lines, h['old'], hint)
                if pos is not None:
                    lines[pos:pos + len(h['old'])] = h['new']; applied += 1
                    delta += len(h['new']) - len(h['old']); continue
                if pos2 is not None:
                    skipped += 1; delta += len(h['new']) - len(h['old']); continue
                failed = '%s: hunk at line %d does not match' % (rel, h['start']); break
            if failed: break
            if applied:
                writes.append((path, '\n'.join(lines), eol))
            state.append((rel, 'applied %d hunk(s)' % applied if applied else 'already applied'))
        if failed:
            ok_all = False
            print('PATCH FAILED  %s  -> %s  (nothing from this patch was written)' % (pf, failed))
            continue
        for path, data, eol in writes:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='latin-1', newline='') as f:
                f.write(data.replace('\n', eol) if eol == '\r\n' else data)
        n_new = sum(1 for _, s in state if s.startswith(('applied', 'created')))
        print('%-32s %s' % (pf, 'applied (%d files changed)' % n_new if n_new else 'already applied'))
    if not ok_all:
        sys.exit(1)
    with open(mpath, 'w') as f:
        f.write(version)

main()
