"""The little street above the bay. All distances use the 540 x 960 canvas."""
from functools import lru_cache
from math import cos, sin, pi
from random import Random

import skia


def _color(hex_rgb, alpha=255):
    return (alpha << 24) | int(hex_rgb, 16)


def _wash(y0, y1, *colors):
    return skia.GradientShader.MakeLinear(
        [(0., float(y0)), (0., float(y1))], [_color(s) for s in colors])


def _paint(ink, width=0, opacity=255):
    paint = skia.Paint(AntiAlias=True)
    if isinstance(ink, str):
        paint.setColor(_color(ink, opacity))
    else:
        paint.setShader(ink)
        paint.setAlpha(opacity)
    if width:
        paint.setStyle(skia.Paint.kStroke_Style)
        paint.setStrokeWidth(width)
        paint.setStrokeCap(skia.Paint.kRound_Cap)
        paint.setStrokeJoin(skia.Paint.kRound_Join)
    return paint


class _Brush:
    def __init__(self, canvas):
        self.c = canvas

    def r(self, ink, x, y, w, h, radius=0, a=255):
        box = skia.Rect.MakeXYWH(x, y, w, h)
        self.c.drawRoundRect(box, radius, radius, _paint(ink, opacity=a))

    def o(self, ink, x, y, rx, ry, a=255):
        box = skia.Rect.MakeLTRB(x-rx, y-ry, x+rx, y+ry)
        self.c.drawOval(box, _paint(ink, opacity=a))

    def p(self, ink, *points, w=0, a=255):
        # One pair is a vertex, two pairs a quadratic, three pairs a cubic.
        path = skia.Path()
        path.moveTo(*points[0])
        for v in points[1:]:
            if len(v) == 2:
                path.lineTo(*v)
            elif len(v) == 4:
                path.quadTo(*v)
            else:
                path.cubicTo(*v)
        if not w:
            path.close()
        self.c.drawPath(path, _paint(ink, w, a))


def _cloud(b, x, y, scale, opacity=240):
    c = b.c
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)
    b.p('fffdf1', (-146, 1), (-131, -16, -112, -11),
        (-103, -35, -81, -31), (-73, -55, -41, -57, -27, -44),
        (-10, -112, 70, -98, 77, -46), (112, -56, 122, -18),
        (138, -23, 146, -15), (169, -15, 179, -4),
        (120, 1, 84, -1), (12, 13, -103, 8, -146, 1), a=opacity)
    b.p('e1f3ef', (-146, 1), (-116, -8, -83, -3), (-35, -3, -7, -17),
        (9, -34, 30, -30, 40, -23), (54, -14, 76, -11),
        (98, -23, 112, -12), (143, -12, 179, -4),
        (90, 5, 52, 0), (-28, 13, -117, 6, -146, 1), a=opacity//2)
    b.o('fffdf1', 165, 6, 25, 2, opacity//2)
    b.o('fffdf1', -142, 14, 38, 2.5, opacity//2)
    c.restore()


def _sky(b, t):
    b.r(_wash(-160, 694, '62bbdf', '8fd7ef', 'bee9f0', 'fff3db'),
        -270, -225, 1180, 930)
    _cloud(b, -10+1.75*t, 322, 1.11, 181)
    _cloud(b, 515-1.8*t, 282, 1.03, 236)
    _cloud(b, 333-1.2*t, 312, .28, 188)
    _cloud(b, 712-1.33*t, 70, 1.12, 225)
    _cloud(b, 87+1.25*t, 529, .92, 211)
    _cloud(b, 399-.9*t, 595, .71, 167)
    _cloud(b, 220-.74*t, 602, .26, 148)
    # Two small gulls bank along the far side of the bay.
    for i, (x, y, size) in enumerate(((386, 397, 1.), (417, 379, .64))):
        u = t+i*1.9
        lift = 3.3 + 3.1*sin(u*2.7) + 1.5*sin(u*1.15)
        c = b.c
        c.save()
        c.translate(x-4.8*t, y+4*sin(u*.72)-1.35*t)
        c.scale(size, size)
        c.rotate(-8+11*cos(u*.9))
        b.p('699fb9', (-11, -lift), (-4, -lift-2, 0, -.5),
            (4, -lift, 11, 1-lift), (5, 1-lift, 0, 2.6),
            (-5, -lift+.3, -11, -lift), a=172)
        b.p('fffff4', (-10, -lift-.5), (-4, -lift-2.5, 0, -.5),
            (5, -lift-1, 10, -lift), w=1.25)
        c.restore()


def _bay(b):
    b.p('c4dedf', (-260, 558), (15, 535, 95, 573, 164, 602),
        (205, 615, 219, 645, 257, 652), (293, 648, 304, 629, 331, 632),
        (373, 642, 403, 584, 445, 584), (505, 551, 610, 579, 917, 430),
        (917, 715), (-260, 715))
    b.p('a7cfd5', (-260, 618), (60, 577, 93, 619, 135, 630),
        (177, 636, 184, 662, 222, 668), (242, 678, 261, 673, 288, 691),
        (-260, 708))
    b.p('abd1d6', (289, 690), (307, 675, 342, 680, 352, 650),
        (374, 640, 391, 617, 444, 621), (600, 530), (600, 704))
    b.r(_wash(686, 805, 'a9e0e1', '8fd5d9', '75bdc7'), -270, 686, 1180, 130)
    b.r('fff9df', -210, 686, 1040, 1.7, a=150)
    rng = Random(48)
    for i in range(30):
        x = rng.uniform(88, 455)
        y = rng.uniform(690, 787)
        b.o(rng.choice(('c9f3e9', 'fff9e0', '6bbbc8')), x, y,
            rng.uniform(3, 18), rng.uniform(.5, 1.4), 145)
    # The fishing village follows the contour of the headland.
    b.p('90c3c8', (-20, 638), (96, 621, 137, 653, 164, 672),
        (197, 685, 199, 694, 221, 695), (232, 702), (-20, 709))
    for i in range(13):
        x = 96+8.2*i
        y = 650+3*i+rng.randint(-5, 3)
        h = rng.randint(10, 19)
        b.r(rng.choice(('ffead1', 'e6eee1', 'f3dcc9')), x, y, 12, h)
        b.r('c0d4cf', x+7, y, 5, h)
        b.p('e4ad99', (x-2, y), (x+2, y-4), (x+10, y-4),
            (x+14, y+.5))
        b.r('9abec2', x+2, y+3, 2, 3)
    b.p('84bdc2', (83, 665), (152, 658, 178, 699, 222, 696),
        (236, 702), (198, 706), (80, 703))
    b.o('cbedde', 168, 708, 74, 1.2, 197)
    # Nearer, cypress silhouettes and a terracotta roof peek above the square.
    for x, y, w, h in ((130, 663, 10, 100), (145, 682, 7, 87),
                       (404, 634, 10, 139), (389, 667, 8, 100)):
        b.p('75b2ad', (x, y), (x+w, y+20, x+w, y+h-25, x+2, y+h),
            (x-2, y+h), (x-w, y+h-28, x-w, y+15, x, y))
        b.p('9fcdac', (x, y), (x+w, y+30, x+5, y+h-26), (x, y+h-36))
    b.r('ffe1be', 32, 742, 155, 52)
    b.p('e09a82', (37, 708), (145, 713), (195, 744), (40, 741))
    b.p('ffc6a2', (143, 714), (194, 743), w=4)
    b.r('84adad', 149, 760, 16, 27, 3)
    b.r('ffeacd', 358, 757, 151, 34)
    b.p('df937f', (350, 757), (401, 728), (511, 719), (511, 753))
    b.p('ffc199', (350, 757), (401, 728), (486, 723), w=4)


def _sail(b, t):
    x = 340-.95*t
    y = 720+.54*sin(1.8*t)
    b.p('fff9e5', (x, y-24), (x, y-3), (x-12, y-3),
        (x-6, y-11, x, y-24))
    b.p('ffe1bf', (x+2, y-18), (x+8, y-4), (x+2, y-3))
    b.p('7cabb6', (x-14, y-1), (x+11, y-1), (x+6, y+2), (x-9, y+2))
    b.o('fff7d5', x+2*cos(t), y+4, 14, .65, 175)
    for i in range(6):
        b.o('fffae9', 269+i*16+7*sin(t+i), 696+(i*23)%43,
            6+3*sin(t*1.75+i*1.3), .87, int(125+84*sin(t*2+i)))


def _shutter(b, x, y, w, h, dark=False):
    b.r('3c7880' if dark else '59928e', x, y, w, h, 2.3)
    b.r('286473' if dark else '457b7b', x+4, y+5, w-8, h-10, 1.7)
    n = max(4, int((h-13)/10))
    pitch = (h-12)/n
    for i in range(n):
        v = y+5+i*pitch
        b.p('43888a' if dark else '7ab5a2', (x+4, v+1), (x+w-5, v),
            (x+w-4, v+pitch-3), (x+4, v+pitch-2))
        b.p('61a5a0' if dark else 'b9d7a8', (x+5, v+1), (x+w-5, v), w=1.3)
    b.p('7cc3af' if dark else 'acdbc1', (x+w-1, y+3), (x+w-1, y+h-3), w=1.8)


def _right_houses(b):
    # Warm reflected light on the side, a sunlit gable pointing out to sea.
    b.p('e7a58f', (414, 579), (480, 558), (586, 522), (586, 784), (414, 784))
    b.p('ffdbac', (451, 566), (577, 532), (590, 784), (451, 784))
    b.p('ca867e', (414, 579), (480, 555), (485, 584), (414, 597))
    b.p('ee9473', (404, 577), (451, 538), (542, 499), (542, 534), (433, 576))
    b.p('fac590', (404, 577), (451, 538), (542, 499), w=4)
    b.p('fff0ce', (405, 579), (507, 541), w=7)
    b.r('708e91', 425, 616, 16, 43, 2)
    b.r('bcd2c2', 424, 658, 19, 5, 1)
    b.r('8c9291', 426, 720, 16, 64, 8)

    b.p('f1b596', (472, 383), (666, 321), (677, 787), (472, 787))
    b.p(_wash(350, 785, 'ffe4b4', 'fff0ca', 'ffcf9d'),
        (508, 368), (664, 329), (679, 789), (508, 789))
    b.p('d68c78', (472, 382), (609, 332), (609, 365),
        (520, 402), (494, 427), (472, 433))
    b.p('d17560', (454, 386), (508, 337), (673, 271), (673, 320), (467, 395))
    b.p('ffb680', (454, 386), (508, 337), (673, 271), w=6)
    for i in range(12):
        x = 461+16*i
        y = 388-i*6
        b.p('ec8f63', (x, y), (x+45, y-43), w=9)
        b.p('ffbc86', (x-3, y-2), (x+39, y-42), w=2.2)
        b.o('b15f56', x, y, 6, 3.8)
    b.p('fff2ce', (461, 398), (674, 318), w=9)
    b.p('ffd09f', (469, 405), (674, 329), w=5)
    for y in (463, 635):
        b.r('ca8675', 490, y+6, 93, 110, 3)
        b.r('497882', 517, y, 54, 105, 2)
        b.r('8eb9b2', 522, y+6, 44, 34, 1)
        _shutter(b, 486, y, 28, 105)
        _shutter(b, 575, y, 28, 105)
        b.r('fff3ce', 510, y+106, 69, 8, 2)
    b.p('f8cc9f', (649, 195), (914, 80), (914, 788), (649, 788))
    b.p('e8a88b', (649, 194), (710, 170), (710, 788), (649, 788))
    b.p('c46b5d', (631, 196), (716, 122), (914, 39), (914, 94), (634, 211))
    b.p('fff0c4', (631, 210), (914, 92), w=11)
    for y in (267, 444, 618):
        b.r('75a0a1', 738, y, 67, 112, 2)
        _shutter(b, 701, y, 32, 113)
        _shutter(b, 810, y, 32, 113)
        b.r('fff2ce', 732, y+113, 77, 8, 2)


def _square(b):
    b.r(_wash(782, 1178, 'fff1cb', 'ffdfa9', 'ffdda8'), -266, 782, 1180, 425)
    rng = Random(69)
    # Break up the mortar lines so the sunlit plane stays quiet under the dog.
    rows = [782, 797, 821, 862, 925, 1019, 1179]
    for i, (y, floor) in enumerate(zip(rows, rows[1:])):
        pitch = 82+30*i
        x = 250-pitch*(5.36 if i%2 else 5.65)
        while x < 948:
            shift = (x-242)*(floor-y)/(y-688)
            x1 = x+shift
            b.p('e2ad87', (x, y+1), ((x+x1)*.5+1, (y+floor)*.5, x1, floor-1),
                w=1.2+i*.24, a=108)
            b.p('d8a07c', (x1+1, floor), (x1+pitch*.63, floor-1, x1+pitch-4, floor),
                w=1.4+i*.32, a=113)
            b.p('fffbe0', (x1+1, floor+1.7), (x1+pitch*.74, floor+1.7),
                w=1.1+i*.3, a=161)
            x += pitch
    for i in range(97):
        x = rng.uniform(-160, 825)
        y = rng.uniform(790, 1169)
        b.o(rng.choice(('ffe9c3', 'fff9d7', 'ddb488')), x, y,
            rng.uniform(1, 6), rng.uniform(.5, 2.2), 106)
    # Sun comes from the upper right.
    b.p('b29baa', (468, 782), (913, 782), (913, 1176),
        (592, 1176), (640, 920), (545, 920), (559, 839), (472, 839),
        (412, 800), (448, 800), a=100)
    b.p('b091a3', (-265, 782), (105, 782), (58, 853),
        (19, 859), (-93, 1015), (-265, 1058), a=108)
    b.o('bf8c83', 22, 792, 100, 11, 117)


def _flowers(b):
    # Bougainvillea spilling over a terracotta window box.
    b.p('b46e65', (-128, 508), (59, 508), (52, 547), (-110, 547))
    b.p('ed966d', (-62, 509), (59, 508), (52, 546), (-62, 546))
    b.r('f5b47d', -127, 503, 193, 11, 3)
    b.p('ba6764', (-18, 515), (59, 514), (56, 523), (-18, 526))
    b.p('4e8377', (-101, 505), (-46, 473, -7, 497, 34, 459),
        (64, 433, 78, 434, 86, 443), w=2.2)
    b.p('54887a', (-28, 502), (56, 476, 78, 492, 64, 525),
        (56, 551, 72, 554, 62, 578), w=2.1)
    rng = Random(137)
    for x, y, n in [(-83, 486, 13), (-36, 484, 13), (5, 485, 15),
                    (39, 471, 13), (65, 444, 7), (52, 499, 10),
                    (63, 530, 6), (59, 559, 3)]:
        for i in range(n):
            u = rng.uniform(0, 2*pi)
            r = rng.uniform(8, 21)
            dx, dy = r*cos(u), r*sin(u)
            b.p(rng.choice(('54887b', '39766d', '79a66e', 'a1bb73')),
                (x, y), (x+dx*.42-dy*.63, y+dy*.42+dx*.63, x+dx, y+dy),
                (x+dx*.55+dy*.24, y+dy*.55-dx*.24, x, y))
        for i in range(max(1, n//2)):
            u = x+rng.uniform(-13, 14)
            v = y+rng.uniform(-11, 11)
            b.o('c45562', u, v+2, 5.7, 5)
            b.o('ee616a', u-3, v, 3.7, 5.2)
            b.o('ff8c7e', u+2, v-3, 4.9, 3.8)
            b.o('ffd896', u+.6, v, 1.7, 1.5)


def _left_house(b):
    b.r(_wash(109, 780, 'f6b497', 'ffcd9f', 'f4aa8d'), -270, -224, 370, 1008)
    b.p('ffdda6', (79, -224), (100, -224), (100, 782), (82, 782))
    b.p('ffd9b5', (99, 157), (99, 782), w=1.7)
    # A shadow from the projecting slab, cut off at the masonry edge.
    b.p('d98b81', (-264, 151), (100, 149), (100, 216), (55, 238),
        (10, 238), (-63, 309), (-265, 309))
    b.p('c77672', (-224, 153), (100, 153), (100, 174), (32, 194),
        (-76, 193), (-157, 270), (-224, 270))
    b.r('ffdaae', -206, 152, 304, 15, 3)
    b.r('f0af8c', -206, 164, 304, 6, 2)
    # Broad top window, cool inner reveal and hinged teal shutter.
    b.r('fce2bb', -184, -230, 209, 363, 4)
    b.r('a26966', -172, -230, 185, 360)
    b.r('476c77', -162, -230, 163, 360)
    b.r('83b7b8', -99, -230, 89, 348)
    _shutter(b, 26, -55, 53, 181, True)
    _shutter(b, 26, -239, 53, 179, True)
    b.r('4b6969', 22, 90, 13, 5, 1)
    b.r('4b6969', 22, 4, 13, 5, 1)
    # The sill ends at 305. Keep the lower face clean for both sets of claws.
    b.p('c57f70', (-267, 141), (304, 139), (304, 147),
        (304, 153, 299, 153), (-267, 153))
    b.p('f8bd94', (-267, 134), (305, 134), (305, 145),
        (305, 149, 301, 149), (-267, 149))
    b.p('ffdfb0', (-265, 136), (305, 135), (305, 141), (-265, 141))
    b.p('fff3cc', (-267, 129), (301, 129), (305, 129, 305, 133),
        (305, 136), (-267, 137))
    b.p('fffce8', (79, 130), (301, 130), w=1.8)
    for x in (71, 203):
        b.p('e3a881', (x+4, 130), (x, 136), (x, 148), w=1.4)
        b.p('ffe9ba', (x+1.5, 137), (x+1.5, 148), w=1.1)
    # A scattering of soft, irregular plaster chips.
    for x, y, l in [(58, 257, 28), (35, 266, 17), (69, 299, 10),
                    (59, 413, 17), (66, 422, 9), (10, 579, 22),
                    (59, 636, 16), (62, 697, 11)]:
        b.p('df8d76', (x, y), (x+l, y-1), (x+l-4, y+5), (x+1, y+5), a=127)
        b.p('ffe5b6', (x+1, y+6), (x+l-5, y+5), w=1.2, a=190)
    b.r('d98b7d', -164, 343, 208, 195, 5)
    b.r('ffe1b6', -155, 334, 183, 181, 4)
    b.r('6c7776', -145, 346, 162, 165, 2)
    b.r('93bfb3', -50, 351, 59, 137)
    b.r('ffddb1', -117, 391, 128, 6)
    _shutter(b, 23, 345, 39, 153)
    b.p('cc8179', (-172, 545), (76, 547), (37, 577), (-172, 581))
    b.r('ffd5a4', -155, 542, 231, 11, 3)
    b.r('fff1c9', -155, 540, 235, 7, 2)
    _flowers(b)
    b.r('e9957b', -266, 738, 365, 46)
    b.p('ffe2b9', (-167, 784), (-167, 684),
        (-167, 563, 46, 563, 46, 684), (46, 784))
    b.p('895c5d', (-155, 784), (-155, 685),
        (-155, 579, 34, 579, 34, 685), (34, 784))
    b.p('487b7a', (-155, 784), (-155, 695),
        (-155, 596, 22, 596, 22, 695), (22, 784))
    for x in range(-141, 17, 22):
        b.p('36696c', (x, 684), (x, 781), w=2.6)
        b.p('609189', (x+3, 685), (x+3, 781), w=2)
    b.r('ffd69e', -174, 776, 223, 14, 2)
    b.r('e4a684', -186, 790, 237, 9, 2)
    b.r('fff1cd', -186, 788, 237, 5, 2)


def _flags(b, t):
    # The tie-off sits on the far right house. This curve stays above the cat.
    def cord(u):
        return (158+497*u, -238+495*u+108*u*(1-u))
    b.p('71939b', cord(0), (406.5, 63.5, *cord(1)), w=1.55)
    b.o('997568', 655, 257, 4.3, 4.6)
    colors = [('f7c15e', 'ffd785'), ('ed7f70', 'ffab8c'),
              ('fff5d4', 'fffce6'), ('63b9ae', '8cd6bd')]
    for i in range(8):
        u = .38+.08*i
        x, y = cord(u)
        xx, yy = cord(u+.049)
        phase = 3.2*t+i*.97
        dx = 5.2*sin(phase)+1.8*sin(4.5*t-i*.54)
        dy = 2.8*cos(phase)
        tip = (x-6+dx, y+49+dy)
        shade, lit = colors[i%4]
        b.p(shade, (x, y), (xx, yy), (x+12, y+40+dy, *tip),
            (x+dx*.3, y+31, x, y))
        b.p(lit, (x, y), (x+11, y+(yy-y)*.45), (x+8+dx*.6, y+34, *tip),
            (x+dx*.3, y+31, x, y))
        b.p('fff2cd', (x+1, y+1), (xx-1, yy+1), w=1.65, a=192)


def _buildings(b):
    _right_houses(b)
    _square(b)
    _left_house(b)


@lru_cache(maxsize=2)
def _picture(draw):
    recorder = skia.PictureRecorder()
    c = recorder.beginRecording(skia.Rect.MakeLTRB(-270, -225, 920, 1200))
    draw(_Brush(c))
    return recorder.finishRecordingAsPicture()


def street(c, t):
    """Paint the full street in the caller's world transform, leaving it intact."""
    b = _Brush(c)
    _sky(b, t)
    c.drawPicture(_picture(_bay))
    _sail(b, t)
    c.drawPicture(_picture(_buildings))
    _flags(b, t)
