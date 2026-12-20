"""Bake-time patches for the studio repos (CPU -> GPU whisper, yt-dlp cookies + Deno JS runtime).

Run from Dockerfile: studio-python /app/studio_patch.py
Safe if upstream code changed: prints WARN when a pattern is not found, does not crash the build.
"""
import sys

BASE = '/opt/studio/'


def patch(rel, pairs):
    path = BASE + rel
    try:
        s = open(path).read()
    except Exception as e:
        print('WARN cannot read', path, e)
        return
    hit = 0
    for old, new in pairs:
        if old in s:
            s = s.replace(old, new)
            hit += 1
        else:
            print('WARN not found in', rel, '->', old[:70].replace('\n', ' '))
    if hit:
        open(path, 'w').write(s)
    print('patched', rel, 'patterns:', hit)


GPU_OLD = "    m = WhisperModel(a.model, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)"
GPU_NEW = (
    "    try:\n"
    "        m = WhisperModel(a.model, device='cuda', compute_type='float16')\n"
    "    except Exception as e:\n"
    "        print('cuda failed, using cpu:', e, flush=True)\n"
    "        m = WhisperModel(a.model, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4)"
)

# Court Studio
patch('court-studio/studio/tools/fetch.py', [
    (GPU_OLD, GPU_NEW),
    ("tool_cmd('yt-dlp'), '--no-warnings', '--skip-download', '--print',",
     "tool_cmd('yt-dlp'), '--cookies', '/root/yt_cookies.txt', '--remote-components', 'ejs:github', "
     "'--js-runtimes', 'deno:/opt/deno/deno', '--no-warnings', '--skip-download', '--print',"),
    ("tool_cmd('yt-dlp'), '-q', '--no-warnings', '-f',",
     "tool_cmd('yt-dlp'), '--cookies', '/root/yt_cookies.txt', '--remote-components', 'ejs:github', "
     "'--js-runtimes', 'deno:/opt/deno/deno', '-q', '--no-warnings', '-f',"),
])

# Interrogation Studio
patch('interrogation-studio/studio/tools/fetch.py', [
    (GPU_OLD, GPU_NEW),
    ("'--remote-components', 'ejs:github',",
     "'--cookies', '/root/yt_cookies.txt', '--remote-components', 'ejs:github', "
     "'--js-runtimes', 'deno:/opt/deno/deno',"),
])

patch('interrogation-studio/studio/tools/build.py', [
    ("workers = 2 if sys.platform == 'darwin' else max(1, (os.cpu_count() or 4) // 4)",
     "workers = 2 if sys.platform == 'darwin' else min(6, max(1, (os.cpu_count() or 4) // 4))"),
])
print('studio patch done')
