"""Shared 1080p movie export and verification for Canvas and pre-rendered cuts. No browser or OpenCV needed for rechecks."""
import json
import re
import subprocess
import wave
from contextlib import contextmanager
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

import audit_v3 as audit
import numpy as np
from canvas_audio import SR
from media_tools import stage_outputs


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(*args):
    cmd = [audit.FF, '-hide_banner', '-nostdin', '-threads', '1', '-y', *map(str, args)]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr[-950:].decode(errors='replace'))
    return result


def packet_clock(text, n, fps):
    """Use FFmpeg's stream-copy packet log, including original PTS and AAC preroll."""
    def field(name, i):
        match = re.search(rf'^#{name} {i}:\s*(.+)$', text, re.M)
        require(match, f'missing {name} for stream {i}')
        return match[1].strip()

    require(text.count('#tb ') == 2 and field('media_type', 0) == 'video'
            and field('media_type', 1) == 'audio', 'expected video and audio only')
    require(field('sample_rate', 1) == str(SR) and field('channel_layout_name', 1) == 'stereo',
            'expected 48 kHz stereo')
    width, height = map(int, field('dimensions', 0).split('x'))
    video, audio = [], []
    for line in text.splitlines():
        if not line or line.startswith('#'):
            continue
        i, _, pts, duration = map(int, line.split(',')[:4])
        (video, audio)[i].append((pts, duration))
    tick = Fraction(field('tb', 0)) * fps
    require(len(video) == n and all(pts*tick == j and dt*tick == 1
            for j, (pts, dt) in enumerate(sorted(video))), 'video frame count or PTS mismatch')
    require(audio and Fraction(field('tb', 1)) == Fraction(1, SR)
            and audio[0][0] in (-1024, 0) and all(dt > 0 for _, dt in audio)
            and all(a+dt == b for (a, dt), (b, _) in zip(audio, audio[1:])), 'audio PTS gap')
    end = sum(audio[-1])
    # Decoder padding cannot justify a short track. Never admit a full extra frame.
    require(0 <= end-round(n*SR/fps) < min(1024, SR/fps), 'audio duration mismatch')
    return dict(width=width, height=height, frames=n, fps=fps, audio_seconds=end/SR)


def event_peaks(pcm, times, tolerance_ms=40):
    """Nearest event owns its half of overlapping windows. Timings are seconds."""
    require(np.isfinite(pcm).all(), 'nonfinite audio')
    rms = np.sqrt(np.mean(pcm[:len(pcm)//240*240].reshape(-1, 480)**2, axis=1))
    centers = (np.arange(len(rms))+.5)/200
    events = sorted(set(times))
    peaks = []
    for i, t in enumerate(events):
        left = max(t-.12, (events[i-1]+t)/2 if i else 0)
        right = min(t+.12, (events[i+1]+t)/2 if i+1 < len(events) else len(pcm)/SR)
        a, b = np.searchsorted(centers, [left, right])
        require(0 <= t < len(pcm)/SR and a < b, f'event outside audio at {t}')
        k = a+int(np.argmax(rms[a:b]))
        offset = round(float(centers[k]-t)*1000, 3)
        require(rms[k] > 1e-5 and rms[k] > 1.1*np.median(rms[a:b]), f'no distinct peak at {t}')
        peaks.append(dict(time=t, offset_ms=offset))
        require(abs(offset) <= tolerance_ms, f'event at {t}s displaced {offset} ms')
    return peaks


def fingerprint(path):
    h = sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def compare_events(pcm, reference, times):
    """Compare local stereo waveforms against an aligned mix, allowing gain changes.

    No search for a better offset: both inputs must use the same 48 kHz clock.
    This tests continuity with a reference, not the meaning of a sound.
    """
    def similarity(u, v):
        norm = np.sqrt(np.sum(u*u)*np.sum(v*v))
        return float(np.sum(u*v)/norm) if norm > 0 and np.isfinite(norm) else -1.

    events = sorted(set(times))
    matches = []
    for i, t in enumerate(events):
        left = max(0, t-.06, (events[i-1]+t)/2 if i else 0)
        right = min(t+.06, (events[i+1]+t)/2 if i+1 < len(events) else len(pcm)/SR)
        a, b = round(left*SR), round(right*SR)
        require(0 <= t < len(pcm)/SR and a < b <= len(reference), f'missing reference at {t}s')
        # AAC may discard high-frequency noise. Include a 0.25 ms averaged
        # waveform but keep full bandwidth for clicks that average to zero.
        x, y = (v[a:b].astype(float) for v in (pcm, reference))
        score = similarity(x, y)
        length = len(x)//12*12
        if length:
            smooth = [v[:length].reshape(-1,12,2).mean(axis=1) for v in (x,y)]
            if all(np.mean(u*u) > 1e-4*np.mean(v*v) for u,v in zip(smooth,(x,y))):
                score = max(score, similarity(*smooth))
        require(score >= .70, f'event audio differs at {t}s (similarity {score:.3f})')
        matches.append(dict(time=t, similarity=round(score, 5)))
    return matches


def decode(path):
    raw = run('-xerror', '-i', path, '-map', '0:a:0', '-vn', '-ar', SR, '-ac', 2,
              '-f', 'f32le', '-').stdout
    return np.frombuffer(raw, '<f4').reshape(-1, 2)


def inspect_file(path, n, fps, times, *, tolerance_ms=40, reference=None):
    log = run('-v', 'error', '-xerror', '-copyts', '-i', path, '-map', 0,
              '-c', 'copy', '-f', 'framecrc', '-').stdout.decode()
    row = packet_clock(log, n, fps)
    lu, tp = audit.measure_loudness(str(path))
    data = run('-i', path, '-vn', '-c:a', 'copy', '-f', 'adts', '-').stdout
    pcm = decode(path)
    length = round(n*SR/fps)
    require(length <= len(pcm) < length+1024, 'decoded sample count mismatch')
    row.update(lufs=lu, tp=tp, bytes=path.stat().st_size, faststart=audit.is_faststart(path),
               sha256=fingerprint(path), audio=sha256(data).hexdigest(),
               peaks=event_peaks(pcm[:length], times, tolerance_ms))
    if reference is not None:
        row['matches'] = compare_events(pcm[:length], reference, times)
    return row


def check_pair(master, preview, path, n, fps, size):
    def report(r):
        require((r['frames'], r['fps']) == (n, fps) and r['faststart'], 'clock or faststart mismatch')
        return dict(features=dict(width=r['width'], height=r['height'], dur_file=r['frames']/r['fps']),
                    safety_checks=audit.audio_checks(r['lufs'], r['tp']))

    a, b = report(master), report(preview)
    for c in a['safety_checks'] + audit.delivery_checks(a, b, path):
        require(c['ok'], f"{path} {c['metric']}={c['value']} expected {c['rule']}")
    require((preview['width'], preview['height']) == size, 'wrong preview resolution')
    require(master['audio'] == preview['audio'], 'AAC tracks differ')


def compare_picture(master, preview, n, fps, size):
    """Catch missing impact frames and wrong cuts despite matching PTS and AAC.

    Packet timestamps are checked separately. Decode in presentation order,
    assign each frame its ordinal, and never extend a shorter decode. FFmpeg
    emits one small statistics row per frame instead of piping raw 1080p video.
    """
    w, h = repeat_size(*size)
    scale = f'scale={w}:{h}:flags=area,format=yuv444p,settb=1/{fps},setpts=N'
    graph = (f'[0:v:0]{scale}[m];[1:v:0]{scale}[p];'
             '[m][p]psnr=stats_file=-:shortest=1:repeatlast=0[compared]')
    log = run('-v', 'error', '-xerror', '-i', master, '-threads', 1, '-i', preview,
              '-filter_complex_threads', 1, '-filter_complex', graph,
              '-map', '[compared]', '-f', 'null', '-').stdout.decode().splitlines()
    require(len(log) == n, f'compared {len(log)} decoded frames, expected {n}')
    # Compare each plane so an isolated hue change cannot hide behind equal luma.
    # This coarse tolerance allows compression noise. Tiny details still need review.
    limit = 16
    worst, index = -1., 0
    for i, line in enumerate(log):
        stats = dict(token.split(':', 1) for token in line.split())
        require(int(stats['n']) == i+1, f'missing picture statistics at frame {i}')
        error = max(float(stats['mse_'+c]) for c in 'yuv') ** .5
        require(error <= limit, f'preview picture differs at frame {i} '
                f'({i/fps:.3f}s, channel RMSE {error:.2f} > {limit})')
        if error > worst:
            worst, index = error, i
    return dict(frames=n, size=[w, h], max_rmse=round(worst, 3), worst_frame=index, limit=limit)


def verify_pair(master, preview, n, fps, times=(), *, size=None, tolerance_ms=40,
                reference=None, saved_rows=None):
    """Read-only checks for any renderer. Offline master fallback only for legacy reports."""
    require(n > 0 and fps > 0 and 0 <= tolerance_ms <= 120, 'invalid clock or tolerance')
    times = tuple(times)
    require(all(np.isfinite(t) and 0 <= t < n/fps for t in times), 'invalid event time')
    require(Path(master).resolve() != Path(preview).resolve(), 'identical output paths')
    require(reference is None or times, 'reference requires event times')
    ref = decode(reference) if reference is not None and times else None
    digest = fingerprint(reference) if ref is not None else None
    rows = {}
    offline = saved_rows is not None and not Path(master).exists()
    for name in (master, preview):
        path = Path(name)
        if name == master and offline:
            require(ref is None, 'reference check requires both files')
            rows[name] = saved_rows[name]
            continue
        row = inspect_file(path, n, fps, times, tolerance_ms=tolerance_ms, reference=ref)
        if ref is not None:
            row['reference_sha256'] = digest
        if saved_rows is not None:
            require(all(row[k] == saved_rows[name][k] for k in ('sha256', 'bytes', 'audio')),
                    str(name)+' changed')
        rows[name] = row
    if size is None:
        size = tuple(rows[master][k]//2 for k in ('width','height'))
    check_pair(rows[master], rows[preview], Path(preview), n, fps, size)
    rows[preview]['picture'] = (dict(frames=0, skipped='offline master') if offline else
                                compare_picture(master, preview, n, fps, size))
    return rows


def verify(key, n, fps, times, size=(540, 960), *, saved=True, tolerance_ms=40, reference=None):
    """Recheck existing files read-only. For an offline master, verify its saved report only."""
    base = 'out/'+key
    big, small = base+'_master.mp4', base+'.mp4'
    old = json.loads(Path(base+'_audit.json').read_text()) if saved else None
    return verify_pair(big, small, n, fps, times, size=size, saved_rows=old,
                       tolerance_ms=tolerance_ms, reference=reference)


def normalize(key, n, fps):
    return normalize_mix(key+'.wav', key+'.m4a', n, fps)


def validate_mix(src, n, fps):
    samples = round(n*SR/fps)
    try:
        with wave.open(str(src)) as f:
            rate, channels, frames = f.getframerate(), f.getnchannels(), f.getnframes()
            # A truncated file can still advertise the original WAV data length.
            if frames >= samples:
                f.setpos(samples-1)
                require(len(f.readframes(1)) == channels*f.getsampwidth(), 'truncated WAV data')
    except wave.Error:  # IEEE float WAV used by NumPy/SciPy mixers
        from scipy.io import wavfile
        rate, data = wavfile.read(src, mmap=True)
        frames, channels = data.shape if data.ndim == 2 else (len(data), 1)
    require((rate, channels) == (SR, 2), 'expected stereo 48 kHz WAV')
    require(frames >= samples, f'short mix: {frames} samples, expected at least {samples}')
    return frames, samples


def normalize_mix(src, dest, n, fps):
    frames, samples = validate_mix(src, n, fps)
    trim = '' if frames == samples else f'atrim=end_sample={samples},'
    target = trim+'loudnorm=I=-14:TP=-2.6:LRA=9'
    meter = run('-i', src, '-vn', '-af', target+':print_format=json', '-f', 'null', '-')
    stats = json.loads(re.search(rb'{\s*"input_i".*?}', meter.stderr, re.S)[0])
    filt = target+(':measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}'
                   ':measured_thresh={input_thresh}:offset={target_offset}:linear=true').format(**stats)
    # loudnorm can timestamp its partial last block on a 100 ms boundary.
    # At 9.25 s we measured 444000 decoded samples but a 446640-tick AAC end.
    # Re-clock only our continuous, normalized WAV, never incoming media at audit.
    clock = f',aresample={SR},asetpts=N/SR/TB'
    for limit in (.67, .57, .48):
        limiter = f',aresample=192000,alimiter=limit={limit}:level=0:attack=5:release=58:latency=1'
        run('-i', src, '-af', filt+limiter+clock, '-ar', SR, '-c:a', 'aac', '-b:a', '192k', dest)
        _, tp = audit.measure_loudness(str(dest))
        if tp is not None and tp <= -1.25:
            break


def grid(images, dest):
    from PIL import Image
    w, h = (180, 320) if images[0].width < images[0].height else (320, 180)
    sheet = Image.new('RGB', (7*(w+3), ((len(images)+6)//7)*(h+3)), '#202020')
    for i, im in enumerate(images):
        sheet.paste(im.resize((w, h), Image.Resampling.LANCZOS), (i%7*(w+3), i//7*(h+3)))
    sheet.save(dest, quality=93)


def repeat_size(width, height):
    """Preserve the frame aspect ratio at a 160 px long edge."""
    scale = 160 / max(width, height)
    return max(1, round(width*scale)), max(1, round(height*scale))


def stills(base, n, fps, marks, cover):
    import cv2
    from PIL import Image
    indices = {round(t*fps) for t in marks}
    cap = cv2.VideoCapture(base+'.mp4')
    last, images, repeats, longest = None, [], 0, 0
    try:
        for k in range(n):
            ok, frame = cap.read()
            require(ok, f'bad frame {k}')
            small = cv2.resize(frame, repeat_size(frame.shape[1], frame.shape[0]))
            repeats = repeats+1 if np.array_equal(last, small) else 0
            last, longest = small, max(longest, repeats)
            if k in indices:
                images.append(Image.fromarray(frame[:, :, ::-1]))
            if k == round(cover*fps):
                Image.fromarray(frame[:, :, ::-1]).save(base+'.jpg', quality=92)
    finally:
        cap.release()
    require(longest/fps <= .4, 'repeated frames over 0.4s')
    grid(images, base+'_sheet.jpg')
    return longest


@contextmanager
def _stage_pair(video, mix, master, preview, n, fps, times=(), *, size=(540, 960),
                budget=18950, copy_audio=False, tolerance_ms=40, reference=None,
                replace=False, keep_audio=None, extras=()):
    """Keep the entire delivery private until all checks and sidecars succeed."""
    master, preview = str(master), str(preview)
    targets = [Path(master), Path(preview)]
    if keep_audio:
        targets.append(Path(keep_audio))
    targets.extend(extras)
    require(n > 0 and fps > 0 and budget > 0, 'invalid duration or bitrate budget')
    require(size in ((540, 960), (960, 540)), 'invalid preview size')
    times = tuple(times)
    require(reference is None or times, 'reference requires event times')
    sources = {Path(p).resolve() for p in (video, mix, reference) if p is not None}
    outputs = {p.resolve() for p in targets}
    require(len(outputs) == len(targets) and outputs.isdisjoint(sources), 'overlapping files')
    require(len({p.parent.resolve() for p in targets[:2]}) == 1, 'use one output directory')
    with stage_outputs(targets, replace=replace) as staged:
        big, small = [staged[p] for p in targets[:2]]
        audio = staged[Path(keep_audio)] if keep_audio else big.parent/'.mix.m4a'
        if copy_audio:
            run('-i', mix, '-map', '0:a:0', '-c:a', 'copy', audio)
        else:
            normalize_mix(mix, audio, n, fps)
        run('-i', video, '-i', audio, '-map', '0:v:0', '-map', '1:a:0',
            '-c', 'copy', '-movflags', '+faststart', big)
        rate = min(2690, int(budget*fps/n))
        for _ in range(3):
            run('-i', big, '-vf', f'scale={size[0]}:{size[1]}:flags=lanczos', '-c:v', 'libx264',
                '-preset', 'fast', '-threads', 4, '-crf', 17, '-maxrate', f'{rate}k', '-bufsize', f'{rate}k',
                '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', small)
            if small.stat().st_size <= 3_000_000:
                break
            rate = int(rate*.8)
        rows = verify_pair(big, small, n, fps, times, size=size, tolerance_ms=tolerance_ms,
                           reference=(reference or mix) if times else None)
        yield {master: rows[big], preview: rows[small]}, staged


def export_pair(video, mix, master, preview, n, fps, times=(), *, size=(540, 960),
                budget=18950, copy_audio=False, tolerance_ms=40, reference=None,
                replace=False, keep_audio=None):
    """Mux a finished 1080p picture with a WAV or an approved AAC stream."""
    with _stage_pair(video, mix, master, preview, n, fps, times, size=size, budget=budget,
                     copy_audio=copy_audio, tolerance_ms=tolerance_ms, reference=reference,
                     replace=replace, keep_audio=keep_audio) as (rows, _):
        return rows


def delivery_targets(key, n, fps, cover, *, receipt=True):
    """The complete write set, shared by resume preflight and actual delivery."""
    base = 'out/'+key
    files = dict(master=Path(base+'_master.mp4'), preview=Path(base+'.mp4'),
                 audio=Path(key+'.m4a'), sheet=Path(base+'_sheet.jpg'), listen=Path(base+'.mp3'))
    if 0 <= round(cover*fps) < n:  # B009 uses a separately painted cover.
        files['cover'] = Path(base+'.jpg')
    files['audit'] = Path(base+'_audit.json')
    if receipt:
        files['receipt'] = Path(base+'_inputs.json')
    return files


def deliver(key, n, fps, marks, cover, times, *, size=(540, 960), budget=18950, audio=None,
            tolerance_ms=40, reference=None, inputs=None, stereo_listen=False, replace=True):
    files = delivery_targets(key, n, fps, cover, receipt=inputs is not None)
    master, pre = files['master'].as_posix(), files['preview'].as_posix()
    listen, report = files['listen'], files['audit']
    extras = [v for k, v in files.items() if k not in ('master', 'preview', 'audio')]
    if inputs is not None:
        receipt = files['receipt']
        before = inputs()
    with _stage_pair(key+'_raw.mp4', audio or key+'.wav', master, pre, n, fps, times,
                     size=size, budget=budget, copy_audio=bool(audio), replace=replace,
                     tolerance_ms=tolerance_ms, reference=reference, keep_audio=files['audio'],
                     extras=extras) as (rows, staged):
        movie = staged[Path(pre)]
        rows[pre]['longest_repeat_frames'] = stills(str(movie.with_suffix('')), n, fps, marks, cover)
        if stereo_listen:
            run('-i', staged[Path(master)], '-vn', '-ar', SR, '-ac', 2, '-b:a', '224k', staged[listen])
        else:
            run('-i', movie, '-vn', '-ar', 24000, '-ac', 1, '-b:a', '72k', staged[listen])
        staged[report].write_text(json.dumps(rows, indent=2))
        if inputs is not None:
            require(before == inputs(), 'render inputs changed during delivery')
            meta = dict(before, audit=fingerprint(staged[report]), listen=fingerprint(staged[listen]))
            staged[receipt].write_text(json.dumps(meta), encoding='utf-8')
        return rows


def export_cut(video, mix, n, fps, *, folder='out', prefix='', proof='proof', **options):
    """Common non-Canvas finish, keeping per-cut report and listening copy together."""
    base = Path(folder)
    report = Path(proof)/(prefix+'levels.json')
    listen = Path(proof)/(prefix+'final.mp3')
    require(not prefix or Path(prefix).name == prefix, 'invalid cut prefix')
    master, preview = [str(base/(prefix+name+'.mp4')) for name in ('master','preview')]
    with _stage_pair(video, mix, master, preview, n, fps, extras=[listen, report],
                     **options) as (rows, staged):
        levels = {}
        for name, path in [('master', master), ('preview', preview)]:
            row = rows[path]
            levels[name] = dict(LUFS=row['lufs'], dBTP=row['tp'], bytes=row['bytes'],
                                sha256=row['sha256'], frames=n, fps=fps, peaks=row['peaks'])
            for field in ('matches', 'reference_sha256', 'picture'):
                if field in row:
                    levels[name][field] = row[field]
        run('-i', staged[Path(master)], '-vn', '-b:a', '160k', staged[listen])
        staged[report].write_text(json.dumps(levels, indent=2))
        return rows


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Export on the render PC or verify an existing 1080p pair.")
    parser.add_argument('mode', choices=('export', 'check'))
    parser.add_argument('master')
    parser.add_argument('preview')
    parser.add_argument('--frames', required=True, type=int)
    parser.add_argument('--fps', required=True, type=int)
    parser.add_argument('--video', help='Finished 1080p picture')
    parser.add_argument('--mix', help='48 kHz stereo WAV')
    parser.add_argument('--landscape', action='store_true', help='Export a 960x540 preview')
    parser.add_argument('--reference', help='Independent, aligned reference mix for event checks')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--events', type=Path, help='JSON with frame anchors and optional fps and frames')
    group.add_argument('--anchors', type=int, nargs='+', help='Frame numbers of discrete hits')
    parser.add_argument('--tolerance-ms', type=float, default=40)
    args = parser.parse_args()
    if args.fps <= 0 or args.frames <= 0:
        parser.error('expected positive fps and frame count')
    frames = args.anchors or []
    if args.events:
        try:
            events = json.loads(args.events.read_text(encoding='utf-8-sig'))
        except (OSError, ValueError) as exc:
            parser.error(f'cannot read --events: {exc}')
        if not isinstance(events, dict):
            parser.error('--events requires a JSON object')
        for key, expected in [('fps', args.fps), ('frames', args.frames)]:
            if key in events and (type(events[key]) is not int or events[key] != expected):
                parser.error(f'--events {key}={events[key]!r} does not match --{key} {expected}')
        frames = events.get('anchors')
        if not isinstance(frames, list) or not frames:
            parser.error('--events requires a non-empty anchors list')
    if any(type(i) is not int or not 0 <= i < args.frames for i in frames):
        parser.error(f'expected integer anchor frames from 0 to {args.frames-1}')
    if args.reference and not frames:
        parser.error('--reference requires event anchors')
    opts = dict(n=args.frames, fps=args.fps, times=[f/args.fps for f in frames],
                reference=args.reference, tolerance_ms=args.tolerance_ms)
    if args.mode == 'export':
        if not args.video or not args.mix:
            parser.error('export requires --video and --mix')
        rows = export_pair(args.video, args.mix, args.master, args.preview,
                           size=(960,540) if args.landscape else (540,960), **opts)
    else:
        if args.video or args.mix or args.landscape:
            parser.error('check infers orientation and only reads the pair and optional reference')
        rows = verify_pair(args.master, args.preview, **opts)
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
