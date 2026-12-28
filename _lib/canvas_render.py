"""Playwright frontend. Run from the project directory on the render PC."""
import base64
from contextlib import contextmanager
from dataclasses import dataclass
import http.server
import io
from pathlib import Path
import secrets
import subprocess
import sys
import threading
from typing import Callable

from media_tools import playwright_options
from canvas_delivery import audit, deliver, grid, require, run, verify


# Encoder, file signature and end marker for the browser-to-encoder transport.
FRAME_FORMATS = {
    'jpeg': ('mjpeg', b'\xff\xd8', b'\xff\xd9'),
    'png': ('png', b'\x89PNG\r\n\x1a\n', b'\x00\x00\x00\x00IEND\xaeB`\x82'),
}


def snap(page, i, t):
    return base64.b64decode(page.evaluate('a=>window.draw(a)', [i, t]))


def pipeframes(page, script, i, n, fps, enc, size, *, frame_format='jpeg'):
    """One outstanding frame at a time. PNG avoids JPEG ringing on ink and titles."""
    require(frame_format in FRAME_FORMATS, 'expected jpeg or png')
    _, header, trailer = FRAME_FORMATS[frame_format]
    endpoint = '/'+secrets.token_urlsafe(20)
    doc = f'<canvas width="{size[0]}" height="{size[1]}"></canvas>'.encode()

    tally = 0
    write_lock = threading.Lock()

    class Frames(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path != endpoint:
                return self.send_error(404)
            self.send_response(200)
            self.send_header('Content-Type', 'text/html;charset=utf-8')
            self.send_header('Content-Length', str(len(doc)))
            self.end_headers()
            self.wfile.write(doc)

        def do_POST(self):
            nonlocal tally
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 16000000:
                return self.send_error(400)
            data = self.rfile.read(length)
            if len(data) != length or not data.startswith(header) or not data.endswith(trailer):
                return self.send_error(400)
            with write_lock:
                if self.path != f'{endpoint}/{tally}' or tally >= n:
                    return self.send_error(400)
                enc.stdin.write(data)
                tally += 1
            self.send_response(204)
            self.end_headers()

    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Frames) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            page.goto(f'http://127.0.0.1:{server.server_port}'+endpoint)
            page.add_script_tag(content=script)
            page.evaluate("""async ([i,n,fps,mime])=>{
                for(let k=0;k<n;k++){
                  const shot=frameAt(i,k/fps);
                  if(shot?.frame!==undefined && shot.frame!==k)
                    throw Error('expected frame '+k+', scene drew '+shot.frame);
                  const blob=await new Promise(resolve=>cv.toBlob(resolve,mime,.97));
                  if(!blob || !(await fetch(location.href+'/'+k,{method:'POST',body:blob})).ok)
                    throw Error('failed to stream frame '+k);
                }}""", [i, n, fps, 'image/'+frame_format])
            require(tally == n, 'incomplete render')
        finally:
            server.shutdown()
            thread.join()


@dataclass
class Batch:
    ids: list
    names: list
    counts: list
    marks: Callable
    covers: list
    mix: Callable
    events: Callable
    source: Callable
    fps: int = 30
    size: tuple = (540, 960)
    budget: int = 18950
    proof_extra: Callable = None
    audio: Callable = lambda i: None
    tolerance_ms: float = 40
    reference: Callable = lambda i: None
    frame_format: str = 'jpeg'

    def __post_init__(self):
        require(all(len(x) == len(self.ids) for x in (self.names, self.counts, self.covers)),
                'one key, duration and cover per clip')
        require(self.size in ((540, 960), (960, 540)), 'expected portrait or landscape')
        require(self.frame_format in FRAME_FORMATS, 'expected jpeg or png')

    @contextmanager
    def scene(self, scale):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(**playwright_options(p.chromium), headless=True,
                args=['--disable-gpu', '--disable-background-timer-throttling'])
            try:
                page = browser.new_page()
                page.on('pageerror', lambda e: print(e, flush=True))
                w, h = self.size
                page.set_content(f'<canvas width="{w*scale}" height="{h*scale}"></canvas>')
                page.add_script_tag(content=self.source())
                page.evaluate("""mime=>void (window.draw=([i,t])=>{
                    frameAt(i,t);return cv.toDataURL(mime,.974).split(",")[1]})""",
                              'image/'+self.frame_format)
                yield page
            finally:
                browser.close()

    def proof(self, page, i):
        from PIL import Image
        grid([Image.open(io.BytesIO(snap(page, i, t))) for t in self.marks(i)],
             'proof/'+self.ids[i]+'.jpg')
        if self.proof_extra:
            self.proof_extra(page, i)

    def finish(self, key, n, fps, marks, page=None):
        i = self.names.index(key)
        return deliver(key, n, fps, marks, self.covers[i], self.events(page, i), size=self.size,
                       budget=self.budget, audio=self.audio(i), tolerance_ms=self.tolerance_ms,
                       reference=self.reference(i))

    def movie(self, page, i):
        key, n = self.names[i], self.counts[i]
        codec = FRAME_FORMATS[self.frame_format][0]
        cmd = [audit.FF, '-v', 'error', '-xerror', '-y', '-f', 'image2pipe', '-threads', '2', '-c:v', codec,
               '-framerate', str(self.fps), '-i', '-', '-an', '-vf',
               'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
               '-colorspace', 'bt709', '-color_trc', 'bt709', '-color_primaries', 'bt709',
               '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '5', '-crf', '15', key+'_raw.mp4']
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
            pipeframes(page, self.source(), i, n, self.fps, enc, tuple(2*x for x in self.size),
                       frame_format=self.frame_format)
            enc.stdin.close()
            require(enc.wait() == 0, 'encode failed: '+key)
        if not self.audio(i):
            self.mix(page, i, key, n/self.fps)
        return self.finish(key, n, self.fps, self.marks(i), page)

    def resume(self, keys):
        """Reuse complete picture intermediates left by an interrupted batch."""
        import cv2
        with self.scene(2) as page:
            for letter in keys:
                i = self.ids.index(letter)
                key, n = self.names[i], self.counts[i]
                if Path(f'out/{key}_audit.json').exists():
                    self.recheck([key])
                    continue
                raw = Path(key+'_raw.mp4')
                if raw.exists():
                    cap = cv2.VideoCapture(str(raw))
                    complete = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == n
                    cap.release()
                    if complete:
                        if not self.audio(i):
                            self.mix(page, i, key, n/self.fps)
                        self.finish(key, n, self.fps, self.marks(i), page)
                        continue
                self.movie(page, i)

    def recheck(self, keys, equal=()):
        tracks = {}
        for key in keys or self.names:
            i = self.names.index(key)
            rows = verify(key, self.counts[i], self.fps, self.events(None, i), self.size,
                          tolerance_ms=self.tolerance_ms, reference=self.reference(i))
            r = rows['out/'+key+'.mp4']
            tracks[key] = r['audio']
            print(key, r['frames'], r['lufs'], r['tp'], len(r['peaks']), 'events',
                  'both files' if Path('out/'+key+'_master.mp4').exists() else 'archived master report')
        for group in equal:
            require(len({tracks[k] for k in group if k in tracks}) <= 1, f'audio mismatch: {group}')
        return tracks

    def main(self):
        mode = sys.argv[1]
        if mode == 'verify':
            names = [self.names[self.ids.index(k)] if k in self.ids else k for k in sys.argv[2:]]
            return self.recheck(names)
        require(mode in ('movie', 'proof', 'finish', 'audio', 'resume'),
                'expected movie, proof, audio, finish, verify or resume')
        keys = sys.argv[2:] or self.ids
        if len(keys) == 1 and keys[0] not in self.ids:
            keys = list(keys[0])  # legacy concatenated one-letter IDs
        require(all(k in self.ids for k in keys), 'unknown clip id')
        if mode == 'resume':
            return self.resume(keys)
        if mode in ('proof', 'audio'):
            Path('proof').mkdir(exist_ok=True)
        if mode == 'finish':
            for k in keys:
                i = self.ids.index(k)
                self.finish(self.names[i], self.counts[i], self.fps, self.marks(i))
            return
        with self.scene(2 if mode == 'movie' else 1) as page:
            for k in keys:
                i = self.ids.index(k)
                if mode == 'audio':
                    if self.audio(i):
                        continue
                    self.mix(page, i, self.names[i], self.counts[i]/self.fps)
                    run('-i', self.names[i]+'.wav', '-ar', 24000, '-ac', 1, '-b:a', '72k', 'proof/'+k+'.mp3')
                elif mode == 'proof':
                    self.proof(page, i)
                else:
                    self.movie(page, i)
                print(self.names[i], mode, 'OK', flush=True)
