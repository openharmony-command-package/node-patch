#!/usr/bin/env python3
"""Require matching source, archives and full-system reports for all targets."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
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
    if 'log_sha256' in value:
        verify_log(path, value)
    return value


def verify_log(path, value):
    index = json.loads((manage.ROOT / 'docs/test-results/LOGS.json').read_text())
    entry = next((item for item in index if item['report'] == path.name), None)
    if not entry or entry['log_sha256'] != value['log_sha256']:
        raise SystemExit('missing archived test log: ' + path.name)
    archive = path.parent / entry['log']
    if manage.digest(archive) != entry['gzip_sha256']:
        raise SystemExit('archived test log checksum mismatch: ' + str(archive))
    with gzip.open(archive, 'rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != value['log_sha256']:
            raise SystemExit('archived test log was edited: ' + str(archive))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--default-run', default='validated-default')
    p.add_argument('--architecture-run', default='architecture-r1')
    p.add_argument('--native-run', default='native-r1')
    p.add_argument('--tty-run', default='tty-r1')
    a = p.parse_args()
    manage.check_patch()
    reproduction = report('source-reproduction.json')
    if reproduction['upstream_commit'] != manage.LOCK['node']['commit']:
        raise SystemExit('source reproduction used another upstream version')
    arm_abi_sha = manage.digest(manage.ARM_ABI_PATCH) if manage.ARM_ABI_PATCH else None
    for key, expected in [('npm_patch_sha256', manage.digest(manage.NPM_PATCH)),
                          ('arm_abi_patch_sha256', arm_abi_sha),
                          ('test_patch_sha256', manage.digest(manage.TEST_PATCH)),
                          ('tty_test_patch_sha256', manage.digest(manage.TTY_TEST_PATCH))]:
        if reproduction.get(key) != expected:
            raise SystemExit('source reproduction used another overlay: ' + key)
    expected_corepack = manage.LOCK['node'].get('corepack_version')
    expected_npm = manage.LOCK['node'].get('npm_version')
    results = []
    for arch, target in manage.TARGETS.items():
        name = f'node-v{manage.LOCK["node"]["version"]}-{target["name"]}'
        metadata = json.loads((manage.DIST / (name + '.json')).read_text())
        archive = manage.DIST / metadata['archive']
        if manage.digest(archive) != metadata['archive_sha256']:
            raise SystemExit('archive checksum mismatch: ' + str(archive))
        with tarfile.open(archive, 'r:gz') as f:
            member = f.getmember(name + '/BUILD-INFO.json')
            embedded = json.load(f.extractfile(member))
            node = f.extractfile(name + '/bin/node')
            node_hash = hashlib.file_digest(node, 'sha256').hexdigest()
        if embedded['patch_sha256'] != manage.digest(manage.PATCH):
            raise SystemExit('archive contains another patch')
        if embedded.get('npm_patch_sha256') != manage.digest(manage.NPM_PATCH):
            raise SystemExit('archive contains another npm patch')
        if embedded.get('arm_abi_patch_sha256') != manage.arm_abi_hash(arch):
            raise SystemExit('archive contains another ARM ABI patch')
        if embedded.get('test_patch_sha256') != manage.digest(manage.TEST_PATCH):
            raise SystemExit('archive contains another test patch')
        if embedded.get('tty_test_patch_sha256') != manage.digest(manage.TTY_TEST_PATCH):
            raise SystemExit('archive contains another TTY test patch')
        if node_hash != metadata['node_sha256'] or node_hash != embedded['node_sha256']:
            raise SystemExit('archive Node binary identity mismatch')
        source = report(f'addons-build-{arch}.json')
        if source['fixtures'] != 109:
            raise SystemExit('incomplete native fixture build: ' + arch)
        smoke = report(f'smoke-{arch}.json')
        if smoke['archive_sha256'] != metadata['archive_sha256']:
            raise SystemExit('rerun smoke against the final packaged archive: ' + arch)
        if smoke.get('runtime_smoke_sha256') != manage.digest(manage.ROOT / 'tests/runtime-smoke.js'):
            raise SystemExit('rerun the current runtime smoke checks: ' + arch)
        if expected_npm and smoke.get('npm') != expected_npm:
            raise SystemExit('npm integration version mismatch: ' + arch)
        if expected_corepack:
            if smoke.get('corepack_smoke_sha256') != manage.digest(manage.ROOT / 'tests/corepack-smoke.js'):
                raise SystemExit('rerun the current Corepack integration checks: ' + arch)
            if smoke.get('corepack', {}).get('status') != 'passed':
                raise SystemExit('Corepack integration checks did not pass: ' + arch)
        run_id = a.default_run if arch == 'arm64' else a.architecture_run
        default = report(f'upstream-{arch}-{run_id}.json')
        native = report(f'upstream-{arch}-{a.native_run}.json')
        tty = report(f'upstream-{arch}-{a.tty_run}.json')
        if arch == 'arm64':
            if default['selection'] != ['upstream-default'] or default['registered'] < 5000:
                raise SystemExit('ARM64 requires the complete upstream default suite')
        else:
            selected = [line.strip() for line in (manage.ROOT / 'tests/architecture-tests.txt').read_text().splitlines()
                        if line.strip() and not line.lstrip().startswith('#')]
            if default['selection'] != selected or default.get('selection_file_sha256') != manage.digest(manage.ROOT / 'tests/architecture-tests.txt'):
                raise SystemExit('architecture regression selection mismatch: ' + arch)
        if native['selection'] != ['addons', 'js-native-api', 'node-api', 'sqlite']:
            raise SystemExit('incomplete native suite selection: ' + arch)
        if tty['selection'] != ['pseudo-tty'] or not tty.get('tty_helper_verified'):
            raise SystemExit('incomplete or mismatched TTY verification: ' + arch)
        if tty.get('tty_test_patch_sha256') != manage.digest(manage.TTY_TEST_PATCH):
            raise SystemExit('TTY suite used another test helper patch: ' + arch)
        for value in [smoke, default, native, tty]:
            if value['node_sha256'] != node_hash:
                raise SystemExit('tests exercised another runtime binary: ' + arch)
            if value.get('npm_patch_sha256') != manage.digest(manage.NPM_PATCH):
                raise SystemExit('tests exercised another npm patch: ' + arch)
            if value.get('arm_abi_patch_sha256') != manage.arm_abi_hash(arch):
                raise SystemExit('tests exercised another ARM ABI patch: ' + arch)
        for value in [default, native, tty]:
            if value['registered'] < 1 or value['registered'] != value['completed']:
                raise SystemExit('incomplete upstream test execution: ' + arch)
            if value['unexpected_failures'] or value['exit_code'] != 0:
                raise SystemExit('upstream suite failed: ' + arch)
            if value.get('test_patch_sha256') != manage.digest(manage.TEST_PATCH):
                raise SystemExit('upstream suite used another test adaptation: ' + arch)
            for evidence in value.get('evidence', []):
                path = manage.ROOT / 'docs/test-results' / evidence['report']
                if manage.digest(path) != evidence['report_sha256']:
                    raise SystemExit('baseline/recheck evidence changed: ' + str(path))
                raw = json.loads(path.read_text())
                verify_log(path, raw)
        prefix = manage.WORK / 'products' / name
        manage.inspect(prefix, arch)
        results.append({
            'arch': arch, 'archive': archive.name,
            'archive_sha256': metadata['archive_sha256'],
            'node_sha256': node_hash, 'runtime_smoke_checks': len(smoke['runtime']['checks']),
            'npm': smoke['npm'], 'npx': smoke['npx'],
            'corepack': smoke.get('corepack'),
            'native_fixtures_built': source['fixtures'],
            'upstream_regression': {key: default[key] for key in ['registered', 'passed', 'skipped', 'upstream_flaky_failures']},
            'regression_scope': 'complete default suite' if arch == 'arm64' else 'pinned architecture regression selection',
            'regression_validation_mode': default.get('validation_mode', 'single complete run'),
            'initial_regression_failures': default.get('initial_unexpected_failures', []),
            'upstream_native': {key: native[key] for key in ['registered', 'passed', 'skipped', 'upstream_flaky_failures']},
            'upstream_tty': {key: tty[key] for key in ['registered', 'passed', 'skipped', 'upstream_flaky_failures']},
            'qemu_profile': smoke['qemu']['profile'],
        })
    summary = {'status': 'passed', 'node': manage.LOCK['node'],
               'patch_sha256': manage.digest(manage.PATCH), 'targets': results,
               'npm_patch_sha256': manage.digest(manage.NPM_PATCH),
               'arm_abi_patch_sha256': arm_abi_sha,
               'test_patch_sha256': manage.digest(manage.TEST_PATCH),
               'tty_test_patch_sha256': manage.digest(manage.TTY_TEST_PATCH),
               'verified_at': datetime.now(timezone.utc).isoformat(),
               'scope': 'full-system OHOS QEMU; physical devices and application sandboxes not certified'}
    path = manage.ROOT / 'docs/test-results/summary.json'
    manage.write_json(path, summary)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
