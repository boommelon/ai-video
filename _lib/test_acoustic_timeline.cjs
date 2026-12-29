// Compile both frame resolvers using the same esbuild dependency as the renderer.
const { strict: assert } = require("node:assert");
const { buildSync } = require("esbuild");
const path = require("node:path");
const { outputFiles } = buildSync({
  entryPoints: [path.join(__dirname, "src/DirectorDsl.ts")],
  platform: "node", bundle: true, write: false,
});
const entry = { exports: {} };
new Function("module", "exports", outputFiles[0].text)(entry, entry.exports);
for (const resolve of [entry.exports.resolveDirectorFrame, entry.exports.resolveStageFrame]) {
  for (const fps of [24, 25, 30, 60]) {
    const f = fps + 7;
    const edge = f / fps;
    const timeline = {
      fps, durationSec: 2,
      segments: [{ t: 0, nStart: 0, nHold: 0, nEnd: 1, holdFrac: .5 }],
      beats: [{ t: edge, kind: "accent" }],
      cues: [{ id: "first", t0: 0, t1: edge }, { id: "next", t0: edge, t1: 2 }],
    };
    assert.equal(resolve(timeline, (f - 1) / fps).cue.id, "first");
    const at = resolve(timeline, edge);
    assert.equal(at.cue.id, "next");
    assert.equal(at.timeInCue, 0);
    assert.equal(resolve(timeline, 2).cue, null);
  }
}
console.log("Both resolvers switch captions at the first frame of the next cue.");
