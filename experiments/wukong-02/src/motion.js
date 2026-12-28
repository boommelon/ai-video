// Emit the same geometry trace as render.py, without WebGL or image encoding.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const stage = vm.createContext({beats: JSON.parse(fs.readFileSync(path.join(__dirname,'beats.json'),'utf8'))});
stage.window = stage;
for (const name of ['three.min.js', 'fighter.js', 'buddha.js', 'world.js', 'exchange.js', 'shot.js']) {
  const filename = path.join(__dirname, name);
  vm.runInContext(fs.readFileSync(filename, 'utf8'), stage, {filename});
}
stage.initStage(1080, 1920, {blocking: process.argv.includes('--blocking')});
const inspect = process.argv.includes("--sightlines")
const trace = Array.from({length: stage.beats.frames}, (_, f) => {
  const row = stage.stageFrame(f)
  if (inspect) row.occluded = stage.sightlines()
  return row
})
if (process.argv.includes('--contacts')) {
  const {contacts, gap} = require('../../../_lib/contact_track');
  const report = contacts(trace, row => gap(row.tip, row.palm), 1e-4);
  process.stdout.write(JSON.stringify(report));
} else process.stdout.write(JSON.stringify(trace));
