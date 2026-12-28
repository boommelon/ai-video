"""Opt-in, dimensionless overflow model with an optional Windows proof sheet."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import sys

# One level division holds three units in the near basin, two in the far basin.
WIDTHS = (3, 2)
HEIGHT = 8


@dataclass(frozen=True)
class State:
    total: int
    sill: int
    near: Fraction
    far: Fraction


def split(total, sill):
    if type(total) != int or not 0 <= total <= HEIGHT * sum(WIDTHS):
        raise ValueError("total must be an integer between 0 and 40")
    if type(sill) != int or not 1 <= sill < HEIGHT:
        raise ValueError("sill must be an integer between 1 and 7")
    a, b = WIDTHS
    if total <= sill*a:
        return State(total, sill, Fraction(total, a), Fraction(0))
    if total < sill*(a+b):
        return State(total, sill, Fraction(sill), Fraction(total-a*sill, b))
    level = Fraction(total, a+b)
    return State(total, sill, level, level)


def study(amounts, sills):
    if len(sills) != 2 or len(amounts) != 3 or not amounts[0] < amounts[1] < amounts[2]:
        raise ValueError("choose two sills and three increasing totals")
    return [[split(total, sill) for total in amounts] for sill in sills]


def source_level(s):
    if s.total > 18:
        raise ValueError("the optional supply holds 18 units")
    return Fraction(18 - s.total, WIDTHS[0])


def proof_sheet(rows, dest, *, supply=False):
    if sys.platform != "win32":
        raise RuntimeError("Draw on render-host only")
    # The drawing has fixed clearance for the spill, hull and pipe.
    if any(s.near > 7 or s.far > 6 for row in rows for s in row):
        raise ValueError("high-water states exceed this sheet's headroom")
    from PIL import Image, ImageDraw

    extra = 204 if supply else 0
    size = 1956, 876 + 2 * extra
    scale = 3
    im = Image.new("RGB", tuple(n * scale for n in size), "#0c1621")
    ink = ImageDraw.Draw(im)
    px = lambda n: round(n*scale)
    bg, edge, seam, light = "#0c1621", "#51687a", "#1b2b3b", "#b2d0d7"

    def tank(x, y, s):
        # Local coordinates in the cross section, Y increasing upwards.
        def pt(i, j):
            return px(x+i), px(y-j)

        def rect(i, j, u, v, color, r=0):
            ink.rounded_rectangle((pt(i, v), pt(u, j)), radius=px(r), fill=color)

        def path(points, color, w):
            ink.line([pt(*p) for p in points], color, width=px(w), joint="curve")

        def poly(points, color):
            ink.polygon([pt(*p) for p in points], color)

        def dot(i, j, r, color):
            ink.ellipse((pt(i-r, j+r), pt(i+r, j-r)), fill=color)

        unit = 32
        a, b = (100*w for w in WIDTHS)
        c, right, height = a+16, a+16+b, unit*HEIGHT
        level, wake, lip = (float(n*unit) for n in (s.near, s.far, s.sill))
        # Recessed, transparent chamber with an inlet at the same position.
        rect(-12, -23, right+12, height+5, "#050d16", 10)
        rect(-10, -10, right+10, height, edge, 7)
        rect(0, 0, right, height, seam)
        rect(0, 0, right, height-10, "#172535")
        for i in (0, right):
            rect(i-13, height-3, i+13, height+5, light, 3)
        rect(80, height+16, 134, height+62, edge)
        rect(85, height+16, 95, height+62, light)
        rect(117, height+16, 129, height+62, seam)
        rect(71, height+12, 143, height+25, "#798e96", 3)
        rect(71, height+21, 143, height+25, light, 2)
        rect(78, height+9, 135, height+13, "#050d16")
        # Discrete states between pours, with a single droplet at the spout.
        poly([(107, height+9), (99, height-9), (115, height-9)], "#39c6ed")
        dot(107, height-9, 8, "#39c6ed")
        dot(104, height-11, 2, "#b8f7ff")

        def water(start, stop, z):
            if not z:
                return
            rect(start, 0, stop, z, "#1763af")
            rect(start, z*.35, stop, z, "#177fc4")
            rect(start, z*.67, stop, z, "#169fd0")
            rect(start, z*.88, stop, z, "#20c5e5")
            for i, j, r in [(33, 14, 2), (42, 24, 3), (39, 38, 2), (122, 31, 2),
                            (112, 14, 3), (185, 49, 2), (152, 16, 1.5)]:
                if j+r < z-10:
                    dot(start+i, j, r, "#51bceb")
            rect(start, max(0, z-3), stop, z, "#88f9ff")

        if supply:
            # Same width and depth as the near basin. Long ticks mark equal doses.
            base = height+68
            top = base+6*unit
            z = float(source_level(s)*unit)
            rect(-8, base-9, a+8, top+8, edge, 8)
            rect(0, base, a, top, "#172535")
            if z > 0:
                rect(0, base, a, base+z, "#177fc4")
                rect(0, base+z-8, a, base+z, "#20c5e5")
                rect(0, base+z-3, a, base+z, "#88f9ff")
            for j in range(1, 6):
                v = base+j*unit
                w = 32 if j%2 == 0 else 12
                path([(0, v), (w, v)], light, 3)
                path([(a-w, v), (a, v)], light, 3)
                if j%2 == 0:
                    for start in range(47, a-40, 22):
                        path([(start,v), (start+8,v)], light, 1.5)
            rect(-11, top, a+11, top+7, light, 3)
            rect(71, base-12, 143, base-5, "#798e96", 3)

        water(0, a, level)
        water(c, right, wake)
        if wake > lip:
            water(a, c, level)
        # The amber sill is the only intervention.
        rect(a, 0, c, lip, "#b36624")
        rect(a, 0, a+11, lip, "#ffbf39")
        for j in range(6, int(lip)-12, 17):
            poly([(a,j), (a+11,j+8), (a+11,j+14), (a,j+6)], "#de8920")
        rect(a-4, lip-7, c+4, lip, "#ffde69", 2)
        if 0 < wake < lip:
            # A trace of the route, not an instantaneous flow calculation.
            path([(a-37,lip+2),(c+6,lip+2),(c+16,lip-1),
                  (c+22,lip-10),(c+24,wake+2)], "#49e8ff", 6)
            dot(c+16, wake+9, 2.5, "#a7f6ff")
            dot(c+32, wake+12, 2, "#a7f6ff")
            path([(c+8,wake),(c+14,wake+4),(c+30,wake+4),(c+41,wake)], "#a7f6ff", 3)
        # Tick spacings are equal. Widths carry the 3:2 volume ratio.
        for i, sign in [(0,1), (right,-1)]:
            for j in range(1, HEIGHT):
                path([(i, unit*j), (i+sign*(18 if j%2==0 else 10), unit*j)], light, 2.5)
        # Paper boat. Bottom follows the free surface (marker of negligible mass).
        def fold(points, color):
            poly([(c+113+i, wake+j) for i,j in points], color)
        fold([(-71,34), (-39,78), (-18,23)], "#b9c7c9")
        fold([(13,20), (34,68), (65,30)], "#9aaab0")
        fold([(-43,14), (4,97), (42,18)], "#fffdf4")
        fold([(4,97), (7,17), (42,18)], "#c9d9d7")
        fold([(-75,39), (42,0), (-42,0)], "#fff6de")
        fold([(-42,0), (75,39), (42,0)], "#ff7553")
        fold([(75,39), (42,0), (12,0)], "#df4832")
        rect(-11, -12, right+11, -5, "#79969e", 3)
        for i in (16, right-16):
            rect(i-19, -22, i+19, -12, edge, 3)

    for row, states in enumerate(rows):
        for col, state in enumerate(states):
            tank(81 + 638*col, 374 + extra + row*(422+extra), state)
    # Direction of reading lives in the gutters, outside the apparatus.
    for x in (658, 1296):
        for y in (250+extra, 672+2*extra):
            ink.line([(px(x+i), px(y+j)) for i, j in ((-6,-11),(5,0),(-6,11))],
                     light, width=px(4), joint="curve")
    im.resize(size, Image.Resampling.LANCZOS).save(dest)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--amounts", type=int, nargs=3, required=True)
    p.add_argument("--sills", type=int, nargs=2, required=True)
    p.add_argument("--supply", action="store_true", help="show equal transparent supply tanks")
    p.add_argument("--png", type=Path)
    args = p.parse_args()
    rows = study(args.amounts, args.sills)
    for row in rows:
        print(" | ".join(f"{s.total} -> {s.near} / {s.far}" for s in row))
    if args.png:
        proof_sheet(rows, args.png, supply=args.supply)


if __name__ == "__main__":
    main()
