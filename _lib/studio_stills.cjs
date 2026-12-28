// Batch proofing only. Resolve the same dependencies and public assets as the episode.
const fs = require('node:fs');
const path = require('node:path');
const {createRequire} = require('node:module');

async function main() {
  const spec = JSON.parse(fs.readFileSync(0, 'utf8'));
  const local = createRequire(path.resolve('package.json'));
  const {bundle} = local('@remotion/bundler');
  const {openBrowser, selectComposition, renderStill} = local('@remotion/renderer');
  const serveUrl = await bundle({
    entryPoint: path.resolve(spec.entry), outDir: spec.bundle,
    rootDir: process.cwd(), enableCaching: false,
    webpackOverride: config => ({...config, devtool: false}),
  });
  const chromiumOptions = {gl: 'swangle'};
  const browserExecutable = spec.browser;
  const puppeteerInstance = await openBrowser('chrome', {chromiumOptions, browserExecutable});
  try {
    const common = {serveUrl, browserExecutable, chromiumOptions, puppeteerInstance};
    const composition = await selectComposition({...common, id: spec.composition});
    if (spec.fps !== composition.fps || (spec.total && composition.durationInFrames !== spec.total))
      throw new Error('Composition clock disagrees with the timeline');
    if (!spec.total) {
      const n = composition.durationInFrames;
      const count = Math.min(8, n);
      spec.stills = Array.from({length: count}, (_, i) => {
        const frame = Math.round(i*(n-1)/Math.max(1, count-1));
        return {frame, output: path.join(spec.folder, `qa_${String(i).padStart(2, '0')}_f${frame}.png`)};
      });
      fs.writeFileSync(spec.manifest, JSON.stringify(spec.stills));
    }
    for (const {frame, output} of spec.stills) {
      await renderStill({...common, composition, frame, output, imageFormat: 'png'});
    }
  } finally {
    await puppeteerInstance.close({silent: true});
  }
}

main().catch(err => {
  console.error(err);
  process.exitCode = 1;
});
