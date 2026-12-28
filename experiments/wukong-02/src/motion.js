// Emit the same geometry trace as render.py, without WebGL or image encoding.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const stage = vm.createContext({});
stage.window = stage;
for (const name of ['three.min.js', 'fighter.js', 'buddha.js', 'world.js', 'shot.js']) {
  const filename = path.join(__dirname, name);
  vm.runInContext(fs.readFileSync(filename, 'utf8'), stage, {filename});
}
stage.initStage(1080, 1920, {blocking: process.argv.includes('--blocking')});
const trace = Array.from({length: 192}, (_, f) => stage.stageFrame(f));
process.stdout.write(JSON.stringify(trace));
