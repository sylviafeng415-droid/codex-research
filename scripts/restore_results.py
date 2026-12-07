"""Restore historical result archives without replacing changed local files."""
import argparse
import io
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

ROOT = Path(__file__).resolve().parents[1]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def restore(entry, destination, verify_only=False):
    archive = ROOT / entry['archive']
    if entry.get('parts'):
        pieces = []
        for part in entry['parts']:
            data = (ROOT / part['path']).read_bytes()
            if len(data) != part['bytes'] or sha(data) != part['sha256']:
                raise ValueError(f"Part checksum mismatch: {part['path']}")
            pieces.append(data)
        payload = b''.join(pieces)
    else:
        payload = archive.read_bytes()
    if sha(payload) != entry['sha256']:
        raise ValueError(f'Archive checksum mismatch: {archive}')
    prefix = entry['prefix'] + '/'
    count = 0
    with tarfile.open(fileobj=io.BytesIO(payload), mode='r:xz') as tf:
        first = tf.next()
        if first is None or first.name != prefix + '_archive_manifest.json' or not first.isfile():
            raise ValueError('Invalid archive manifest')
        manifest = json.load(tf.extractfile(first))
        expected = manifest['files']
        if manifest['prefix'] != entry['prefix']:
            raise ValueError('Unexpected archive prefix')
        seen = set()
        for member in tf:
            if member.name == first.name:
                continue
            path = PurePosixPath(member.name)
            if not member.isfile() or path.is_absolute() or '..' in path.parts or not member.name.startswith(prefix):
                raise ValueError(f'Unsafe member: {member.name}')
            relative = member.name[len(prefix):]
            if relative not in expected or relative in seen:
                raise ValueError(f'Unexpected/duplicate member: {relative}')
            seen.add(relative)
            payload = tf.extractfile(member).read()
            record = expected[relative]
            if len(payload) != record['bytes'] or sha(payload) != record['sha256']:
                raise ValueError(f'Member checksum mismatch: {relative}')
            if not verify_only:
                target = destination.joinpath(*path.parts)
                if not target.resolve().is_relative_to(destination.resolve()):
                    raise ValueError(f'Unsafe destination: {target}')
                if target.exists():
                    if not target.is_file() or sha(target.read_bytes()) != record['sha256']:
                        raise FileExistsError(f'Changed local file; restore to another --destination: {target}')
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(payload)
            count += 1
        if seen != set(expected) or count != entry['files']:
            raise ValueError('Incomplete archive')
    print(f"{'VERIFIED' if verify_only else 'RESTORED'} {entry['category']}/{entry['experiment']}: {count} files")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--list', action='store_true')
    group.add_argument('--all', action='store_true')
    group.add_argument('--experiment', help='Experiment name or category/experiment')
    parser.add_argument('--destination', type=Path, default=ROOT)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    entries = json.loads((ROOT / 'archives/manifest.json').read_text())['entries']
    if args.list:
        for entry in entries:
            print(f"{entry['category']}/{entry['experiment']}\t{entry['files']} files\t{entry['bytes']/1e6:.2f} MB")
        return
    selected = entries if args.all else [e for e in entries if args.experiment in (e['experiment'], e['category']+'/'+e['experiment'])]
    if not selected:
        parser.error('Unknown experiment; use --list')
    for entry in selected:
        restore(entry, args.destination, args.verify_only)

if __name__ == '__main__':
    main()

