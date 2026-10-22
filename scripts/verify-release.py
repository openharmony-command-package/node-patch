#!/usr/bin/env python3
"""Require matching source, archives and full-system reports for all targets."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import tarfile

import manage


def report(filename):
    path = manage.ROOT / 'docs/test-results' / filename
    value = json.loads(path.read_text())
    if value.get('status') != 'passed':
        raise SystemExit('validation did not pass: ' + str(path))
    if value.get('patch_sha256') != manage.digest(manage.PATCH):
        raise SystemExit('report belongs to another patch: ' + str(path))
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--default-run', default='full-r1')
    p.add_argument('--native-run', default='native-r1')
    a = p.parse_args()
    manage.check_patch()
    reproduction = report('source-reproduction.json')
    if reproduction['upstream_commit'] != manage.LOCK['node']['commit']:
        raise SystemExit('source reproduction used another upstream version')
    results = []
    for arch, target in manage.TARGETS.items():
        name = f'node-v{manage.LOCK["node"]["version"]}-{target["name"]}'
        metadata = json.loads((manage.ROOT / 'dist' / (name + '.json')).read_text())
        archive = manage.ROOT / 'dist' / metadata['archive']
        if manage.digest(archive) != metadata['archive_sha256']:
            raise SystemExit('archive checksum mismatch: ' + str(archive))
        with tarfile.open(archive, 'r:gz') as f:
            member = f.getmember(name + '/BUILD-INFO.json')
            embedded = json.load(f.extractfile(member))
            node = f.extractfile(name + '/bin/node')
            import hashlib
            node_hash = hashlib.file_digest(node, 'sha256').hexdigest()
        if embedded['patch_sha256'] != manage.digest(manage.PATCH):
            raise SystemExit('archive contains another patch')
        if node_hash != metadata['node_sha256'] or node_hash != embedded['node_sha256']:
            raise SystemExit('archive Node binary identity mismatch')
        source = report(f'addons-build-{arch}.json')
        if source['fixtures'] != 109:
            raise SystemExit('incomplete native fixture build: ' + arch)
        smoke = report(f'smoke-{arch}.json')
        if smoke['archive_sha256'] != metadata['archive_sha256']:
            raise SystemExit('rerun smoke against the final packaged archive: ' + arch)
        default = report(f'upstream-{arch}-{a.default_run}.json')
        native = report(f'upstream-{arch}-{a.native_run}.json')
        for value in [smoke, default, native]:
            if value['node_sha256'] != node_hash:
                raise SystemExit('tests exercised another runtime binary: ' + arch)
        for value in [default, native]:
            if value['registered'] < 1 or value['registered'] != value['completed']:
                raise SystemExit('incomplete upstream test execution: ' + arch)
            if value['unexpected_failures'] or value['exit_code'] != 0:
                raise SystemExit('upstream suite failed: ' + arch)
        prefix = manage.ROOT / '.work/products' / name
        manage.inspect(prefix, arch)
        results.append({
            'arch': arch, 'archive': archive.name,
            'archive_sha256': metadata['archive_sha256'],
            'node_sha256': node_hash, 'runtime_smoke_checks': len(smoke['runtime']['checks']),
            'npm': smoke['npm'], 'npx': smoke['npx'],
            'native_fixtures_built': source['fixtures'],
            'upstream_default': {key: default[key] for key in ['registered', 'passed', 'skipped', 'upstream_flaky_failures']},
            'upstream_native': {key: native[key] for key in ['registered', 'passed', 'skipped', 'upstream_flaky_failures']},
            'qemu_profile': smoke['qemu']['profile'],
        })
    summary = {'status': 'passed', 'node': manage.LOCK['node'],
               'patch_sha256': manage.digest(manage.PATCH), 'targets': results,
               'verified_at': datetime.now(timezone.utc).isoformat(),
               'scope': 'full-system OHOS QEMU; physical devices and application sandboxes not certified'}
    path = manage.ROOT / 'docs/test-results/summary.json'
    manage.write_json(path, summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
