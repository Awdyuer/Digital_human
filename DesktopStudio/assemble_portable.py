"""Build an isolated ServerV20 from an existing 1.9 or 2.0 runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
PATCH = ROOT / 'server' / 'fit20'
DEST = ROOT / 'ServerV20-build'


def verify(path, expected):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError(f'文件与口型版本不匹配，请检查 Git LFS 或运行包：{path}')


def assemble(template):
    if DEST.exists():
        raise FileExistsError(DEST)
    assets = template / 'assets'
    for name in ('hands03.npy', 'examples/shoe.png', 'assets/feathertalk_192.onnx',
                 'assets/feather_hubert.onnx', 'assets/lip_detail.onnx'):
        if not (template / name).is_file():
            raise FileNotFoundError(template / name)
    weights = json.loads((PATCH / 'weights.json').read_bytes())
    for name, expected in weights.items():
        verify(PATCH / name, expected)
    tracks = json.loads((PATCH / 'meshes.json').read_bytes())
    for action in (*range(6), *range(7, 19)):
        record = tracks[str(action)]
        _, video, face = record['source'].split(':')
        verify(assets / f'action{action}.bin', video)
        verify(assets / f'face{action}.npy', face)
        verify(PATCH / f'mesh{action}.npy', record['hash'])

    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        out = Path(temp) / 'ServerV20'
        for folder in ('assets', 'examples'):
            shutil.copytree(template / folder, out / folder)
        shutil.copy2(template / 'hands03.npy', out)
        for item in [*weights, 'meshes.json', *(f'mesh{k}.npy' for k in tracks)]:
            shutil.copy2(PATCH / item, out / 'assets')
        for module in ('engine', 'speech', 'compose', 'contact', 'accelerate', 'writing', 'cloud'):
            shutil.copy2(ROOT / f'{module}.py', out)
        for src in (ROOT / 'server').iterdir():
            if not src.is_file() or src.name.startswith(('build_', 'test_', 'prepare.')):
                continue
            if src.suffix in ('.py', '.html', '.js', '.css', '.yaml', '.md', '.txt', '.cmd') or src.name in ('Dockerfile', '.dockerignore'):
                shutil.copy2(src, out)
        (out / 'data').mkdir()
        out.rename(DEST)
    print(DEST)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('template', type=Path, nargs='?', default=ROOT / 'ServerV20')
    assemble(parser.parse_args().template)
