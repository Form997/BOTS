"""Explicitly download the pinned local speech model and verify every file."""
from pathlib import Path
import argparse
import hashlib
import json

MANIFEST = Path(__file__).with_name('voice-manifest.json')


def verify_model(directory):
    directory=Path(directory)
    spec=json.loads(MANIFEST.read_text(encoding='utf-8'))
    for name, expect in spec['files'].items():
        path=directory/name
        if not path.is_file() or path.stat().st_size!=expect['bytes']:
            raise ValueError('Missing or wrong-size model file: '+name)
        h=hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
        if h.hexdigest()!=expect['sha256']:
            raise ValueError('Model checksum mismatch: '+name)
    return spec


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory')
    p.add_argument('--check',action='store_true')
    args=p.parse_args()
    path=Path(args.directory).expanduser().resolve()
    if not args.check:
        from huggingface_hub import hf_hub_download
        spec=json.loads(MANIFEST.read_text(encoding='utf-8'))
        for name in spec['files']:
            hf_hub_download(repo_id='DongLao/DongLao-TTS-v1-onnx',filename=name,
                            revision=spec['revision'],local_dir=path,token=False)
    verify_model(path)
    print('Pinned Sun voice model verified: '+str(path))

if __name__=='__main__':
    main()
