"""004 封面 3 版（竖版 3:4，1080×1440）：从成片取帧，裁上部 1440 像素，下部渐暗后放标题（盖掉原字幕）。
用法：python make_cover.py visual.mp4 输出目录
A 日全食：“月亮正在离开地球”  B 刻度尺：“每年远 3.8 厘米”  C 日环食：“6 亿年后 再也没有日全食”
"""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

FF = os.path.expanduser('~/bin/ffmpeg')
SERIF = '/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc'
W, H = 1080, 1440
GOLD, WARM, WHITE = (255, 206, 110), (255, 170, 90), (246, 244, 236)


def frame(mp4, t):
    p = f'/tmp/_cov004_{t}.png'
    subprocess.run([FF, '-y', '-loglevel', 'error', '-ss', str(t), '-i', mp4, '-frames:v', '1', p], check=True)
    return Image.open(p).convert('RGB')


def base(img, y0, y_cut):
    c = img.crop((0, y0, W, y0 + H))
    mask = Image.new('L', (W, H), 0); md = ImageDraw.Draw(mask)
    for y in range(H):
        md.line([(0, y), (W, y)], fill=max(0, min(255, int((y - y_cut) / 140 * 255))))
    return Image.composite(Image.new('RGB', (W, H), (6, 8, 16)), c, mask)


def text(d, xy, s, size, fill):
    d.text(xy, s, font=ImageFont.truetype(SERIF, size, index=0), fill=fill, anchor='mm', stroke_width=5, stroke_fill=(6, 8, 16))


def main():
    mp4, od = sys.argv[1], sys.argv[2]
    os.makedirs(od, exist_ok=True)
    a = base(frame(mp4, 44.2), 0, 980); d = ImageDraw.Draw(a)
    text(d, (W // 2, 1180), '月亮正在', 120, WHITE); text(d, (W // 2, 1320), '离开地球', 120, WARM)
    a.save(f'{od}/封面A_日全食.jpg', quality=92)
    b = base(frame(mp4, 12.6), 120, 1040); d = ImageDraw.Draw(b)
    text(d, (W // 2, 1230), '月亮每年', 104, WHITE); text(d, (W // 2, 1360), '离我们远 3.8 厘米', 92, GOLD)
    b.save(f'{od}/封面B_刻度尺.jpg', quality=92)
    c = base(frame(mp4, 49.4), 0, 930); d = ImageDraw.Draw(c)
    text(d, (W // 2, 1180), '6 亿年后', 120, WARM); text(d, (W // 2, 1320), '再也没有日全食', 104, WHITE)
    c.save(f'{od}/封面C_日环食.jpg', quality=92)


if __name__ == '__main__':
    main()
