import { Config } from '@remotion/cli/config';
import fs from 'fs';

Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);
Config.setChromiumOpenGlRenderer('angle');

const linuxCandidates = [
  '/home/runner/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome',
  '/home/runner/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell',
];
for (const c of linuxCandidates) {
  if (fs.existsSync(c)) {
    Config.setBrowserExecutable(c);
    break;
  }
}
