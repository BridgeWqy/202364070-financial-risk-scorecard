# -*- coding: utf-8 -*-
"""历史脚本：用早期 TTS 音轨合成演示视频，保留仅作过程记录。
当前交付视频为本人真人配音版，由 make_video_voice.py 生成，本脚本不得用于正式提交。
"""
import os, subprocess, re
from pathlib import Path

DEL = str(Path(__file__).resolve().parent.parent.parent)
FR = os.path.join(DEL, '05_演示', 'frames')
OUT = os.path.join(DEL, '05_演示', '演示视频.mp4')
TMP = os.path.join(FR, '_segments')
os.makedirs(TMP, exist_ok=True)

import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()

def ffprobe_duration(path):
    r = subprocess.run([ff, '-i', path, '-f', 'null', '-'], capture_output=True, text=True)
    m = re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)', r.stderr)
    if not m:
        return None
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)

def build_with_voice(image_paths, audio_paths):
    """每段：图片静止 + 对应音频，再拼接。"""
    seg_files = []
    for i, (img, aud) in enumerate(zip(image_paths, audio_paths)):
        dur = ffprobe_duration(aud)
        if dur is None:
            print('no duration for', aud)
            dur = 18.0
        seg = os.path.join(TMP, f'seg{i:02d}.mp4')
        cmd = [ff, '-y', '-loop', '1', '-i', img, '-i', aud,
               '-t', f'{dur + 0.6:.3f}',
               '-vf', 'fps=24,scale=1280:720:force_original_aspect_ratio=decrease,'
                      'pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p',
               '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
               '-c:a', 'aac', '-b:a', '96k', '-shortest', seg]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print('seg fail', i, r.stderr[-400:])
            return False
        seg_files.append(seg)
        print('seg', i, round(dur, 1), 's')
    lst = os.path.join(TMP, 'concat.txt')
    with open(lst, 'w', encoding='utf-8') as f:
        for s in seg_files:
            f.write(f"file '{s}'\n")
    cmd = [ff, '-y', '-f', 'concat', '-safe', '0', '-i', lst,
           '-c', 'copy', '-movflags', '+faststart', OUT]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print('concat fail', r.stderr[-500:])
    return r.returncode == 0

def build_silent(image_paths, durations):
    lines = []
    for p, d in zip(image_paths, durations):
        lines.append(f"file '{p}'")
        lines.append(f"duration {d}")
    lines.append(f"file '{image_paths[-1]}'")
    concat = os.path.join(FR, 'concat.txt')
    open(concat, 'w', encoding='utf-8').write('\n'.join(lines))
    cmd = [ff, '-y', '-f', 'concat', '-safe', '0', '-i', concat,
           '-vf', 'fps=24,scale=1280:720:force_original_aspect_ratio=decrease,'
                  'pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p',
           '-c:v', 'libx264', '-preset', 'fast', '-crf', '23', '-movflags', '+faststart', OUT]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0

order_path = os.path.join(FR, 'order.txt')
images = [x.strip() for x in open(order_path, encoding='utf-8') if x.strip()]
audios = [os.path.join(FR, f'v{i:02d}.mp3') for i in range(len(images))]
has_voice = all(os.path.exists(a) and os.path.getsize(a) > 1000 for a in audios)

if has_voice:
    ok = build_with_voice(images, audios)
    mode = '带讲解音轨'
else:
    n = len(images)
    base = [25, 35, 40, 30, 45, 20, 20, 20, 35, 25, 30, 30, 25][:n]
    target, s = 240, sum(base)
    durations = [round(d * target / s) for d in base]
    ok = build_silent(images, durations)
    mode = '无声字幕卡'

print('mode', mode, 'ok', ok)
if ok and os.path.exists(OUT):
    d = ffprobe_duration(OUT)
    print('video', OUT, 'duration', round(d, 1) if d else '?', 'sec',
          'size', round(os.path.getsize(OUT)/1024/1024, 2), 'MB')
else:
    print('BUILD FAILED')
