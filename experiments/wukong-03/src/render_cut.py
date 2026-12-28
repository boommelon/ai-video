"""Streaming renderer for both Wukong edits. Frame selection lives in cuts.py."""

import json
import math
import subprocess
from contextlib import contextmanager
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from cuts import CONTACT, metadata

# isort: split
# cuts adds the shared library to sys.path before these imports.
from action_select_media import count_frames
from audit_v3 import FF
from canvas_delivery import export_cut
from vibe_preview import digest

from cut_receipt import (
    PLATES,
    Receipt,
    check_mix,
    proof_dir,
    source_hashes,
    source_path,
)

SIZE = (1080, 1920)


def point(image, contact):
    h, w = image.shape[:2]
    return int(w * contact[0]), int(h * contact[1])


def zoom(image, scale, contact, x=0, y=0):
    # Keep the point of contact still during the punch-in. Only shake on release.
    matrix = cv2.getRotationMatrix2D(point(image, contact), 0, scale)
    matrix[:, 2] += [x, y]
    return cv2.warpAffine(image, matrix, SIZE, borderMode=cv2.BORDER_REFLECT_101)


def impact(image, offset, contact=CONTACT):
    """Two ink exposures and a punch-in. Preserve local detail at the strike."""
    if offset == 2:
        return cv2.addWeighted(zoom(image, 1.04, contact), 1.2, image, 0, -10)
    p = np.array(point(image, contact))
    rng = np.random.default_rng(573)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.dilate(cv2.Canny(gray, 50, 115), np.ones((5, 5), np.uint8)) > 0
    ink = np.zeros_like(image)
    if offset == 0:
        ink[:] = 255
        ink[(gray < 15) | edges] = (27, 21, 3)
    else:
        ink[edges] = (244, 255, 255)
        ink[(gray > 172) & edges] = (0, 185, 255)
    for _ in range(32 if offset else 64):
        t = rng.random() * math.tau
        if 1.91 < t < 2.84:
            continue
        u = np.array([math.cos(t), math.sin(t)])
        v = np.array([-u[1], u[0]])
        start, length, width = rng.uniform([26, 110, 3], [310, 1020, 19])
        triangle = [
            p + u * start,
            p + u * (start + length * 0.18) + v * width,
            p + u * (start + length),
        ]
        cv2.fillConvexPoly(ink, np.int32(triangle), (0, 191, 255) if offset else (22, 15, 2))
    if offset:
        for t in (0.17, 1.74):
            u = np.array([math.cos(t), math.sin(t)])
            v = np.array([-u[1], u[0]])
            cv2.fillConvexPoly(
                ink, np.int32([p + u * 1200, p + v * 14, p - u * 1200, p - v * 14]), (0, 201, 255)
            )
            cv2.line(ink, tuple(np.int32(p - u * 850)), tuple(np.int32(p + u * 850)), (255, 255, 255), 4)

    # Only blend a small patch. The middle stays legible even on the inverse frame.
    x, y = p
    box = np.s_[max(0, y - 124) : y + 125, max(0, x - 124) : x + 125]
    dy, dx = np.ogrid[-y : image.shape[0] - y, -x : image.shape[1] - x]
    radius = np.hypot(dx[:, box[1]], dy[box[0], :])
    alpha = np.clip((radius - 42) / 82, 0, 1).astype(np.float32)[:, :, None]
    ink[box] = image[box] + (ink[box].astype(np.float32) - image[box]) * alpha
    return ink


def apply_effect(image, span, offset, contact, *, clean=False):
    if clean:
        return image
    if span.name == "contact":
        return impact(image, offset, contact)
    if span.name == "recoil" and offset < 11:
        strength = math.exp(-offset * 0.31)
        return zoom(
            image,
            1 + 0.05 * strength,
            contact,
            14 * strength * (-1) ** offset,
            12 * strength * math.cos(2 * offset),
        )
    return image


@contextmanager
def capture(path):
    video = cv2.VideoCapture(str(path))
    try:
        if not video.isOpened():
            raise ValueError(f"cannot open {path}")
        yield video
    finally:
        video.release()


def preflight(cut, sources=None, *, samples=None):
    limits = cut.summary()["minimum_frames"]
    if samples is not None:
        limits = {}
        for span, _, k in samples:
            limits[span.source] = max(limits.get(span.source, 0), k + 1)
    for name, minimum in limits.items():
        if name == "black" or (sources is not None and name not in sources):
            continue
        if name == "hood_study":
            for plate in PLATES:
                if not plate.is_file():
                    raise FileNotFoundError(plate)
            continue
        path = source_path(name)
        with capture(path) as video:
            fps = video.get(cv2.CAP_PROP_FPS)
            n = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
            w, h = (int(video.get(key)) for key in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT))
            if not math.isclose(fps, cut.fps, abs_tol=0.001):
                raise ValueError(f"{path}: expected {cut.fps} fps, got {fps}")
            if min(w, h) <= 0 or abs(w - h * 9 / 16) > 1:
                raise ValueError(f"{path}: crop to 9:16 before marking contact, got {w}x{h}")
            if n and n < minimum:
                raise ValueError(f"{path}: need {minimum} frames, got {n}")
        # Average FPS can be correct while an interior pose is a frame late.
        try:
            decoded = count_frames(path, cut.fps, "9:16")
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        if decoded < minimum:
            raise ValueError(f"{path}: need {minimum} frames, decoded {decoded}")


def decode(samples):
    """One decoder per contiguous source. Retrieve only used frames, in order."""
    for source, group in groupby(samples, key=lambda item: item[0].source):
        if source == "black":
            for item in group:
                yield item, np.zeros((SIZE[1], SIZE[0], 3), np.uint8)
        elif source == "hood_study":
            from hood_study import study

            # Sparse review sheets may select just one frame from the study.
            plates = iter(study())
            j = -1
            for item in group:
                while j < item[2]:
                    frame = next(plates, None)
                    if frame is None or frame[2] != j + 1:
                        raise ValueError("hood study clock changed")
                    image, _, j, _ = frame
                yield item, image
        else:
            path = source_path(source)
            with capture(path) as video:
                current = -1
                for item in group:
                    k = item[2]
                    if k < current:
                        raise ValueError(f"{path}: backwards source frame {k}")
                    if k > current:
                        for _ in range(current + 1, k + 1):
                            if not video.grab():
                                raise ValueError(f"{path}: cannot reach frame {k}")
                        ok, image = video.retrieve()
                        if not ok:
                            raise ValueError(f"{path}: cannot decode frame {k}")
                        if image.shape[:2] != SIZE[::-1]:
                            image = cv2.resize(image, SIZE, interpolation=cv2.INTER_LANCZOS4)
                        current = k
                    yield item, image


def thumbnail(image, frame, size=(243, 432), *, label=None):
    result = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    text = f"F{frame}" if label is None else f"F{frame} {label}"
    for color, width in [((0, 0, 0), 3), ((255, 255, 255), 1)]:
        cv2.putText(result, text, (6, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, width)
    return result


def grid(images, columns, name, cut):
    dest = proof_dir(cut) / (name + ".jpg")
    dest.parent.mkdir(parents=True, exist_ok=True)
    rows = [np.hstack(images[i : i + columns]) for i in range(0, len(images), columns)]
    if not cv2.imwrite(str(dest), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise OSError(f"cannot write {dest}")
    return dest


def compare(cut, contact, prefix, poses=None, *, base=None, clean=False):
    """Match output frames across edits. Never paint the new source over the old one."""
    hit = cut.cues["contact"]
    marks = {hit + delta for delta in (-4, -1, 0, 1, 2, 3, 5, 9)}
    if poses:
        marks.update(i for group in poses.values() for i in group)
    marks = sorted(marks)
    samples = [s for i, s in enumerate(cut.samples()) if i in marks]
    original = []
    if base is not None:
        if cut.cues != base.cues or cut.frames != base.frames or cut.fps != base.fps:
            raise ValueError("versions must share cut points and output clock")
        original = [s for i, s in enumerate(base.samples()) if i in marks]
    preflight(cut, samples=samples + original)

    # Decode the original samples once, even when we need both processed and
    # unprocessed rows. Keep only thumbnails between passes.
    show_middle = clean and [s[2] for s in original] != [s[2] for s in samples]
    before, middle, after = [], [], []
    for i, ((span, offset, k), image) in zip(marks, decode(original or samples), strict=True):
        fx = apply_effect(image, span, offset, contact)
        if base is None:
            before.append(thumbnail(image, i))
            after.append(thumbnail(fx, i))
        else:
            before.append(thumbnail(fx, i, label=f"BASE {span.source}:{k}"))
            if show_middle:
                middle.append(thumbnail(image, i, label=f"CLEAN {span.source}:{k}"))
    if base is not None:
        for i, ((span, offset, k), image) in zip(marks, decode(samples), strict=True):
            fx = apply_effect(image, span, offset, contact, clean=clean)
            after.append(thumbnail(fx, i, label=f"NEW {span.source}:{k}"))

    rows = [before, middle, after]
    for i in range(0, len(marks), 8):
        name = prefix + "compare" + (f"_{i // 8 + 1}" if i else "")
        group = [tile for row in rows for tile in row[i : i + 8]]
        print(grid(group, min(8, len(marks) - i), name, cut))


def review(master, cut, prefix):
    hit, end = cut.cues["contact"], cut.cues["resolve"]
    marks = [
        0,
        13,
        30,
        49,
        54,
        73,
        hit - 1,
        hit,
        hit + 1,
        hit + 2,
        hit + 15,
        hit + 44,
        end - 1,
        end + 8,
        end + 29,
        cut.cues["black"] - 1,
    ]
    sheet, near = [], []
    with capture(master) as video:
        for i in range(cut.frames):
            ok, image = video.read()
            if not ok:
                raise ValueError(f"{master}: missing frame {i}")
            if i in marks:
                sheet.append(thumbnail(image, i))
            if hit - 5 <= i < hit + 7:
                near.append(thumbnail(image, i, (378, 672)))
    grid(sheet, 4, prefix + "final_sheet", cut)
    grid(near, 4, prefix + "impact_zoom", cut)


def encode(cut, contact, prefix, mix, folder, poses, *, base=None, clean=False, inputs=None):
    if not Path(mix).is_file():
        raise FileNotFoundError(mix)
    check_mix(cut, mix)
    mix_hash = digest(mix)
    if inputs is None:
        inputs = source_hashes(cut)
        preflight(cut)
    cv2.setNumThreads(3)
    proof = proof_dir(cut)
    proof.mkdir(parents=True, exist_ok=True)
    trace = cut.trace()
    with TemporaryDirectory(dir=proof) as tmp:
        picture = Path(tmp) / "picture.mp4"
        cmd = [
            FF,
            "-v",
            "error",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            "1080x1920",
            "-r",
            str(cut.fps),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "fast",
            "-threads",
            "4",
            str(picture),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for (span, offset, _), image in decode(cut.samples()):
                result = apply_effect(image, span, offset, contact, clean=clean)
                if result.shape != (SIZE[1], SIZE[0], 3) or result.dtype != np.uint8:
                    raise ValueError(f"invalid BGR24 buffer in {span.name}")
                proc.stdin.write(result.tobytes())
        if proc.returncode:
            raise RuntimeError(f"picture encoder exited with {proc.returncode}")
        rows = export_cut(
            picture,
            mix,
            cut.frames,
            cut.fps,
            folder=folder,
            prefix=prefix,
            proof=proof,
            replace=True,
            times=[i / cut.fps for i in cut.anchors],
        )
    trace.save_trace(proof / f"{prefix}trace.json")
    events = metadata(cut, contact, prefix, poses, base=base, clean=clean)
    for name, doc in [("timeline", trace.assert_valid()), ("events", events)]:
        (proof / f"{prefix}{name}.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    review(Path(folder) / f"{prefix}master.mp4", cut, prefix)
    Receipt(cut, contact, clean, prefix, Path(folder), Path(mix)).seal(inputs, mix_hash, rows)
