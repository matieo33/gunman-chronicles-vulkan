#!/usr/bin/env python3
"""Apply, check or regenerate the patches kept in patches/ against the engine or the path tracing library.

    python -I scripts/patches.py apply   <engine dir> [--force]
    python -I scripts/patches.py check   <engine dir>
    python -I scripts/patches.py refresh <engine dir> [--new patches/engine/NN_name.patch]

With the RayTracedGL1 checkout as <engine dir>, the same commands work on that library and patches/rtgl1/.

apply    Bring every patched file to "pristine commit + patches". Only files whose content changes are written.
         A file that was edited by hand since the last apply stops the run and nothing is written; use
         "refresh" to keep the edit or --force to throw it away.
check    Report whether the checkout equals "pristine commit + patches". Writes nothing.
refresh  Write hand edits in the checkout back into the patch that owns the file. Edited files that belong to
         no patch are listed; --new collects them in a new patch.

Renderer code is kept apart: patches/renderer/gl/ holds changes to ref/gl/, patches/renderer/vk/ holds changes to
ref/vk/, and patches/engine/ and patches/ui/ hold everything else. A patch that breaks this is rejected.

The pristine text comes from Git (HEAD of the engine or of the submodule owning the file). ref/rt/ is derived: the engine
does not have it, so its C files are taken from ref/gl/ of the pinned Xash-RT Improved checkout beside the engine, and
patches/renderer/rt/ holds changes to them. A file may belong to one patch only. Hunk context must match exactly but may have moved. Line endings on disk are preserved.
"""
import argparse, difflib, hashlib, json, os, re, subprocess, sys

PATCH_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'patches')
STATE = '.gunman_patches.json'
LEGACY_STATE = '.gc_remake_patches'
LIBRARY = 'rtgl1'       # patches/rtgl1/ belongs to RayTracedGL1, every other patch to the engine
# folder in the engine -> (checkout beside the engine, folder in it, file types)
IMPORTS = {'ref/rt/': ('xash-rt', 'ref/gl/', ('.c', '.h'))}

class PatchError(Exception):
    pass

def git(cwd, *args):
    return subprocess.run(['git', '-C', cwd] + list(args), capture_output=True)

def read(path):
    """Text with LF line endings, or None if the file does not exist."""
    if not os.path.exists(path):
        return None
    with open(path, encoding='latin-1', newline='') as f:
        return f.read().replace('\r\n', '\n')

def digest(text):
    return hashlib.sha1(text.encode('latin-1')).hexdigest()

class Engine:
    def __init__(self, root):
        self.root = root
        if not os.path.exists(os.path.join(root, '.git')):
            raise PatchError('not a Git checkout: %s (run scripts/fetch_deps.ps1)' % root)
        self.library = os.path.exists(os.path.join(root, 'Include', 'RTGL1', 'RTGL1.h'))
        mods = git(root, 'config', '-f', '.gitmodules', '--get-regexp', r'\.path$').stdout.decode()
        self.submodules = [l.split(' ', 1)[1] for l in mods.splitlines()]
        self.imported = {}      # {file in the engine: (checkout, file in it)}
        for home, (repo, src, types) in ({} if self.library else IMPORTS).items():
            repo = os.path.join(os.path.dirname(os.path.abspath(root)), repo)
            names = git(repo, 'ls-tree', '--name-only', 'HEAD', src).stdout.decode().split() if os.path.exists(os.path.join(repo, '.git')) else []
            if not names:
                raise PatchError('no %s in %s (run scripts/fetch_deps.ps1)' % (src, repo))
            for n in names:
                if n.endswith(types): self.imported[home + n[len(src):]] = (repo, n)

    def path(self, rel):
        return os.path.join(self.root, *rel.split('/'))

    def owner(self, rel):
        """(submodule path or '', path inside it)"""
        for sub in self.submodules:
            if rel.startswith(sub + '/'):
                return sub, rel[len(sub) + 1:]
        return '', rel

    def pristine(self, rel):
        if rel in self.imported:
            repo, inner = self.imported[rel]
        else:
            sub, inner = self.owner(rel)
            repo = self.path(sub) if sub else self.root
        r = git(repo, 'show', 'HEAD:' + inner)
        return r.stdout.decode('latin-1').replace('\r\n', '\n') if r.returncode == 0 else None

    def write(self, rel, text):
        path = self.path(rel)
        eol = '\n'
        if os.path.exists(path):
            with open(path, 'rb') as f:
                if b'\r\n' in f.read(): eol = '\r\n'
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='latin-1', newline='') as f:
            f.write(text.replace('\n', eol))

    def load_state(self):
        p = self.path(STATE)
        return json.load(open(p)) if os.path.exists(p) else {}

    def save_state(self, state):
        with open(self.path(STATE), 'w') as f:
            json.dump(state, f, indent=1, sort_keys=True)
        if os.path.exists(self.path(LEGACY_STATE)):
            os.remove(self.path(LEGACY_STATE))

    def edited(self, subs):
        """Every modified or untracked file in the engine and the given submodules."""
        out = []
        for sub in [''] + sorted(subs):
            txt = git(self.path(sub) if sub else self.root, 'status', '--porcelain', '--untracked-files=all',
                      '--ignore-submodules=all').stdout.decode('latin-1')
            out += [(sub + '/' if sub else '') + l[3:].strip('"') for l in txt.splitlines()]
        return [f for f in out if f not in (STATE, LEGACY_STATE)]

def patch_files(engine):
    out, library = [], os.path.join(PATCH_ROOT, LIBRARY)
    for d, _, files in os.walk(PATCH_ROOT):
        if (d == library) != engine.library: continue
        out += [os.path.join(d, f) for f in files if f.endswith('.patch')]
    return sorted(out, key=os.path.basename)

def parse(text):
    """Unified diff -> {file: [(start, old lines, new lines), ...]}"""
    files, hunks, lines, i = {}, None, text.split('\n'), 0
    while i < len(lines):
        if lines[i].startswith('--- ') and lines[i + 1].startswith('+++ '):
            name = lines[i + 1][4:].split('\t')[0].strip()
            if name == '/dev/null':
                raise PatchError('deleting files is not supported: ' + lines[i])
            hunks = files.setdefault(re.sub(r'^b/', '', name), [])
            i += 2
            continue
        m = re.match(r'@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@', lines[i])
        i += 1
        if not m: continue
        old, new = [], []
        want_old, want_new = (int(g) if g is not None else 1 for g in m.group(2, 3))
        while len(old) < want_old or len(new) < want_new:
            c, body = lines[i][:1], lines[i][1:]
            if c in (' ', '', '-'): old.append(body)
            if c in (' ', '', '+'): new.append(body)
            i += 1
        hunks.append((int(m.group(1)), old, new))
    return files

def find(lines, block, hint):
    n = len(block)
    for off in range(len(lines) + 1):
        for pos in {hint - off, hint + off}:
            if 0 <= pos <= len(lines) - n and lines[pos:pos + n] == block: return pos
    return None

def patched(engine, rel, hunks):
    base = engine.pristine(rel)
    if base is None:
        return '\n'.join(hunks[0][2]).rstrip('\n') + '\n'
    lines, delta = base.split('\n'), 0
    for start, old, new in hunks:
        pos = find(lines, old, max(0, start - 1 + delta))
        if pos is None:
            raise PatchError('%s: hunk at line %d does not match' % (rel, start))
        lines[pos:pos + len(old)] = new
        delta += len(new) - len(old)
    return '\n'.join(lines)

def check_layout(pf, rels):
    """patches/renderer/<name>/ may only touch ref/<name>/, and no other patch may touch ref/."""
    parts = os.path.relpath(pf, PATCH_ROOT).replace(os.sep, '/').split('/')
    if parts[0] == LIBRARY: return
    home = 'ref/%s/' % parts[1] if parts[0] == 'renderer' and len(parts) == 3 else None
    for rel in rels:
        if rel.startswith(home) if home else not rel.startswith('ref/'): continue
        want = 'patches/renderer/%s/' % rel.split('/')[1] if rel.startswith('ref/') else 'patches/engine/ or patches/ui/'
        raise PatchError('%s is in %s; it belongs in %s' % (rel, os.path.relpath(pf, PATCH_ROOT).replace(os.sep, '/'), want))

def load(engine):
    """[(patch file, {rel: expected text or the PatchError})]"""
    out, owner = [], {}
    for pf in patch_files(engine):
        want, hunked = {}, parse(read(pf))
        check_layout(pf, hunked)
        for rel, hunks in hunked.items():
            if rel in owner:
                raise PatchError('%s is in both %s and %s' % (rel, owner[rel], os.path.basename(pf)))
            owner[rel] = os.path.basename(pf)
            want[rel] = patched(engine, rel, hunks)
        out.append((pf, want))
    return out

def unpatched_imports(engine, patches):
    """Imported files that no patch changes: {rel: text}"""
    owned = {rel for _, w in patches for rel in w}
    return {rel: engine.pristine(rel) for rel in engine.imported if rel not in owned}

def cmd_apply(engine, force):
    patches, state = load(engine), engine.load_state()
    want = {rel: text for _, w in patches for rel, text in w.items()}
    want.update(unpatched_imports(engine, patches))
    writes, edited = {}, []
    for rel in sorted(set(want) | set(state)):
        cur, base = read(engine.path(rel)), engine.pristine(rel)
        goal = want.get(rel, base)            # no longer patched -> back to pristine
        if cur == goal: continue
        untouched = cur is None or cur == base or digest(cur) == state.get(rel)
        if not untouched: edited.append(rel)
        writes[rel] = goal
    if edited and not force:
        raise PatchError('edited by hand since the last apply:\n    ' + '\n    '.join(edited) +
                         '\n  keep the edits:    python -I scripts/patches.py refresh <engine dir>'
                         '\n  discard the edits: python -I scripts/patches.py apply <engine dir> --force')
    for rel, text in writes.items():
        if text is None: os.remove(engine.path(rel))
        else: engine.write(rel, text)
    engine.save_state({rel: digest(text) for rel, text in want.items()})
    print('patches: %d patches, %d files, %d written' % (len(patches), len(want), len(writes)))

def cmd_check(engine):
    patches = load(engine)
    bad = [rel for w in [w for _, w in patches] + [unpatched_imports(engine, patches)] for rel, text in w.items()
           if read(engine.path(rel)) != text]
    extra = uncovered(engine)
    for rel in bad: print('differs from its patch: ' + rel)
    for rel in extra: print('edited but in no patch: ' + rel)
    if bad or extra: return 1
    print('patches: checkout equals pristine + patches')
    return 0

def uncovered(engine):
    owned = {rel for pf in patch_files(engine) for rel in parse(read(pf))}
    subs = {engine.owner(rel)[0] for rel in owned} - {''}
    # imported files are untracked in the engine: they count as edited when they differ from where they came from
    return [f for f in engine.edited(subs) if f not in owned
            and not (f in engine.imported and read(engine.path(f)) == engine.pristine(f))]

def make_diff(engine, rel, text):
    base = engine.pristine(rel)
    old = '/dev/null' if base is None else 'a/' + rel
    body = difflib.unified_diff((base or '').splitlines(), text.splitlines(), old, 'b/' + rel, lineterm='')
    return ''.join(l + '\n' for l in body)

def save_patch(path, engine, rels):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='latin-1', newline='') as f:
        for rel in rels:
            text = read(engine.path(rel))
            if text is not None: f.write(make_diff(engine, rel, text))
    print('wrote ' + os.path.relpath(path, os.path.dirname(PATCH_ROOT)))

def cmd_refresh(engine, new):
    for pf, want in load(engine):
        if any(read(engine.path(rel)) != text for rel, text in want.items()):
            save_patch(pf, engine, want)
    extra = uncovered(engine)
    if extra and new:
        if os.path.exists(new): raise PatchError(new + ' already exists')
        save_patch(os.path.abspath(new), engine, extra)
    elif extra:
        print('edited but in no patch (use --new to collect them):\n    ' + '\n    '.join(extra))
    patches = load(engine)
    state = unpatched_imports(engine, patches)
    for _, w in patches: state.update(w)
    engine.save_state({rel: digest(text) for rel, text in state.items()})

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['apply', 'check', 'refresh'])
    ap.add_argument('engine')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--new')
    a = ap.parse_args()
    engine = Engine(a.engine)
    if a.command == 'apply': cmd_apply(engine, a.force)
    elif a.command == 'refresh': cmd_refresh(engine, a.new)
    else: return cmd_check(engine)
    return 0

if __name__ == '__main__':
    try:
        sys.exit(main())
    except PatchError as e:
        print('PATCHES FAILED: %s' % e)
        sys.exit(1)
