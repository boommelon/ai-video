"""Local RTMO-S inference for stage return inspection. No model discovery."""
from __future__ import annotations

import hashlib
import math
import re
from contextlib import closing
from pathlib import Path


# COCO-17 plus a synthesized neck at index 17, in OpenPose order.
_ORDER = [0, 17, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 2, 1, 4, 3]
_PNG = b"\x89PNG\r\n\x1a\n"


def _session(ort, data):
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    try:
        session = ort.InferenceSession(data, options, providers=["CPUExecutionProvider"])
    except Exception as exc:
        raise ValueError("cannot load local RTMO-S ONNX model") from exc
    inputs = session.get_inputs()
    if (len(inputs) != 1 or inputs[0].type != "tensor(float)"
            or inputs[0].shape[1:] != [3, 640, 640]
            or {o.name for o in session.get_outputs()} != {"dets", "keypoints"}):
        raise ValueError("expected RTMO-S 640x640 ONNX with dets and keypoints")
    return session, inputs[0].name


def _infer(cv2, np, engine, image, threshold, frame):
    session, name = engine
    h, w = image.shape[:2]
    scale = 640 / max(w, h)
    width, height = max(1, int(w * scale)), max(1, int(h * scale))
    resized = cv2.resize(image, (width, height), interpolation=cv2.INTER_LINEAR)
    # The exported model takes raw BGR. Padding is only on the right and bottom.
    tensor = np.full((1, 3, 640, 640), 114, dtype=np.float32)
    tensor[0, :, :height, :width] = resized.transpose(2, 0, 1)
    dets, joints = session.run(["dets", "keypoints"], {name: tensor})
    if (dets.ndim != 3 or dets.shape[0] != 1 or dets.shape[2] != 5
            or joints.shape != (1, dets.shape[1], 17, 3)
            or not np.isfinite(dets).all() or not np.isfinite(joints).all()
            or np.any(dets[..., 4] > 1)):
        raise ValueError(f"invalid RTMO-S outputs at frame {frame}")

    scores = dets[0, :, 4]
    indices = np.flatnonzero(scores > threshold)
    if not len(indices):
        return []
    boxes = dets[0, indices, :4] / scale
    boxes[:, 2:] += 1 - boxes[:, :2]  # inclusive xyxy to xywh
    keep = cv2.dnn.NMSBoxes(boxes.tolist(), scores[indices].tolist(), 0., .45)
    people = []
    for person, index in enumerate(indices[np.ravel(keep)]):
        points = joints[0, index].copy()
        points[:, :2] /= scale
        x, y, confidence = points.T
        confidence[:] = confidence.clip(0, 1)
        points[(x < 0) | (x >= w) | (y < 0) | (y >= h)] = 0
        neck = (points[5] + points[6]) / 2
        neck[2] = min(confidence[5], confidence[6])
        if not neck[2]:
            neck[:] = 0
        coords = np.vstack((points, neck))[_ORDER].ravel().tolist()
        people.append({"person_id": [person], "score": float(scores[index]),
                       "pose_keypoints_2d": coords})
    return people


def _rate(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError("a positive finite fps is required")
    return value


def _sequence(directory):
    files = {}
    pattern = None
    for path in directory.iterdir():
        if path.suffix.lower() != ".png":
            continue
        match = re.fullmatch(r"(.*?)([0-9]+)([^0-9]*)", path.stem)
        if not match or not path.is_file():
            raise ValueError("expected numbered PNG files")
        prefix, number, suffix = match.groups()
        if pattern is None:
            pattern = prefix, suffix
        if pattern != (prefix, suffix) or int(number) in files:
            raise ValueError("mixed or duplicate PNG numbering")
        files[int(number)] = path
    if not files or max(files) - min(files) + 1 != len(files):
        raise ValueError("empty or discontinuous PNG sequence")
    return [files[i] for i in sorted(files)]


def _images(cv2, np, source, fps, info):
    info.update(fps=_rate(fps), timing="declared_png_fps")
    digest = hashlib.sha256()
    for i, path in enumerate(_sequence(source)):
        data = path.read_bytes()
        if not data.startswith(_PNG):
            raise ValueError(f"invalid PNG at frame {i}")
        digest.update(hashlib.sha256(data).digest())
        yield cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    info["source_sha256"] = digest.hexdigest()


def _video(cv2, source, fps, info):
    # Keep playlists and URL-like strings out of the FFmpeg backend.
    if not source.is_file():
        raise ValueError("expected a local video file or PNG directory")
    original = source.stat()
    with source.open("rb") as stream:
        header = stream.read(12)
        if not (header[4:8] == b"ftyp" or header.startswith(b"\x1aE\xdf\xa3")
                or (header[:4] == b"RIFF" and header[8:] == b"AVI ")):
            raise ValueError("expected a self-contained MP4/MOV, MKV/WebM or AVI")
        stream.seek(0)
        info["source_sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    cap = cv2.VideoCapture(str(source.resolve()), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    try:
        if not cap.isOpened():
            raise ValueError("cannot open local video with OpenCV FFmpeg")
        rate = _rate(cap.get(cv2.CAP_PROP_FPS))
        if fps is not None and not math.isclose(_rate(fps), rate, rel_tol=1e-6):
            raise ValueError("fps differs from video; cannot retime detections")
        info.update(fps=rate, timing="opencv_timestamps_cfr_unverified")
        expected = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        count = 0
        previous = -math.inf
        while True:
            ok, image = cap.read()
            if not ok:
                break
            stamp = cap.get(cv2.CAP_PROP_POS_MSEC)
            if count == 0:
                origin = stamp
            if (not math.isfinite(stamp) or stamp <= previous
                    or abs(stamp - origin - count * 1000 / rate) > 2):
                raise ValueError(f"frame {count}: VFR, missing frame or unreliable timestamp")
            previous = stamp
            yield image
            count += 1
        if not count or count != expected:
            raise ValueError(f"decoded {count} frames, video reports {expected}")
        current = source.stat()
        if original.st_ino != current.st_ino or original.st_mtime_ns != current.st_mtime_ns:
            raise ValueError("video changed during detection")
    finally:
        cap.release()


def detect(source: Path, model: Path, *, fps=None, threshold=.45):
    """Extract one OpenPose record per input frame from trusted local files."""
    if not isinstance(model, Path) or not model.is_file() or model.suffix.lower() != ".onnx":
        raise ValueError("provide a trusted local RTMO-S .onnx file")
    if not isinstance(source, Path) or not source.exists():
        raise ValueError("provide a local video file or PNG directory")
    if type(threshold) not in (int, float) or not 0 <= threshold <= 1:
        raise ValueError("threshold must be in [0, 1]")
    try:
        import cv2
        import numpy as np
        import onnxruntime as ort
    except ImportError as exc:
        raise RuntimeError("stage detection requires numpy, opencv-python and onnxruntime") from exc

    data = model.read_bytes()
    info = {"model_sha256": hashlib.sha256(data).hexdigest(), "threshold": threshold,
            "onnxruntime": ort.__version__, "opencv": cv2.__version__,
            "people_per_frame": [], "empty_frames": [], "crowded_frames": []}
    engine = _session(ort, data)
    del data
    poses = []
    frames = (_images(cv2, np, source, fps, info) if source.is_dir()
              else _video(cv2, source, fps, info))
    with closing(frames):
        for i, image in enumerate(frames):
            if image is None or not image.size:
                raise ValueError(f"cannot decode frame {i}")
            if i == 0:
                height, width = image.shape[:2]
            elif image.shape[:2] != (height, width):
                raise ValueError(f"frame {i}: changed dimensions")
            people = _infer(cv2, np, engine, image, threshold, i)
            if not people:
                info["empty_frames"].append(i)
            info["people_per_frame"].append(len(people))
            # Never silently drop a third person or force the top two into roles.
            # One ambiguous frame need not destroy the rest of the take.
            row = {"version": 1.3, "people": people}
            if len(people) > 2:
                info["crowded_frames"].append(i)
                row.update(people=[], unassigned=people)
            poses.append(row)
    return {"width": width, "height": height, "fps": info["fps"],
            "poses": poses, "detection": info}
