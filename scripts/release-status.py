#!/usr/bin/env python3
"""Inventory local archives and distinguish current candidates from old evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tarfile

import manage


def read_json(path):
    return json.loads(path.read_text())


def display_path(path):
    for root in (Path(os.path.abspath(manage.ROOT)), manage.ROOT.resolve()):
        for cand in (Path(os.path.abspath(path)), path.resolve()):
            try:
                return str(cand.relative_to(root))
            except ValueError:
                pass
    return str(path)


def patch_identity(arch):
    return {
        'patch_sha256': manage.digest(manage.PATCH),
        'npm_patch_sha256': manage.digest(manage.NPM_PATCH),
        'arm_abi_patch_sha256': manage.arm_abi_hash(arch),
        'test_patch_sha256': manage.digest(manage.TEST_PATCH),
        'tty_test_patch_sha256': manage.digest(manage.TTY_TEST_PATCH),
    }


def inspect_archive(directory, arch, summary):
    name = f'node-v{manage.LOCK["node"]["version"]}-{manage.TARGETS[arch]["name"]}'
    archive = directory / (name + '.tar.gz')
    metadata = directory / (name + '.json')
    row = {'arch': arch, 'archive': display_path(archive), 'present': archive.is_file(),
           'integrity': 'missing', 'matches_current_patch_set': False,
           'has_matching_runtime_evidence': False}
    if not archive.is_file():
        return row
    errors = []
    try:
        info = read_json(metadata)
        checksum = manage.digest(archive)
        row.update(archive_sha256=checksum, bytes=archive.stat().st_size,
                   patch_sha256=info['patch_sha256'])
        if info['archive'] != archive.name or info['archive_sha256'] != checksum:
            errors.append('archive metadata checksum/name mismatch')
        if info['archive_size'] != archive.stat().st_size:
            errors.append('archive size mismatch')
        sidecar = archive.with_name(archive.name + '.sha256').read_text().split()
        if sidecar != [checksum, archive.name]:
            errors.append('SHA256 sidecar mismatch')
        with tarfile.open(archive) as stream:
            embedded = json.load(stream.extractfile(name + '/BUILD-INFO.json'))
            binary = stream.extractfile(name + '/bin/node')
            header = binary.read(64)
            digest = hashlib.sha256(header)
            for data in iter(lambda: binary.read(1024 * 1024), b''):
                digest.update(data)
            node_hash = digest.hexdigest()
        row['node_sha256'] = node_hash
        if (header[:4] != b'\x7fELF' or header[5] != 1 or
                header[4] != (1 if arch == 'arm' else 2) or
                struct.unpack_from('<H', header, 16)[0] != 3 or
                struct.unpack_from('<H', header, 18)[0] != manage.MACHINES[arch]):
            errors.append('Node ELF architecture/type mismatch')
        if arch == 'arm' and struct.unpack_from('<I', header, 36)[0] & 0x400:
            errors.append('ARM binary uses hard-float PCS')
        if embedded['arch'] != arch or info['arch'] != arch:
            errors.append('architecture metadata mismatch')
        if info['node_sha256'] != node_hash or embedded['node_sha256'] != node_hash:
            errors.append('Node binary checksum mismatch')
        identity = patch_identity(arch)
        for key in identity:
            if embedded.get(key) != info.get(key):
                errors.append('embedded patch identity mismatch: ' + key)
        if embedded['node'] != info['node']:
            errors.append('embedded upstream identity mismatch')
        row['matches_current_patch_set'] = (
            not errors and embedded['node'] == manage.LOCK['node'] and
            all(embedded.get(key) == expected for key, expected in identity.items())
        )
        target = next((item for item in summary.get('targets', [])
                       if item.get('arch') == arch), {})
        smoke_path = manage.ROOT / 'docs/test-results' / f'smoke-{arch}.json'
        smoke = read_json(smoke_path) if smoke_path.is_file() else {}
        row['has_matching_runtime_evidence'] = (
            not errors and summary.get('status') == 'passed' and
            summary.get('patch_sha256') == embedded['patch_sha256'] and
            all(summary.get(key) == embedded.get(key) for key in
                ['npm_patch_sha256', 'test_patch_sha256', 'tty_test_patch_sha256']) and
            target.get('archive_sha256') == checksum and
            target.get('node_sha256') == node_hash and
            smoke.get('status') == 'passed' and
            smoke.get('archive_sha256') == checksum and
            smoke.get('node_sha256') == node_hash and
            all(smoke.get(key) == embedded.get(key) for key in
                ['patch_sha256', 'npm_patch_sha256', 'arm_abi_patch_sha256',
                 'test_patch_sha256'])
        )
        row['integrity'] = 'failed' if errors else 'passed'
        row['classification'] = (
            'invalid' if errors else
            'current-with-saved-runtime-evidence'
            if row['matches_current_patch_set'] and row['has_matching_runtime_evidence'] else
            'current-candidate' if row['matches_current_patch_set'] else
            'historical-with-saved-runtime-evidence'
            if row['has_matching_runtime_evidence'] else 'historical-unverified'
        )
    except (OSError, ValueError, KeyError, IndexError, EOFError, tarfile.TarError,
            struct.error, AttributeError) as error:
        errors.append(str(error))
        row['integrity'] = 'failed'
        row['classification'] = 'invalid'
    if errors:
        row['errors'] = errors
    return row


def inventory(distribution, candidates):
    manage.check_patch()
    root = manage.ROOT
    summary_path = root / 'docs/test-results/summary.json'
    summary = read_json(summary_path) if summary_path.is_file() else {}
    reproduction_path = root / 'docs/test-results/source-reproduction.json'
    reproduction = read_json(reproduction_path) if reproduction_path.is_file() else {}
    current = patch_identity('arm')
    reproduced = (
        reproduction.get('status') == 'passed' and
        reproduction.get('upstream_commit') == manage.LOCK['node']['commit'] and
        all(reproduction.get(key) == expected for key, expected in current.items())
    )
    distributions = [inspect_archive(distribution, arch, summary)
                     for arch in manage.TARGETS]
    candidate_rows = [inspect_archive(directory, arch, summary)
                      for directory in candidates for arch in manage.TARGETS]
    all_rows = distributions + candidate_rows
    current_arches = sorted({row['arch'] for row in all_rows
                             if row['matches_current_patch_set']})
    covered_arches = sorted({row['arch'] for row in all_rows
                             if row['matches_current_patch_set'] and
                             row['has_matching_runtime_evidence']})
    intact = all(row['integrity'] == 'passed' for row in all_rows if row['present'])
    prerequisites = (intact and reproduced and all(
        row['matches_current_patch_set'] and row['has_matching_runtime_evidence']
        for row in distributions))
    return {
        'schema_version': 1,
        'status': ('ready-for-strict-release-verification' if prerequisites else
                   'needs-build-and-runtime-validation'),
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'node': manage.LOCK['node'],
        'current_patch_set': current,
        'archive_integrity': 'passed' if intact else 'failed',
        'current_source_reproduced': reproduced,
        'source_reproduction_report': display_path(reproduction_path),
        'saved_runtime_summary': {
            'status': summary.get('status'),
            'patch_sha256': summary.get('patch_sha256'),
            'matches_current_patch': summary.get('patch_sha256') == current['patch_sha256'],
        },
        'distribution_archives': distributions,
        'candidate_archives': candidate_rows,
        'current_targets_with_archives': current_arches,
        'current_targets_without_archives': sorted(set(manage.TARGETS) - set(current_arches)),
        'current_targets_with_runtime_evidence': covered_arches,
        'strict_release_gate': 'python3 scripts/verify-release.py',
        'scope': 'Read-only archive inventory and saved-evidence comparison; does not run or replace the strict release gate.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=manage.DIST)
    parser.add_argument('--candidate-dist', type=Path, action='append',
                        help='additional candidate distribution directory; repeatable')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--require-current', action='store_true',
                        help='fail if current distribution archives or matching runtime evidence are missing')
    args = parser.parse_args()
    candidates = args.candidate_dist or []
    value = inventory(Path(os.path.abspath(args.dist)),
                      [Path(os.path.abspath(path)) for path in candidates])
    if args.output:
        manage.write_json(args.output, value)
        print(value['status'] + ': ' + str(args.output))
    else:
        print(json.dumps(value, indent=2, ensure_ascii=False))
    if value['archive_integrity'] != 'passed':
        return 1
    if args.require_current and value['status'] != 'ready-for-strict-release-verification':
        print('Current-patch distributions and full runtime evidence are required.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
