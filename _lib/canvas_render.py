"""Playwright frontend. Run from the project directory on the render PC."""
import base64
import http.server
import io
import json
import secrets
import subprocess
import sys
import threading
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from canvas_delivery import audit, deliver, delivery_targets, fingerprint, grid, require, run, verify
from media_tools import playwright_options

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


def _seal(values):
    return sha256(json.dumps(values, sort_keys=True, allow_nan=False).encode()).hexdigest()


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
    validate_picture: Callable = None
    stereo_listen: bool = False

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

    def finish(self, key, n, fps, marks, page=None, *, replace=True):
        i = self.names.index(key)
        raw = Path(key+'_raw.mp4')
        events = self.checkpoint(i, raw)
        require((n, fps) == (self.counts[i], self.fps), 'picture clock mismatch')
        require(_seal(events) == _seal(self.events(page, i)), 'scene events changed')

        def inputs():
            data = self._inputs(i)
            require(_seal(self.checkpoint(i, raw)) == _seal(events), 'scene events changed')
            return data

        return deliver(key, n, fps, marks, self.covers[i], events, size=self.size,
                       budget=self.budget, audio=self.audio(i), tolerance_ms=self.tolerance_ms,
                       reference=self.reference(i), inputs=inputs, stereo_listen=self.stereo_listen,
                       replace=replace)

    def _inputs(self, i):
        key = self.names[i]
        values = {'picture': fingerprint(Path(key+'_raw.picture.json')),
                  'audio': fingerprint(Path(self.audio(i) or key+'.wav')),
                  'stereo_listen': self.stereo_listen}
        if self.reference(i) is not None:
            values['reference'] = fingerprint(Path(self.reference(i)))
        return values

    def _recipe(self, i, script):
        return {'source': sha256(script.encode()).hexdigest(), 'clip': self.ids[i], 'index': i,
                    'size': [2*x for x in self.size], 'fps': self.fps, 'frames': self.counts[i],
                    'transport': self.frame_format, 'encoder': 'bt709-crf15-v1'}

    def checkpoint(self, i, path):
        """Verify picture, exact source, transport and measured cues before resuming."""
        path = Path(path)
        packet = json.loads(path.with_suffix('.picture.json').read_text(encoding='utf-8'))
        require(isinstance(packet, dict) and packet.pop('seal', None) == _seal(packet),
                'incomplete picture receipt')
        require(packet.get('recipe') == self._recipe(i, self.source()),
                'scene, clock or renderer changed; render a new picture')
        require(packet.get('picture') == fingerprint(path), 'picture changed; render again')
        return packet['events']

    def picture(self, page, i, path, *, validate=None):
        """Commit only a complete encode. Subclasses can check full-run bounds first."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        script = self.source()
        recipe = self._recipe(i, script)
        with TemporaryDirectory(dir=path.parent) as tmp:
            video = Path(tmp)/'picture.mp4'
            cmd = [audit.FF, '-nostdin', '-v', 'error', '-xerror', '-f', 'image2pipe',
                   '-threads', '2', '-c:v', FRAME_FORMATS[self.frame_format][0],
                   '-framerate', str(self.fps), '-i', '-', '-an', '-vf',
                   'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
                   '-colorspace', 'bt709', '-color_trc', 'bt709', '-color_primaries', 'bt709',
                   '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '2', '-crf', '15', str(video)]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
                pipeframes(page, script, i, self.counts[i], self.fps, enc, recipe['size'],
                           frame_format=self.frame_format)
                enc.stdin.close()
                require(enc.wait() == 0, 'encode failed: '+str(path))
            if validate:
                validate(page, i)
            events = self.events(page, i)
            require(self.source() == script, 'scene changed during render')
            packet = {'recipe': recipe, 'events': events, 'picture': fingerprint(video)}
            packet['seal'] = _seal(packet)
            receipt = Path(tmp)/'receipt.json'
            receipt.write_text(json.dumps(packet, indent=2), encoding='utf-8')
            video.replace(path)
            receipt.replace(path.with_suffix('.picture.json'))
            return events

    def movie(self, page, i, *, replace=True):
        key, n = self.names[i], self.counts[i]
        self.picture(page, i, key+'_raw.mp4', validate=self.validate_picture)
        if not self.audio(i):
            self.mix(page, i, key, n/self.fps)
        return self.finish(key, n, self.fps, self.marks(i), page, replace=replace)

    def resume(self, keys):
        """Never infer a matching render from a frame count or a previous audit."""
        with self.scene(2) as page:
            for letter in keys:
                i = self.ids.index(letter)
                key, n = self.names[i], self.counts[i]
                raw = Path(key+'_raw.mp4')
                targets = delivery_targets(key, n, self.fps, self.covers[i])
                complete = targets['audit'].is_file()
                if not complete:
                    # Missing audit does not prove an empty destination. Stop before
                    # rendering or mixing, and enforce exclusive creation at publish too.
                    occupied = [str(p) for p in targets.values() if p.exists() or p.is_symlink()]
                    require(not occupied, f'{key}: unverified existing output {occupied}; '
                            'inspect before an explicit movie or finish rebuild')
                try:
                    events = self.checkpoint(i, raw)
                except (ValueError, OSError) as exc:
                    if complete:
                        raise ValueError(f'{key}: unverified existing output; use verify to inspect '
                                         'or movie to rebuild') from exc
                    self.movie(page, i, replace=False)
                    continue
                require(_seal(self.events(page, i)) == _seal(events), 'scene events changed')
                if complete:
                    inputs = self._inputs(i)
                    inputs['audit'] = fingerprint(Path('out')/(key+'_audit.json'))
                    listen = Path('out', key+'.mp3')
                    require(listen.is_file(), 'missing listening copy; explicitly rebuild')
                    inputs['listen'] = fingerprint(listen)
                    meta = Path('out', key+'_inputs.json')
                    require(meta.is_file() and json.loads(meta.read_text(encoding='utf-8')) == inputs,
                            'delivery inputs changed; explicitly rebuild the mix or picture')
                    self.recheck([key])
                    continue
                if not self.audio(i):
                    self.mix(page, i, key, n/self.fps)
                self.finish(key, n, self.fps, self.marks(i), page, replace=False)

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
