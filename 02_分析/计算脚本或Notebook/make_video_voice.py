# -*- coding: utf-8 -*-
"""用本人真人录音按语义段切割，与13张演示画面对齐后合成 MP4。

切点取自录音中的自然停顿（静音段中点），保证不切断句子；
每张画面的停留时长 = 对应语音段时长，实现音画同步。
输入：05_演示/真人配音_原始.mp3、05_演示/frames/f00..f12.png
输出：05_演示/演示视频.mp4
注意：交付包为控制体积未附原始录音，需自备该 mp3 置于 05_演示/ 后方可重跑；
      本人原声音轨已内嵌于交付的 演示视频.mp4 中，可直接核验。
"""
import os, subprocess, re
from pathlib import Path
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
DEL = Path(__file__).resolve().parent.parent.parent
FR = DEL / '05_演示' / 'frames'
TMP = FR / '_voice_segments'
TMP.mkdir(parents=True, exist_ok=True)
AUD = DEL / '05_演示' / '真人配音_原始.mp3'
OUT = DEL / '05_演示' / '演示视频.mp4'

if not AUD.exists():
    raise SystemExit(
        '缺少本人原始录音：请将 真人配音_原始.mp3 放到 05_演示/ 下再运行。'
        '交付包未附该原始文件（控制体积），本人原声音轨已内嵌于 05_演示/演示视频.mp4。')

# (画面, 起始秒, 结束秒, 讲解主题)  切点均为自然停顿中点
SEGMENTS = [
    ('f00',  0.48,  26.15, '开场与背景'),
    ('f01', 27.26,  58.64, '数据盘点与预测时点'),
    ('f02', 59.02, 105.77, '泄漏排查'),
    ('f03',106.12, 114.97, '特征体系与手工基准'),
    ('f04',115.37, 130.15, '建模与两折滚动验证'),
    ('f05',130.25, 140.93, '阈值代价推导'),
    ('f06',140.93, 153.84, 'AUC与Recall结果'),
    ('f07',154.01, 162.20, '代价阈值效果'),
    ('f08',162.84, 187.87, '变更响应与性能变化'),
    ('f09',188.04, 200.47, '应对措施'),
    ('f10',203.94, 236.50, '记分卡应用演示'),
    ('f11',237.29, 286.06, '现场口算'),
    ('f12',286.79, 301.10, '总结结尾'),
]

VF = ('fps=24,scale=1280:720:force_original_aspect_ratio=decrease,'
      'pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p')

clips = []
for i, (frame, start, end, topic) in enumerate(SEGMENTS):
    img = FR / f'{frame}.png'
    wav = TMP / f'a{i:02d}.wav'
    seg = TMP / f's{i:02d}.mp4'
    # 精确截取语音段（重编码为 wav，避免 mp3 帧边界误差）
    r = subprocess.run([ff, '-y', '-v', 'error', '-i', str(AUD),
                        '-ss', f'{start:.3f}', '-to', f'{end:.3f}',
                        '-ac', '1', '-ar', '24000', '-c:a', 'pcm_s16le', str(wav)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not wav.exists():
        print('audio cut fail', i, r.stderr[-300:]); raise SystemExit(1)
    # 静态画面 + 对应语音，用 -t 精确锁定段时长（-shortest 会因 aac 延迟多算约 2 秒）
    r = subprocess.run([ff, '-y', '-v', 'error', '-loop', '1', '-framerate', '24', '-i', str(img),
                        '-i', str(wav), '-t', f'{end-start:.3f}', '-vf', VF,
                        '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
                        '-c:a', 'aac', '-b:a', '128k', str(seg)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not seg.exists():
        print('segment build fail', i, r.stderr[-300:]); raise SystemExit(1)
    clips.append(seg)
    print(f'{i:02d} {frame} {topic} [{start}-{end}s] ok')

lst = TMP / 'concat.txt'
lst.write_text('\n'.join(f"file '{p.as_posix()}'" for p in clips), encoding='utf-8')
r = subprocess.run([ff, '-y', '-v', 'error', '-f', 'concat', '-safe', '0',
                    '-i', str(lst), '-c', 'copy', '-movflags', '+faststart', str(OUT)],
                   capture_output=True, text=True)
if r.returncode != 0:
    print('concat fail', r.stderr[-500:]); raise SystemExit(1)

info = subprocess.run([ff, '-i', str(OUT)], capture_output=True, text=True)
m = re.search(r'Duration: (\d+):(\d+):(\d+\.\d+)', info.stderr)
dur = int(m.group(1))*3600 + int(m.group(2))*60 + float(m.group(3)) if m else None
streams = [ln.strip() for ln in info.stderr.splitlines() if 'Stream #' in ln]
print('OUTPUT', OUT.name, 'duration', round(dur,1) if dur else '?', 's',
      'size', round(OUT.stat().st_size/1024/1024, 2), 'MB')
for s in streams:
    print(' ', s)
