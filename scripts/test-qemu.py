#!/usr/bin/env python3
"""Deploy the packaged Node runtime and run real OHOS integration checks."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import time
from types import SimpleNamespace

import manage
import qemu

ROOT = manage.ROOT
GUEST = '/data/local/tmp/node-patch'


def connection(arch):
    a = SimpleNamespace(arch=manage.TARGETS[arch]['qemu_arch'],
                        work=(manage.WORK / 'qemu').resolve())
    state = qemu.load(a)
    qemu.hdc(a, 'tconn', f'127.0.0.1:{a.port}', target=False)
    return a, state


def source_for(a):
    if a.build_source:
        return a.build_source.resolve()
    return manage.WORK / 'builds' / a.arch / 'source'


def clean_test_environment(environment):
    # The host IDE can inject Node module paths and TERM=dumb. These are not
    # the guest test contract; terminal REPL tests require an ANSI terminal.
    allowed = {'PATH', 'HOME', 'TMPDIR', 'LANG', 'LC_ALL', 'LC_CTYPE', 'TZ',
               'NODE_TEST_DIR'}
    result = {key: value for key, value in environment.items()
              if key in allowed or key.startswith('OHOS_')}
    result['TERM'] = 'xterm-256color'
    return result


def provision(a):
    c, state = connection(a.arch)
    source = source_for(a)
    sdk = manage.sdk_root(a.sdk)
    name = f'node-v{manage.LOCK["node"]["version"]}-{manage.TARGETS[a.arch]["name"]}'
    prefix = manage.WORK / 'products' / name
    archive = manage.DIST / (name + '.tar.gz')
    manage.inspect(prefix, a.arch)
    if json.loads((prefix / 'BUILD-INFO.json').read_text()).get('npm_patch_sha256') != manage.digest(manage.NPM_PATCH):
        raise SystemExit('package the current npm portability patch before provisioning')
    if not archive.is_file():
        raise SystemExit('package the target before provisioning')
    work = manage.WORK / 'qemu-support' / a.arch
    work.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OHOS_NATIVE_SDK=str(sdk))
    wrapper = source / 'out/ohos-toolchain/ohos-clang-wrapper.sh'
    for helper in ['pseudo-tty', 'rlimit-exec', 'stty']:
        subprocess.run([str(wrapper), 'c', a.arch,
                        str(source / 'tools/ohos' / (helper + '.c')),
                        '-O2', '-o', str(work / helper)], env=env, check=True)
    subprocess.run([str(wrapper), 'c', a.arch, '-shared', '-fPIC', '-O2',
                    '-I' + str(source / 'src'), str(ROOT / 'tests/addon.c'),
                    '-o', str(work / 'ohos-napi-probe.node')], env=env, check=True)
    subprocess.run([str(wrapper), 'c++', a.arch, '-std=c++20', '-O2', '-fno-builtin-llround',
                    '-I' + str(source / 'deps/ohos-polyfill/include'),
                    '-include', 'ohos_cxx20_compat.h',
                    str(source / 'tools/ohos/cxx20-smoke.cc'),
                    '-o', str(work / 'cxx20-smoke')], env=env, check=True)
    symbols = subprocess.check_output([manage.llvm_tool('llvm-readelf'), '--dyn-syms',
                                       work / 'cxx20-smoke'], text=True)
    if not re.search(r'UND\s+llround(?:\s|$)', symbols):
        raise SystemExit('ABI probe must actually import llround rather than fold the call')
    payload = work / 'support.tar.gz'
    with tarfile.open(payload, 'w:gz') as f:
        f.add(ROOT / 'tests', arcname='port-tests',
              filter=lambda info: None if '__pycache__' in info.name else info)
        for helper in ['pseudo-tty', 'rlimit-exec', 'stty', 'ohos-napi-probe.node', 'cxx20-smoke']:
            f.add(work / helper, arcname='test-bin/' + helper)
        f.add(a.signer.resolve(), arcname='test-bin/binary-sign-tool')
    print(qemu.shell(c, f'mkdir -p {GUEST}/install {GUEST}/test-bin'), end='')
    print(qemu.hdc(c, 'file', 'send', archive, GUEST + '/runtime.tar.gz'), end='')
    print(qemu.hdc(c, 'file', 'send', payload, GUEST + '/support.tar.gz'), end='')
    print(qemu.shell(c, f'''
set -e
cd {GUEST}
tar -xzf runtime.tar.gz -C install
tar -xzf support.tar.gz
chmod 755 test-bin/*
prefix={GUEST}/install/{name}
export BINARY_SIGN_TOOL={GUEST}/test-bin/binary-sign-tool
sh "$prefix/sign-installed.sh" "$prefix"
for binary in test-bin/pseudo-tty test-bin/rlimit-exec test-bin/stty test-bin/ohos-napi-probe.node test-bin/cxx20-smoke; do
  "$BINARY_SIGN_TOOL" sign -inFile "$binary" -outFile "$binary" -selfSign 1
done
ln -sf "$prefix/bin/node" node
ln -sf "$prefix/bin/node" test-bin/node
ln -sf "$prefix/bin/npm" test-bin/npm
ln -sf "$prefix/bin/npx" test-bin/npx
mkdir -p out/Release
ln -sf "$prefix/bin/node" out/Release/node
export PATH="$prefix/bin:{GUEST}/test-bin:/system/bin:/bin"
node -p 'JSON.stringify({{version:process.version,arch:process.arch,platform:process.platform,lts:process.release.lts}})'
LD_LIBRARY_PATH="$prefix/lib" test-bin/cxx20-smoke
echo OHOS_CXX20_SMOKE_PASSED
''', timeout=240), end='')
    signed_hashes = qemu.shell(c, f'sha256sum {shlex.quote(GUEST + "/install/" + name + "/bin/node")} '
                               f'{shlex.quote(GUEST + "/install/" + name + "/lib/libc++_shared.so")}')
    tty_helper = {'patch_sha256': manage.digest(manage.TTY_TEST_PATCH),
                  'source_sha256': manage.digest(source / 'tools/ohos/stty.c'),
                  'signed_sha256': qemu.shell(c, f'sha256sum {GUEST}/test-bin/stty').split()[0]}
    manage.write_json(work / 'tty-helper.json', tty_helper)
    info = json.loads((prefix / 'BUILD-INFO.json').read_text())
    manage.write_json(work / 'provision.json', {
        'arch': a.arch, 'guest_prefix': GUEST + '/install/' + name,
        'archive_sha256': manage.digest(archive), 'package': info,
        'support_sha256': manage.digest(payload),
        'runtime_smoke_sha256': manage.digest(ROOT / 'tests/runtime-smoke.js'),
        'corepack_smoke_sha256': manage.digest(ROOT / 'tests/corepack-smoke.js'),
        'signer_sha256': manage.digest(a.signer.resolve()), 'qemu': state,
        'signed_guest_hashes': signed_hashes,
        'tty_helper': tty_helper,
        'provisioned_at': datetime.now(timezone.utc).isoformat(),
    })


def refresh_tty(a):
    c, _ = connection(a.arch)
    source = source_for(a)
    sdk = manage.sdk_root(a.sdk)
    work = manage.WORK / 'qemu-support' / a.arch
    output = work / 'stty'
    wrapper = source / 'out/ohos-toolchain/ohos-clang-wrapper.sh'
    subprocess.run([str(wrapper), 'c', a.arch, str(source / 'tools/ohos/stty.c'),
                    '-O2', '-o', str(output)],
                   env=dict(os.environ, OHOS_NATIVE_SDK=str(sdk)), check=True)
    qemu.hdc(c, 'file', 'send', output, GUEST + '/test-bin/stty.next')
    print(qemu.shell(c, f'''set -e
chmod 755 {GUEST}/test-bin/stty.next
{GUEST}/test-bin/binary-sign-tool sign -inFile {GUEST}/test-bin/stty.next -outFile {GUEST}/test-bin/stty.next -selfSign 1
mv -f {GUEST}/test-bin/stty.next {GUEST}/test-bin/stty
'''), end='')
    record = {'patch_sha256': manage.digest(manage.TTY_TEST_PATCH),
              'source_sha256': manage.digest(source / 'tools/ohos/stty.c'),
              'signed_sha256': qemu.shell(c, f'sha256sum {GUEST}/test-bin/stty').split()[0]}
    manage.write_json(work / 'tty-helper.json', record)


def smoke(a):
    c, state = connection(a.arch)
    provisioned = manage.WORK / 'qemu-support' / a.arch / 'provision.json'
    info = json.loads(provisioned.read_text())
    if info['package']['patch_sha256'] != manage.digest(manage.PATCH):
        raise SystemExit('guest was provisioned with a different patch')
    if info['package'].get('npm_patch_sha256') != manage.digest(manage.NPM_PATCH):
        raise SystemExit('guest was provisioned with a different npm patch')
    if info['package'].get('arm_abi_patch_sha256') != manage.arm_abi_hash(a.arch):
        raise SystemExit('guest was provisioned with a different ARM ABI patch')
    prefix = info['guest_prefix']
    actual_hashes = qemu.shell(c, f'sha256sum {shlex.quote(prefix + "/bin/node")} '
                                f'{shlex.quote(prefix + "/lib/libc++_shared.so")}')
    if actual_hashes != info['signed_guest_hashes']:
        raise SystemExit('installed guest binary/runtime changed since provisioning')
    smoke_hash = qemu.shell(c, f'sha256sum {GUEST}/port-tests/runtime-smoke.js').split()[0]
    if smoke_hash != info.get('runtime_smoke_sha256'):
        raise SystemExit('guest smoke script differs from the provisioned support payload')
    corepack_hash = qemu.shell(c, f'sha256sum {GUEST}/port-tests/corepack-smoke.js').split()[0]
    if corepack_hash != info.get('corepack_smoke_sha256'):
        raise SystemExit('guest Corepack script differs from the provisioned support payload')
    expected_npm = manage.LOCK['node'].get('npm_version', '11.19.1')
    expected_corepack = manage.LOCK['node'].get('corepack_version')
    corepack_cmd = f'node {GUEST}/port-tests/corepack-smoke.js' if expected_corepack else 'true'
    script = f'''
set -e
export NODE_HOME={shlex.quote(prefix)}
. "$NODE_HOME/env.sh"
test -w "$HOME"
test -w "$TMPDIR"
export PATH={shlex.quote(prefix + '/bin:' + GUEST + '/test-bin:/system/bin:/bin')}
export HOME={GUEST}/home
export TMPDIR={GUEST}/tmp
export OHOS_TEST_ADDON={GUEST}/test-bin/ohos-napi-probe.node
export OHOS_EXPECTED_NODE_VERSION={shlex.quote('v' + manage.VERSION)}
export OHOS_EXPECTED_NODE_LTS={shlex.quote(manage.LOCK['node'].get('lts') or '')}
export OHOS_EXPECTED_COREPACK_VERSION={shlex.quote(expected_corepack or '')}
export npm_config_cache={GUEST}/npm-cache
mkdir -p "$HOME" "$TMPDIR" "$npm_config_cache"
cd {GUEST}
node port-tests/runtime-smoke.js
test "$(npm --version)" = {shlex.quote(expected_npm)}
test "$(npx --version)" = {shlex.quote(expected_npm)}
run=$(mktemp -d "$TMPDIR/npm-smoke-XXXXXX")
cd "$run"
npm pack {GUEST}/port-tests/npm-fixture --offline --no-audit --no-fund
npm install --prefix "$run/project" --offline --no-audit --no-fund "$run/ohos-node-runtime-probe-1.0.0.tgz"
cd "$run/project"
node -e 'require("node:assert/strict").equal(require("ohos-node-runtime-probe"),42)'
npx --offline ohos-runtime-probe
npm --prefix {GUEST}/port-tests/npm-fixture test --offline
{corepack_cmd}
echo OHOS_NODE_NPM_SMOKE_PASSED
rm -rf "$run"
'''
    log = manage.WORK / 'logs' / f'qemu-smoke-{a.arch}.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        output = qemu.shell(c, script, timeout=a.timeout)
        log.write_text(output)
        print(output, end='')
        records = [json.loads(line) for line in output.splitlines()
                   if line.startswith('{"status":"passed"')]
        if len(records) != 1 or 'OHOS_NODE_NPM_SMOKE_PASSED' not in output:
            raise RuntimeError('missing successful runtime/npm records')
        corepack_records = [json.loads(line) for line in output.splitlines()
                            if line.startswith('{"component":"corepack"')]
        if expected_corepack:
            if len(corepack_records) != 1 or corepack_records[0]['status'] != 'passed':
                raise RuntimeError('missing successful Corepack record')
            corepack_report = corepack_records[0]
        else:
            corepack_report = {'component': 'corepack', 'status': 'skipped', 'reason': 'not bundled by default'}
        report = {'status': 'passed', 'runtime': records[0], 'npm': expected_npm,
                  'npx': expected_npm, 'patch_sha256': manage.digest(manage.PATCH),
                  'npm_patch_sha256': manage.digest(manage.NPM_PATCH),
                  'arm_abi_patch_sha256': manage.arm_abi_hash(a.arch),
                  'test_patch_sha256': manage.digest(manage.TEST_PATCH),
                  'runtime_smoke_sha256': smoke_hash,
                  'corepack_smoke_sha256': corepack_hash,
                  'corepack': corepack_report,
                  'cxx20_and_libm_abi': 'passed',
                  'upstream_commit': manage.LOCK['node']['commit'],
                  'node_sha256': info['package']['node_sha256'],
                  'archive_sha256': info['archive_sha256'],
                  'signed_guest_hashes': actual_hashes,
                  'log_sha256': manage.digest(log), 'qemu': state,
                  'completed_at': datetime.now(timezone.utc).isoformat()}
        manage.write_json(ROOT / 'docs/test-results' / f'smoke-{a.arch}.json', report)
    except Exception as error:
        failure = c.work / c.arch / 'last-shell-error.log'
        if failure.exists():
            shutil.copy2(failure, log)
        raise SystemExit(f'{error}\nfull smoke log: {log}')


def deploy_source(a):
    c, state = connection(a.arch)
    source = source_for(a)
    canonical = manage.WORK / 'upstream/node'
    names = subprocess.check_output(['git', 'ls-files', '-z'], cwd=canonical).split(b'\0')
    archive = manage.WORK / 'qemu-support' / a.arch / 'node-test-source.tar.gz'
    with tarfile.open(archive, 'w:gz', compresslevel=1) as f:
        directories = set()

        def add_file(base, name):
            # Toybox resolves each entry before creating implicit parents.
            # Explicit directory records also handle repeated path components
            # such as node-gyp/gyp/pylib/gyp correctly.
            for parent in reversed(Path(name).parents):
                if str(parent) != '.' and str(parent) not in directories:
                    f.add(base / parent, arcname=str(parent), recursive=False)
                    directories.add(str(parent))
            f.add(base / name, arcname=name, recursive=False)

        for encoded in names:
            if encoded:
                name = os.fsdecode(encoded)
                p = canonical / name
                if p.exists() or p.is_symlink():
                    add_file(canonical, name)
        add_file(source, 'config.gypi')
        for suite in ['addons', 'js-native-api', 'node-api', 'sqlite']:
            for p in (source / 'test' / suite).rglob('*'):
                if p.is_file() and p.suffix in ['.node', '.so'] and '/obj.target/' not in str(p):
                    add_file(source, str(p.relative_to(source)))
    print(qemu.hdc(c, 'file', 'send', archive, GUEST + '/test-source.tar.gz'), end='')
    print(qemu.shell(c, f'''
set -e
cd {GUEST}
tar -xzf test-source.tar.gz
for binary in $(find test/addons test/js-native-api test/node-api test/sqlite -type f -name '*.node' -o -type f -name '*.so'); do
  test-bin/binary-sign-tool sign -inFile "$binary" -outFile "$binary" -selfSign 1
done
mount -t tmpfs -o size=3g tmpfs /tmp
mkdir -p /tmp/node-test
''', timeout=1200), end='')
    env = dict(clean_test_environment(os.environ), OHOS_HDC_SERVER=f'127.0.0.1:{c.server}',
               OHOS_HDC_TARGET=f'127.0.0.1:{c.port}', OHOS_HDC=c.hdc,
               OHOS_HOST_ROOT=str(source), OHOS_GUEST_ROOT=GUEST,
               NODE_TEST_DIR='/tmp/node-test')
    auxiliary = []
    for p in (source / 'out/Release').iterdir():
        if p.is_file() and p.name != 'node':
            with p.open('rb') as f:
                header = f.read(5)
            if header[:4] == b'\x7fELF':
                program_headers = subprocess.check_output(
                    [manage.llvm_tool('llvm-readelf'), '-l', p], text=True)
                if 'ld-musl-' in program_headers:
                    auxiliary.append(p)
    guest_prefix = json.loads((manage.WORK / 'qemu-support' / a.arch / 'provision.json').read_text())['guest_prefix']
    for p in auxiliary:
        target = guest_prefix + '/bin/' + p.name
        qemu.hdc(c, 'file', 'send', p, target)
        qemu.shell(c, f'chmod 755 {shlex.quote(target)} && {GUEST}/test-bin/binary-sign-tool sign '
                      f'-inFile {shlex.quote(target)} -outFile {shlex.quote(target)} -selfSign 1 && '
                      f'ln -sf {shlex.quote(target)} {GUEST}/{p.name} && '
                      f'ln -sf {shlex.quote(target)} {GUEST}/out/Release/{p.name}')
    manage.write_json(manage.WORK / 'qemu-support' / a.arch / 'test-environment.json', env)
    print('deployed upstream test tree and native fixtures; auxiliary programs:', [p.name for p in auxiliary])


def upstream(a):
    source = source_for(a)
    env = clean_test_environment(json.loads((manage.WORK / 'qemu-support' / a.arch / 'test-environment.json').read_text()))
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', a.run_id):
        raise SystemExit('run-id must contain only letters, digits, dots, underscores or hyphens')
    env['NODE_TEST_DIR'] = f'/tmp/node-test/{a.arch}-{a.run_id}'
    env['NODE_COMMON_PORT'] = str(20000 + int(hashlib.sha256(a.run_id.encode()).hexdigest()[:4], 16) % 1000 * 16)
    env['NODE_TEST_REMOTE_PTY'] = '1'
    c, _ = connection(a.arch)
    qemu.shell(c, 'mkdir -p ' + shlex.quote(env['NODE_TEST_DIR']))
    stty_hash = qemu.shell(c, f'sha256sum {GUEST}/test-bin/stty').split()[0]
    helper_path = manage.WORK / 'qemu-support' / a.arch / 'tty-helper.json'
    helper = json.loads(helper_path.read_text()) if helper_path.exists() else {}
    helper_verified = (helper.get('signed_sha256') == stty_hash and
                       helper.get('patch_sha256') == manage.digest(manage.TTY_TEST_PATCH) and
                       helper.get('source_sha256') == manage.digest(source / 'tools/ohos/stty.c'))
    log = manage.WORK / 'logs' / f'upstream-{a.arch}-{a.run_id}.log'
    argv = [sys.executable, 'tools/test.py', '--mode=release', '--system=openharmony',
            '--arch=' + a.arch, '--shell=tools/ohos/node-test-wrapper.py',
            '--progress=tap', '-j' + str(a.jobs), '--timeout=' + str(a.timeout)]
    selection = a.suites
    if a.selection_file:
        if selection:
            raise SystemExit('choose either explicit suites or --selection-file')
        selection = [line.strip() for line in a.selection_file.read_text().splitlines()
                     if line.strip() and not line.lstrip().startswith('#')]
        if not selection:
            raise SystemExit('test selection is empty')
    argv += selection
    started = time.monotonic()
    log.parent.mkdir(parents=True, exist_ok=True)
    print('+', ' '.join(argv), 'log:', log, flush=True)
    with log.open('w') as stream:
        result = subprocess.run(argv, cwd=source, env=env,
                                stdout=stream, stderr=subprocess.STDOUT)
    body = log.read_text(errors='replace')
    plan = re.search(r'^1\.\.(\d+)$', body, re.MULTILINE)
    entries = re.findall(r'^(?:not )?ok \d+ .+$', body, re.MULTILINE)
    failures = [line for line in entries if line.startswith('not ok ') and '# TODO' not in line]
    skipped = [line for line in entries if '# skip ' in line.lower()]
    flaky = [line for line in entries if line.startswith('not ok ') and '# TODO' in line]
    expected = int(plan.group(1)) if plan else 0
    passed = result.returncode == 0 and not failures and expected > 0 and len(entries) == expected
    provisioned = json.loads((manage.WORK / 'qemu-support' / a.arch / 'provision.json').read_text())
    report = {'status': 'passed' if passed else 'failed', 'arch': a.arch,
              'selection': selection or ['upstream-default'], 'run_id': a.run_id,
              'selection_file_sha256': manage.digest(a.selection_file) if a.selection_file else None,
              'terminal': env['TERM'],
              'test_directory': env['NODE_TEST_DIR'], 'test_port': env['NODE_COMMON_PORT'],
              'tty_test_patch_sha256': manage.digest(manage.TTY_TEST_PATCH),
              'signed_stty_sha256': stty_hash,
              'tty_helper_verified': helper_verified,
              'registered': expected, 'completed': len(entries),
              'passed': len(entries) - len(failures) - len(flaky) - len(skipped),
              'skipped': len(skipped), 'unexpected_failures': failures,
              'upstream_flaky_failures': flaky, 'exit_code': result.returncode,
              'patch_sha256': manage.digest(manage.PATCH),
              'npm_patch_sha256': manage.digest(manage.NPM_PATCH),
              'arm_abi_patch_sha256': manage.arm_abi_hash(a.arch),
              'test_patch_sha256': manage.digest(manage.TEST_PATCH),
              'node_sha256': provisioned['package']['node_sha256'],
              'upstream_commit': manage.LOCK['node']['commit'],
              'duration_seconds': time.monotonic() - started,
              'log_sha256': manage.digest(log), 'qemu': provisioned['qemu']}
    report_path = ROOT / 'docs/test-results' / f'upstream-{a.arch}-{a.run_id}.json'
    manage.write_json(report_path, report)
    print(json.dumps(report, indent=2), flush=True)
    if not passed:
        raise SystemExit('upstream test failure; inspect ' + str(log))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--arch', choices=manage.TARGETS, required=True)
    p.add_argument('--build-source', type=Path)
    sub = p.add_subparsers(dest='command', required=True)
    provision_parser = sub.add_parser('provision')
    provision_parser.add_argument('--sdk', default=os.environ.get('OHOS_NATIVE_SDK'))
    provision_parser.add_argument('--signer', type=Path, required=True)
    tty_parser = sub.add_parser('refresh-tty')
    tty_parser.add_argument('--sdk', default=os.environ.get('OHOS_NATIVE_SDK'))
    smoke_parser = sub.add_parser('smoke')
    smoke_parser.add_argument('--timeout', type=int, default=600)
    sub.add_parser('deploy-source')
    upstream_parser = sub.add_parser('upstream')
    upstream_parser.add_argument('--jobs', type=int, default=2)
    upstream_parser.add_argument('--timeout', type=int, default=300)
    upstream_parser.add_argument('--run-id', default='full-r1')
    upstream_parser.add_argument('--selection-file', type=Path)
    upstream_parser.add_argument('suites', nargs='*')
    a = p.parse_args()
    manage.check_patch()
    {'provision': provision, 'refresh-tty': refresh_tty, 'smoke': smoke, 'deploy-source': deploy_source,
     'upstream': upstream}[a.command](a)


if __name__ == '__main__':
    main()
