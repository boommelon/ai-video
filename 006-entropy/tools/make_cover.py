"""006 封面 3 版（竖版 3:4，1080×1440）：从成片取帧，裁上部 1440 像素，下部渐暗后放标题（盖掉原字幕）。
用法：python make_cover.py visual.mp4 输出目录
A 书桌：“你的房间 为什么总会自己变乱”  B 扑克炸开：“洗乱的排法 8 后面 67 个零”  C 粒子人：“你凭什么 没有散架”
"""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

FF = os.path.expanduser('~/bin/ffmpeg')
SERIF = '/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc'
W, H = 1080, 1440
GOLD, WARM, WHITE = (255, 206, 110), (255, 170, 90), (246, 244, 236)


def frame(mp4, t):
    p = f'/tmp/_cov006_{t}.png'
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
    a = base(frame(mp4, 3.0), 160, 1000); d = ImageDraw.Draw(a)
    text(d, (W // 2, 1190), '你的房间', 112, WHITE); text(d, (W // 2, 1330), '为什么总会自己变乱', 100, GOLD)
    a.save(f'{od}/封面A_书桌.jpg', quality=92)
    b = base(frame(mp4, 9.9), 140, 1000); d = ImageDraw.Draw(b)
    text(d, (W // 2, 1190), '洗乱一副牌的排法', 100, WHITE); text(d, (W // 2, 1330), '8 后面跟 67 个零', 108, GOLD)
    b.save(f'{od}/封面B_扑克.jpg', quality=92)
    c = base(frame(mp4, 36.5), 260, 960); d = ImageDraw.Draw(c)
    text(d, (W // 2, 1190), '宇宙只会越来越乱', 104, WHITE); text(d, (W // 2, 1330), '那你凭什么没散架', 108, WARM)
    c.save(f'{od}/封面C_粒子人.jpg', quality=92)

if __name__ == '__main__':
    main()
