"""Local WebGL reference viewer, frame-accurate controls and dry contact sound."""
from __future__ import annotations

import base64
from contextlib import contextmanager
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import wave

if __package__:
    from .stage_pose import actor_order
else:
    from stage_pose import actor_order


HERE = Path(__file__).resolve().parent


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")


def viewer(bundle, path):
    # Use the repo's existing MIT distribution. A scene cannot supply scripts.
    lib = HERE.parent / "experiments/wukong-02/src"
    script = (lib/"three.min.js").read_text(encoding="utf-8")
    source = (HERE/"stage_view.js").read_text(encoding="utf-8")
    license_text = (lib/"three.LICENSE").read_text(encoding="utf-8")
    html = (HERE/"rehearsal.html").read_text(encoding="utf-8")
    html = html.replace("/*THREE*/", f"/*\n{license_text}\n*/\n{script}", 1)
    html = html.replace("/*VIEW*/", source, 1)
    bundle = dict(bundle, actor_order=actor_order(bundle))
    data = json.dumps(bundle, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    path.write_text(html.replace("/*BUNDLE*/null", data, 1), encoding="utf-8")


def sound(bundle, folder):
    import numpy as np
    if __package__:
        from .impact_sound import render
    else:
        from impact_sound import render

    pcm, report = render(bundle["foley"], len(bundle["frames"]), bundle["fps"])
    with wave.open(str(folder/"contacts.wav"), "wb") as stream:
        stream.setparams((2, 2, report["rate"], 0, "NONE", "not compressed"))
        stream.writeframes(np.rint(pcm * 32767).astype("<i2").tobytes())
    save_json(folder/"contacts.json", report)
    return report


# COCO-18 upper/lower pairs, no synthetic face landmarks.
_BONES = ((1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8),
          (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0))


def pose_image(bundle, index):
    from colorsys import hsv_to_rgb
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (bundle["width"], bundle["height"]))
    draw = ImageDraw.Draw(image)
    radius = max(1, round(min(image.size)/128))
    colors = [tuple(round(255*x) for x in hsv_to_rgb(i/18, 1, 1)) for i in range(18)]
    for person in bundle["poses"][index]["people"]:
        values = person["pose_keypoints_2d"]
        points = [values[j:j+3] for j in range(0, len(values), 3)]
        for i, (a,b) in enumerate(_BONES):
            if points[a][2] and points[b][2]:
                draw.line(points[a][:2] + points[b][:2], fill=tuple(c*3//5 for c in colors[i]),
                          width=2*radius)
        for i, (x,y,seen) in enumerate(points):
            if seen:
                draw.ellipse((x-radius,y-radius,x+radius,y+radius), colors[i])
    return image


def browser_args():
    args = ["--enable-unsafe-swiftshader"]
    if os.environ.get("STAGE_SOFTWARE_GL") == "1":
        args.append("--use-angle=swiftshader")
    return args


def browser_options(chromium):
    if os.environ.get("CHROME_PATH"):
        return {"executable_path": os.environ["CHROME_PATH"]}
    if Path(chromium.executable_path).is_file():
        return {"executable_path": chromium.executable_path}
    return {}


@contextmanager
def browser(path):
    from playwright.sync_api import Error, sync_playwright
    with sync_playwright() as driver:
        opts = browser_options(driver.chromium)
        try:
            chrome = driver.chromium.launch(headless=True, args=browser_args(), **opts)
        except Error as exc:
            raise RuntimeError("Set CHROME_PATH or install Playwright Chromium") from exc
        try:
            page = chrome.new_page()
            page.route("**/*", lambda route: route.continue_() if route.request.url.startswith("file:")
                       else route.abort())
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(path.resolve().as_uri())
            if errors or not page.evaluate("!!window.stage"):
                raise RuntimeError("WebGL stage unavailable: " + " ".join(errors))
            yield page
        except Error as exc:
            raise RuntimeError(f"WebGL render failed: {exc}") from exc
        finally:
            chrome.close()


def snapshot(page, frame, mode):
    from PIL import Image
    data = page.evaluate("""([f,mode])=>{
        const canvas = document.getElementById('view');
        const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
        if (!gl || gl.isContextLost()) return null;
        window.stage.draw(f, mode);
        const data = canvas.toDataURL('image/png').split(',')[1];
        return gl.isContextLost() ? null : data;
    }""", [frame, mode])
    if not data:
        raise RuntimeError(f"WebGL context lost at F{frame} ({mode}). Retry with STAGE_SOFTWARE_GL=1.")
    with Image.open(BytesIO(base64.b64decode(data))) as picture:
        return picture.convert("RGB")


def _ffmpeg():
    ff = shutil.which("ffmpeg")
    if not ff:
        from imageio_ffmpeg import get_ffmpeg_exe
        ff = get_ffmpeg_exe()
    return ff


def _encode(bundle, path, image, *, comment=None):
    w, h = bundle["width"], bundle["height"]
    if w % 2 or h % 2:
        raise ValueError("use even dimensions for H.264")
    args = [_ffmpeg(), "-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24",
            "-s", f"{w}x{h}", "-framerate",str(bundle["fps"]),"-i","-","-an",
            "-c:v","libx264","-threads","2","-crf","15","-preset","veryfast",
            "-pix_fmt","yuv420p","-movflags","+faststart"]
    if comment:
        args.extend(["-metadata", f"comment={comment}"])
    args.append(str(path))
    with subprocess.Popen(args, stdin=subprocess.PIPE) as enc:
        # Cuts pin both adjacent drawings. A held drawing has the same ink
        # and camera, including when a pose budget is used.
        previous, raw = None, None
        for i, source in enumerate(bundle["exposure"]):
            if source != previous:
                pixels = image(i)
                if pixels.size != (w,h) or pixels.mode != "RGB":
                    raise ValueError(f"unexpected image format at F{i}")
                raw, previous = pixels.tobytes(), source
            enc.stdin.write(raw)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError(f"failed to encode {path.name}")


def export(bundle, folder, passes, stills):
    """Keep creative effects out of the pose, depth, matte and ungraded passes."""
    if "pose" in passes:
        _encode(bundle, folder/"pose.mp4", lambda f: pose_image(bundle, f))
    if not stills and set(passes) <= {"pose"}:
        return
    with browser(folder/"stage.html") as page:
        def frame(i, mode):
            if mode == "effects":
                if __package__:
                    from .motion_trails import overlay
                else:
                    from motion_trails import overlay
                img = snapshot(page, i, "beauty")
                fx = overlay(bundle, i)
                img.paste(fx, mask=fx.getchannel("A"))
                return img
            return snapshot(page, i, mode)

        modes = {mode:mode for mode in passes if mode not in ("pose","masks")}
        if "masks" in passes:
            modes.update({f"mask-{i}": f"mask:{name}" for i,name in enumerate(actor_order(bundle))})
        for name, mode in modes.items():
            _encode(bundle, folder/(name+".mp4"), lambda i,m=mode: frame(i,m))
        for i in stills:
            for mode in ("before","beauty","effects","depth"):
                frame(i,mode).save(folder/f"F{i:05}-{mode}.png")
            pose_image(bundle,i).save(folder/f"F{i:05}-pose.png")
