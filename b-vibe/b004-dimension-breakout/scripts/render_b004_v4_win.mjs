import { selectComposition, renderMedia } from '@remotion/renderer';
import path from 'path';
import fs from 'fs';

const WORK = process.cwd();
const serveUrl = path.join(WORK, 'dist_v4');
const outVideo = path.join(WORK, 'b004_v4_video_only.mp4');

const browserCandidates = [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
];
const browserExecutable = browserCandidates.find((p) => fs.existsSync(p));
if (!browserExecutable) throw new Error('No Chrome/Edge found');

const composition = await selectComposition({
  serveUrl,
  id: 'B004ClearStory',
  browserExecutable,
  chromiumOptions: { gl: 'angle' },
});
console.log(`[v4-render] ${composition.id} ${composition.width}x${composition.height}@${composition.fps}fps ${composition.durationInFrames}f`);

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
  concurrency: 4,
  chromiumOptions: { gl: 'angle' },
  overwrite: true,
  onProgress: ({ progress, renderedFrames }) => {
    const pct = Math.floor(progress * 100);
    if (pct >= lastPct + 10 || renderedFrames === composition.durationInFrames) {
      lastPct = pct;
      console.log(`  [v4] ${pct}% (${renderedFrames}/${composition.durationInFrames}) elapsed=${((Date.now() - t0) / 1000).toFixed(1)}s`);
    }
  },
});
console.log(`[v4-render] DONE in ${((Date.now() - t0) / 1000).toFixed(1)}s -> ${outVideo}`);
