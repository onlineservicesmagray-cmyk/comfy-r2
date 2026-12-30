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

# NVENC GPU encode (fast) — common.py h264_args uses h264_nvenc when available, else libx264
patch('interrogation-studio/studio/tools/common.py', [
    ("    return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20' if quality == 'high' else '26', '-pix_fmt', 'yuv420p']",
     "    try:\n"
     "        import shutil as _sh, subprocess as _sp\n"
     "        if _sh.which('ffmpeg'):\n"
     "            _e = _sp.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True).stdout\n"
     "            if 'h264_nvenc' in _e:\n"
     "                return ['-c:v', 'h264_nvenc', '-preset', 'p4', '-rc', 'vbr', '-cq', '23' if quality == 'high' else '28', '-b:v', '0', '-pix_fmt', 'yuv420p']\n"
     "    except Exception:\n"
     "        pass\n"
     "    return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20' if quality == 'high' else '26', '-pix_fmt', 'yuv420p']"),
])

# edge-tts: retry on hang/empty so voice.py never leaves a 0-byte block behind
patch('interrogation-studio/studio/tools/voice.py', [
    ("    for _ in range(3):   # edge kabhi kabhi \"NoAudioReceived\" deta hai \u2014 retry\n"
     "        r = subprocess.run([*tool_cmd('edge-tts', 'edge_tts'), '--voice', voice or C.get('EDGE_VOICE') or 'en-US-AndrewMultilingualNeural',\n"
     "                            '--rate', C.get('EDGE_RATE', '+0%'), '--text', text, '--write-media', out], capture_output=True, text=True)\n"
     "        if r.returncode == 0:\n"
     "            break\n"
     "        time.sleep(3)\n"
     "    if r.returncode != 0:\n"
     "        sys.exit(f'\u274c edge-tts fail (pip3 install -U edge-tts): {r.stderr[-300:]}')",
     "    for _ in range(4):   # edge kabhi kabhi hang / khali deta hai \u2014 retry\n"
     "        try:\n"
     "            r = subprocess.run([*tool_cmd('edge-tts', 'edge_tts'), '--voice', voice or C.get('EDGE_VOICE') or 'en-US-AndrewMultilingualNeural',\n"
     "                                '--rate', C.get('EDGE_RATE', '+0%'), '--text', text, '--write-media', out], capture_output=True, text=True, timeout=180)\n"
     "        except subprocess.TimeoutExpired:\n"
     "            r = None\n"
     "        if r is not None and r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) >= 2000:\n"
     "            return\n"
     "        time.sleep(3)\n"
     "    sys.exit(f'\u274c edge-tts fail (pip3 install -U edge-tts): {(r.stderr[-300:] if r else \"hang/timeout\")}')"),
])
# Court Studio: NVENC GPU encode (h264_args + beats B-roll) — falls back to libx264 if no nvenc
patch('court-studio/studio/tools/common.py', [
    ("    return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20']",
     "    try:\n"
     "        import shutil as _sh, subprocess as _sp\n"
     "        if _sh.which('ffmpeg'):\n"
     "            _e = _sp.run(['ffmpeg', '-hide_banner', '-encoders'], capture_output=True, text=True).stdout\n"
     "            if 'h264_nvenc' in _e:\n"
     "                return ['-c:v', 'h264_nvenc', '-preset', 'p4', '-rc', 'vbr', '-cq', '22', '-b:v', '0']\n"
     "    except Exception:\n"
     "        pass\n"
     "    return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20']"),
])

patch('court-studio/studio/tools/beats.py', [
    ("['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19']",
     "['-c:v', 'h264_nvenc', '-preset', 'p4', '-rc', 'vbr', '-cq', '21', '-b:v', '0']"),
])
print('studio patch done')
