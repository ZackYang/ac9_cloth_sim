# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the linux-x64 extension ZIP (wheels bundled).

    python3 ac9_cloth_sim/tools/build_linux.py [--blender blender] [--out dist] [--wheels DIR]

The tracked blender_manifest.toml stays as upstream has it (windows-x64, checked by upstream's release tools); only the
staged copy is rewritten for Linux. Missing wheels are downloaded from PyPI; every wheel is checked against its sha256.
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
WINDOWS_WHEEL = 'warp_lang-1.17.0-py3-none-win_amd64.whl'
LINUX_WHEEL = 'warp_lang-1.17.0-py3-none-manylinux_2_28_x86_64.whl'
# file name -> (sha256 as published by PyPI, download URL)
WHEELS = {
    'newton-1.6.0-py3-none-any.whl': (
        '5eedebe17d7261ca39e8f97c2f2f20e22e7264d0aed01782f3cb1dd60180b872',
        'https://files.pythonhosted.org/packages/7b/d0/'
        '1955c2623762fd1d9f3bc0bb9866b6c0669e1e277202bdc16772520d7da1/newton-1.6.0-py3-none-any.whl'),
    LINUX_WHEEL: (
        '47cd93636828dd16e55eeb4e77a0e3547b5fb0f383000a3d228629df68f28fd8',
        'https://files.pythonhosted.org/packages/a6/a1/'
        'e11aa6898e8bbb6910e89fe31a3338fb2566f038912010875c072e6dafd1/' + LINUX_WHEEL),
}


def linux_manifest(text):
    replacements = (('platforms = ["windows-x64"]', 'platforms = ["linux-x64"]'), (WINDOWS_WHEEL, LINUX_WHEEL))
    for old, new in replacements:
        if text.count(old) != 1:
            raise SystemExit(f'blender_manifest.toml changed upstream: expected exactly one {old!r}')
        text = text.replace(old, new)
    return text


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            value.update(block)
    return value.hexdigest()


def fetch_wheels(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, (sha256, url) in WHEELS.items():
        path = folder / name
        if not path.is_file():
            print('downloading', name, flush=True)
            partial = path.with_suffix('.part')
            urllib.request.urlretrieve(url, partial)
            partial.replace(path)
        if digest(path) != sha256:
            raise SystemExit(f'{path}: sha256 mismatch (delete it and run again)')


def write_build_info(stage, version):
    """So that a run log names the build (core/build_id.py reads this file)."""
    git = subprocess.run(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], capture_output=True, text=True)
    if git.returncode == 0:
        (stage / 'BUILD_INFO.txt').write_text(f'AC9 Cloth Sim {version}\ncommit {git.stdout.strip()}\n', encoding='utf8')


def copy_source(stage):
    """File by file, without wheels and bytecode caches."""
    for path in SOURCE.rglob('*'):
        relative = path.relative_to(SOURCE)
        if relative.parts[0] == 'wheels' or '__pycache__' in relative.parts or not path.is_file():
            continue
        (stage / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, stage / relative)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--blender', default='blender')
    parser.add_argument('--out', default=str(SOURCE.parent / 'dist'))
    parser.add_argument('--wheels', default=str(SOURCE / 'wheels'), help='wheel cache folder')
    args = parser.parse_args()
    cache = Path(args.wheels).resolve()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fetch_wheels(cache)
    with tempfile.TemporaryDirectory(prefix='ac9_linux_build_') as temp:
        stage = Path(temp) / 'ac9_cloth_sim'
        copy_source(stage)
        (stage / 'wheels').mkdir()
        for name in WHEELS:
            shutil.copy2(cache / name, stage / 'wheels' / name)
        manifest = stage / 'blender_manifest.toml'
        manifest.write_text(linux_manifest(manifest.read_text(encoding='utf8')), encoding='utf8')
        version = next(line.split('"')[1] for line in manifest.read_text(encoding='utf8').splitlines()
                       if line.startswith('version = '))
        write_build_info(stage, version)
        archive = out / f'ac9_cloth_sim-{version}-linux-x64.zip'
        subprocess.run([args.blender, '--command', 'extension', 'build', '--source-dir', str(stage),
                        '--output-filepath', str(archive)], check=True)
    print('built', archive)
    return 0


if __name__ == '__main__':
    sys.exit(main())
