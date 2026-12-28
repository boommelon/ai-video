import { selectComposition, renderMedia } from '@remotion/renderer';
import path from 'path';
import fs from 'fs';

const WORK = process.cwd();
const serveUrl = path.join(WORK, 'dist');
const outVideo = path.join(WORK, 'b004_comic_video_only.mp4');

const browserCandidates = [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
];
const browserExecutable = browserCandidates.find((p) => fs.existsSync(p));
if (!browserExecutable) {
  throw new Error('No local Chrome/Edge executable found!');
}

console.log('[win-render] Using browser:', browserExecutable);
console.log('[win-render] Serve URL:', serveUrl);

const composition = await selectComposition({
  serveUrl,
  id: 'B004ComicC',
  browserExecutable,
  chromiumOptions: { gl: 'angle' },
});

console.log(
  `[win-render] Composition ${composition.id}: ${composition.width}x${composition.height} @ ${composition.fps}fps, ${composition.durationInFrames} frames`
);

const t0 = Date.now();
let lastPct = -1;

await renderMedia({
  composition,
  serveUrl,
  codec: 'h264',
  crf: 16,
  pixelFormat: 'yuv420p',
  imageFormat: 'jpeg',
  jpegQuality: 92,
  outputLocation: outVideo,
  browserExecutable,
  concurrency: 6,
  chromiumOptions: { gl: 'angle' },
  overwrite: true,
  onProgress: ({ progress, renderedFrames }) => {
    const pct = Math.floor(progress * 100);
    if (pct >= lastPct + 5 || renderedFrames === composition.durationInFrames) {
      lastPct = pct;
      const el = ((Date.now() - t0) / 1000).toFixed(1);
      console.log(`  [render] ${pct}% (${renderedFrames}/${composition.durationInFrames}) elapsed=${el}s`);
    }
  },
});

console.log(`[win-render] DONE in ${((Date.now() - t0) / 1000).toFixed(1)}s -> ${outVideo}`);
