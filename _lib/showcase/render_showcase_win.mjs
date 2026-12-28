import { selectComposition, renderMedia, renderStill } from '@remotion/renderer';
import path from 'path';
import fs from 'fs';

const WORK = process.cwd();
const serveUrl = path.join(WORK, 'dist_showcase');
const outVideo = path.join(WORK, 'style_metaphor_reel_video_only.mp4');
const outAtlas = path.join(WORK, 'style_atlas_v2_remotion.jpg');

const browserCandidates = [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
];
const browserExecutable = browserCandidates.find((p) => fs.existsSync(p));
if (!browserExecutable) {
  throw new Error('No local Chrome/Edge executable found!');
}

console.log('[showcase-win] Browser:', browserExecutable);

// 1) Render crisp 1920x1080 8-skin Remotion atlas still
const atlasComp = await selectComposition({
  serveUrl,
  id: 'StyleAtlas8',
  browserExecutable,
  chromiumOptions: { gl: 'angle' },
});
await renderStill({
  composition: atlasComp,
  serveUrl,
  output: outAtlas,
  imageFormat: 'jpeg',
  jpegQuality: 93,
  browserExecutable,
  chromiumOptions: { gl: 'angle' },
  overwrite: true,
});
console.log('[showcase-win] Rendered StyleAtlas8 ->', outAtlas);

// 2) Render full 1080x1920 @ 30fps 21.0s animated showcase reel
const reelComp = await selectComposition({
  serveUrl,
  id: 'StyleMetaphorReel',
  browserExecutable,
  chromiumOptions: { gl: 'angle' },
});
console.log(
  `[showcase-win] ${reelComp.id}: ${reelComp.width}x${reelComp.height}@${reelComp.fps}fps, ${reelComp.durationInFrames} frames`
);

const t0 = Date.now();
let lastPct = -1;
await renderMedia({
  composition: reelComp,
  serveUrl,
  codec: 'h264',
  crf: 17,
  pixelFormat: 'yuv420p',
  imageFormat: 'jpeg',
  jpegQuality: 91,
  outputLocation: outVideo,
  browserExecutable,
  concurrency: 6,
  chromiumOptions: { gl: 'angle' },
  overwrite: true,
  onProgress: ({ progress, renderedFrames }) => {
    const pct = Math.floor(progress * 100);
    if (pct >= lastPct + 10 || renderedFrames === reelComp.durationInFrames) {
      lastPct = pct;
      console.log(`  [render] ${pct}% (${renderedFrames}/${reelComp.durationInFrames}) ${((Date.now() - t0) / 1000).toFixed(1)}s`);
    }
  },
});
console.log(`[showcase-win] DONE in ${((Date.now() - t0) / 1000).toFixed(1)}s -> ${outVideo}`);
