// 快速体检：打包一次，按给定秒数渲染若干静帧（缩到 0.33 倍）
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import path from 'path';
const secs = process.argv.slice(3).map(Number), out = process.argv[2];
const serveUrl = await bundle({entryPoint: path.resolve('src/index.ts')});
const comp = await selectComposition({serveUrl, id: 'Entropy'});
for (const s of secs) {
  await renderStill({serveUrl, composition: comp, frame: Math.round(s * 30), output: `${out}/s_${s}.png`, scale: 0.33});
  console.log('ok', s);
}
