import {Config} from '@remotion/cli/config';

// Headless Linux SwiftShader via ANGLE for reliable Three.js WebGL2 rendering
Config.setChromiumOpenGlRenderer('swangle');
Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);
