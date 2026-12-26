#!/usr/bin/env python3
"""Compile the shaders of RayTracedGL1 (the library behind ref_rt).

    python -I scripts/rtgl1_shaders.py <RayTracedGL1 dir> <output dir>

The library's own GenerateShaders.py skips every file whose path contains a space and still reports success, and it
compiles one file at a time. This does the same work with the same glslc options, for any path and in parallel. A
shader is compiled again when it or any header is newer than its .spv.
"""
import concurrent.futures, os, subprocess, sys

STAGES = ('.comp', '.vert', '.frag', '.rgen', '.rahit', '.rchit', '.rmiss')

def compile_one(glslc, includes, src, out):
    """Error text, or None. Like upstream, a shader the optimiser crashes on is built without -O."""
    for opt in (['-O'], []):
        r = subprocess.run([glslc] + opt + ['--target-env=vulkan1.2'] + includes + [src, '-o', out],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
        if r.returncode == 0: return None
        if r.stdout: break
    if os.path.exists(out): os.remove(out)
    return '%s: %s' % (os.path.basename(src), r.stdout or 'glslc failed with exit code %d' % r.returncode)

def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    source, out = os.path.join(sys.argv[1], 'Source'), sys.argv[2]
    shaders = os.path.join(source, 'Shaders')
    folders = [os.path.join(source, 'Generated')] + [d for d, _, _ in os.walk(shaders)]
    includes = [a for d in folders for a in ('-I', d)]
    headers = max(os.path.getmtime(os.path.join(d, f)) for d in folders for f in os.listdir(d) if f.endswith(('.h', '.inl')))
    names = sorted(f for f in os.listdir(shaders) if f.endswith(STAGES))
    if not names:
        print('no shaders in ' + shaders)
        return 1

    os.makedirs(out, exist_ok=True)
    glslc = os.path.join(os.environ['VULKAN_SDK'].strip(), 'Bin', 'glslc.exe')
    jobs = []
    for n in names:
        src, dst = os.path.join(shaders, n), os.path.join(out, n + '.spv')
        if not os.path.exists(dst) or os.path.getmtime(dst) < max(headers, os.path.getmtime(src)): jobs.append((src, dst))
    with concurrent.futures.ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
        errors = [e for e in pool.map(lambda j: compile_one(glslc, includes, *j), jobs) if e]
    for e in errors: print(e)
    print('RayTracedGL1 shaders: %d, %d compiled, %d failed' % (len(names), len(jobs), len(errors)))
    return 1 if errors else 0

if __name__ == '__main__':
    sys.exit(main())
