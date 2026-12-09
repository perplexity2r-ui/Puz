#!/usr/bin/env python3
"""Build the portable game folder and ZIP without shipping editor/source assets."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ZIP_PATH = ROOT / 'Puzir-Game.zip'

# Keep this list aligned with the runtime imports and data loads in the game.
INCLUDED_FILES = [
    'index.html',
    'game.js',
    'three.js',
    'styles.css',
    'Start-Windows.bat',
    'start.py',
    'README.txt',
    'utils/BufferGeometryUtils.js',
    'assets/GLTFLoader.js',
    'assets/TransformControls.js',
    'assets/bounce-bubbles.js',
    'assets/lighting.js',
    'assets/map-editor.js',
    'assets/mesh-bvh.js',
    'assets/multiplayer.js',
    'assets/player-avatar.js',
    'assets/shiota-animations.json',
    'assets/shiota-part-0.bin',
    'assets/shiota-part-1.bin',
    'assets/shiota-part-2.bin',
    'assets/shiota-part-3.bin',
    'assets/city-interiors.bin.gz',
    'assets/city-roofs.json',
    'assets/flooded-city.bin.gz',
    'assets/intro-city.jpg',
    'assets/Shiota-preview.glb',
    'assets/Shiota.glb',
    'assets/sky-blocks.json.gz',
    'assets/watercolor-grain.png',
    'assets/three-addons/LICENSE',
    'assets/three-addons/SkeletonUtils.js',
]


def main():
    missing = [name for name in INCLUDED_FILES if not (ROOT / name).is_file()]
    if missing:
        raise SystemExit('Missing package files: ' + ', '.join(missing))
    with ZipFile(ZIP_PATH, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr('Puzir/', '')
        for directory in ('Puzir/assets/', 'Puzir/assets/three-addons/', 'Puzir/utils/'):
            archive.writestr(directory, '')
        for name in INCLUDED_FILES:
            archive.write(ROOT / name, 'Puzir/' + name)
    print(f'Created {ZIP_PATH.name}: {ZIP_PATH.stat().st_size:,} bytes, {len(INCLUDED_FILES)} files')


if __name__ == '__main__':
    main()
