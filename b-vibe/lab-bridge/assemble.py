"""Compose the existing sources in memory. No generated JS or HTML files."""
from pathlib import Path


def source():
    def read(path):
        return Path(path).read_text(encoding='utf8')
    street = read('../lab-1221/draw.js').split('// Instant portrait.')[0]
    return '\n'.join([read('../../_lib/canvas_stage.js'), read('score.js'), read('frost.js'),
                      read('pixel.js'), read('street.js').replace('/*STREET_SOURCE*/', street),
                      read('draw.js')])
