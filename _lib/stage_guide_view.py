"""One projection for an offline exposure sheet and a clean silent motion pass."""
from __future__ import annotations

from math import ceil, radians, tan
from xml.etree import ElementTree as ET

if __package__:
    from .stage_pose import HAND
else:
    from stage_pose import HAND


INK = "#101925"
WHITE = "#f4fafc"
MINT = "#53f6ca"


def _marks(guide, drawing):
    """Depth-sort simple rig segments. Radius uses the local perspective scale."""
    points = drawing["points"]
    focal = guide["height"] / (2*tan(radians(guide["camera"]["fov"]/2)))
    marks = []

    def add(a, b, radius, color, *, front=0):
        if a["xy_px"] is None or b["xy_px"] is None:
            return
        z = (a["depth_m"] + b["depth_m"])/2
        marks.append((z-front, a["xy_px"], b["xy_px"], radius*focal/z, color))

    for actor in guide["actor_order"]:
        rig = guide["actors"][actor]
        color, size = rig["color"], rig["size"]

        shade = "#" + "".join(f"{int(color[i:i+2],16)*3//4:02x}" for i in (1,3,5))

        def limb(a, b, radius, tone=color, *, actor=actor, size=size):
            add(points[f"{actor}.{a}"], points[f"{actor}.{b}"], radius*size, tone)

        limb("Hip", "Chest", .075)
        limb("Chest", "Neck", .044)
        limb("Neck", "Head", .037)
        limb("Head", "Head", .104)
        limb("Head", "Nose", .024)
        for side in "RL":
            limb("Chest", side+"Shoulder", .044)
            limb(side+"Shoulder", side+"Elbow", .036, shade)
            limb(side+"Elbow", side+"Wrist", .03, shade)
            limb("Hip", side+"Hip", .046)
            limb(side+"Hip", side+"Knee", .041)
            limb(side+"Knee", side+"Ankle", .033, shade)
            limb(side+"Ankle", side+"Toe", .035)
            wrist = points[f"{actor}.{side}Wrist"]
            add(wrist, wrist, HAND*size, color, front=HAND*size)
            add(wrist, wrist, .034*size, WHITE if side == "R" else INK, front=HAND*size)
    for key, prop in drawing["props"].items():
        p = points[key]
        for ratio, color in ((.5, WHITE), (.41, INK), (.32, MINT)):
            add(p, p, prop["width_m"]*ratio, color, front=prop["width_m"]/2)
    if strip := drawing.get("witness"):
        add(strip["top"], points["prop.strip"], strip["width_m"]/2, MINT)
    return sorted(marks, key=lambda m: -m[0])


def _labels(guide, drawing, offset):
    f = drawing["frame"]
    yield f"F{offset+f}   +{f}   ×{drawing['hold']}"
    for event in guide["events"]:
        if event["id"] in drawing["interactions"]:
            yield f"{event['kind']}   {event['id']}"
    for key, item in drawing["props"].items():
        yield key[5:] + "   " + " + ".join(item["grips"])
    if strip := drawing.get("witness"):
        if strip["touching"]:
            yield "strip   " + " + ".join(strip["touching"])


def sheet(guide, path, offset):
    """Each panel is a clipped camera viewport, one per exposed drawing."""
    w, h = guide["width"], guide["height"]
    columns = 4 if w < h else 3
    width = 1200
    cell = width // columns
    ph = round((cell-12)*h/w)
    rows = guide["drawings"]
    labels = [list(_labels(guide, d, offset)) for d in rows]
    step = ph + 24 + 18*max(map(len, labels))
    height = 50 + step*ceil(len(rows)/columns)
    root = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", width=str(width), height=str(height),
                      style="font: 14px monospace", fill=WHITE)
    ET.SubElement(root, "rect", width="100%", height="100%", fill="#222e3d")

    def text(x, y, value, color, limit=width-20):
        label = ET.SubElement(root, "text", x=str(x), y=str(y), fill=color)
        label.text = "".join(c for c in value if c.isprintable())
        if sum(9 if c.isascii() else 14 for c in value) > limit:
            label.attrib.update(textLength=str(limit), lengthAdjust="spacingAndGlyphs")

    text(10, 29, f"{guide['shot_id']}   {guide['camera_name']}   {guide['fps']} fps"
                "      R white / L dark      F scene   + local   × hold", WHITE)
    for i, (drawing, lines) in enumerate(zip(rows, labels, strict=True)):
        x, y = 6 + cell*(i%columns), 50 + step*(i//columns)
        panel = ET.SubElement(root, "svg", x=str(x), y=str(y), width=str(cell-12), height=str(ph),
                              viewBox=f"0 0 {w} {h}", overflow="hidden")
        ET.SubElement(panel, "rect", width=str(w), height=str(h), fill=INK)
        for _, (ax,ay), (bx,by), r, color in _marks(guide, drawing):
            if (ax,ay) == (bx,by):
                ET.SubElement(panel, "circle", cx=f"{ax:.3f}", cy=f"{ay:.3f}", r=f"{r:.3f}", fill=color)
            else:
                ET.SubElement(panel, "line", x1=f"{ax:.3f}", y1=f"{ay:.3f}", x2=f"{bx:.3f}", y2=f"{by:.3f}",
                              stroke=color, **{"stroke-width":f"{2*r:.3f}", "stroke-linecap":"round"})
        for j, label in enumerate(lines):
            text(x+4, y+ph+18*(j+1), label, MINT if j else WHITE, cell-20)
    ET.ElementTree(root).write(path, encoding="utf-8")


def movie(guide, path, guide_sha256):
    from PIL import Image, ImageDraw
    if __package__:
        from .stage_render import _encode
    else:
        from stage_render import _encode

    drawings = {d["frame"]: d for d in guide["drawings"]}

    def image(frame):
        pic = Image.new("RGB", (guide["width"], guide["height"]), INK)
        draw = ImageDraw.Draw(pic)
        for _, a, b, r, color in _marks(guide, drawings[frame]):
            if a != b:
                draw.line(a+b, color, width=max(1, round(2*r)))
            for x,y in (a,b):
                draw.ellipse((x-r, y-r, x+r, y+r), color)
        return pic

    _encode(guide, path, image, comment=f"stage-motion/1 sha256={guide_sha256}")
