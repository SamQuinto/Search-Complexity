"""Reuse a build only when its input, code and output files still match."""

import hashlib
import json
import sys
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory


def signature(paths):
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def cached_build(destination, inputs, outputs, build, *, force=False, packages=(), processed=()):
    destination = Path(destination)
    inputs = sorted(set(map(Path, inputs)))
    # Include paths relative to the repository so the receipt survives cloning.
    root = Path(__file__).resolve().parents[1]
    key = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
           for path in inputs}
    key['software'] = {'python': sys.version.split()[0], **{name: version(name) for name in packages}}
    key['cache_code'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    receipt = destination / 'build.json'
    targets = [(root / 'data/processed' if name in processed else destination) / name
               for name in outputs]
    if not force and receipt.is_file() and all(path.is_file() for path in targets):
        if json.loads(receipt.read_text(encoding='utf-8')) == {'inputs': key, 'outputs': signature(targets)}:
            return destination

    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as folder:
        working = Path(folder)
        build(working)
        paths = [working / name for name in outputs]
        state = {'inputs': key, 'outputs': signature(paths)}
        (working / 'build.json').write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
        for path, target in zip(paths, targets):
            target.parent.mkdir(parents=True, exist_ok=True)
            path.replace(target)
        (working / 'build.json').replace(receipt)
    return destination
