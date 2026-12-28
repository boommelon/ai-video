"""003 封面 3 版（4:3，1440×1080）：从成片画面取帧，盖掉底部字幕，再加大标题。
用法：python make_cover.py visual.mp4 输出目录
A 对话钩子：林黛玉提问气泡 + “AI为什么宁可瞎编”
B 数据冲击：两模型对比条 + “答错 75% → 26%”
C 悬念标题：“假如AI不知道答案”标题卡 + “它会一本正经地瞎编”
"""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FF = os.path.expanduser('~/bin/ffmpeg')
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
W, H = 1440, 1080
YELLOW, WHITE, RED = (255, 214, 64), (245, 245, 240), (255, 92, 92)


def frame(mp4, t):
    p = f'/tmp/_cov_{t}.png'
    subprocess.run([FF, '-y', '-loglevel', 'error', '-ss', str(t), '-i', mp4, '-frames:v', '1', p], check=True)
    return Image.open(p).convert('RGB')


def text(d, xy, s, size, fill, anchor='mm', stroke=6):
    d.text(xy, s, font=ImageFont.truetype(FONT, size, index=0), fill=fill, anchor=anchor,
           stroke_width=stroke, stroke_fill=(10, 12, 24))


def base(img, box, y_cut):
    """box=None：整帧缩到 1440 宽放在顶部；否则裁出 4:3 区域。y_cut 以下（原字幕区）换成渐变暗底，留给大标题。"""
    if box:
        c = img.crop(box).resize((W, H))
    else:
        c = Image.new('RGB', (W, H), (12, 14, 28))
        c.paste(img.resize((W, W * img.height // img.width)), (0, 0))
    dark = Image.new('RGB', (W, H), (12, 14, 28))
    mask = Image.new('L', (W, H), 0)
    md = ImageDraw.Draw(mask)
    for y in range(H):
        a = 0 if y < y_cut - 120 else min(255, int((y - (y_cut - 120)) / 120 * 255))
        md.line([(0, y), (W, y)], fill=a)
    return Image.composite(dark, c, mask)


def main():
    mp4, od = sys.argv[1], sys.argv[2]
    os.makedirs(od, exist_ok=True)
    # A：开场提问气泡（2 秒），标题放下方
    a = base(frame(mp4, 2), None, 560)
    d = ImageDraw.Draw(a)
    text(d, (W // 2, 790), 'AI为什么宁可瞎编', 128, YELLOW)
    text(d, (W // 2, 950), '也不说“不知道”？', 112, WHITE)
    a.save(f'{od}/封面A_对话钩子.jpg', quality=92)
    # B：两模型对比条（95 秒），上方大数字
    src = frame(mp4, 95)
    b = Image.new('RGB', (W, H), (12, 14, 28))
    bars = src.crop((60, 170, 1620, 660))  # 老模型/新模型两根对比条（不含原标题行）
    bars = bars.resize((W - 80, int((W - 80) * bars.height / bars.width)))
    b.paste(bars, (40, 470))
    d = ImageDraw.Draw(b)
    text(d, (W // 2, 150), 'AI 答错率', 96, WHITE)
    text(d, (W // 2, 320), '75% → 26%', 170, YELLOW, stroke=8)
    text(d, (W // 2, 1000), '只因为学会了说“不知道”', 72, WHITE, stroke=4)
    b.save(f'{od}/封面B_数据冲击.jpg', quality=92)
    # C：标题卡（15 秒），下方红字反转
    c = base(frame(mp4, 15), (240, 0, 240 + 1440, 1080), 700)
    d = ImageDraw.Draw(c)
    text(d, (W // 2, 860), '它会一本正经地瞎编', 116, RED)
    c.save(f'{od}/封面C_悬念标题.jpg', quality=92)
    print('ok', od)


if __name__ == '__main__':
    main()
