import { selectComposition, renderStill } from '@remotion/renderer';
import path from 'path';
import fs from 'fs';

const serveUrl = path.join(process.cwd(), 'dist_showcase');
const outAtlas = path.join(process.cwd(), 'style_atlas_v2_remotion.jpg');
const be = [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
].find((p) => fs.existsSync(p));
if (!be) throw new Error('No Chrome/Edge found');
const c = await selectComposition({ serveUrl, id: 'StyleAtlas8', browserExecutable: be, chromiumOptions: { gl: 'angle' } });
await renderStill({ composition: c, serveUrl, output: outAtlas, imageFormat: 'jpeg', jpegQuality: 93, browserExecutable: be, chromiumOptions: { gl: 'angle' }, overwrite: true });
console.log('ATLAS_FIXED ->', outAtlas);
