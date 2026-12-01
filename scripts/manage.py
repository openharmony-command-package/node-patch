#!/usr/bin/env python3
"""Prepare, build, package and inspect the pinned OHOS Node.js LTS port."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parent.parent
LOCK = json.loads((ROOT / 'manifest.json').read_text())
VERSION = LOCK['node']['version']
WORK = ROOT / '.work' / f'v{VERSION}'
DIST = ROOT / 'dist' / f'v{VERSION}'
DEFAULT_IMAGE = 'node-ohos-rust:1.90.0' if LOCK['node'].get('requires_rust') else 'node-ohos-lts:24.22.1'
PATCH = ROOT / 'patch' / LOCK['patch']['filename']
NPM_PATCH = ROOT / 'patch' / LOCK['npm_patch']['filename'] if LOCK.get('npm_patch') else None
ARM_ABI_PATCH = ROOT / 'patch' / LOCK['arm_abi_patch']['filename'] if LOCK.get('arm_abi_patch') else None
TEST_PATCH = ROOT / 'patch' / LOCK['test_patch']['filename'] if LOCK.get('test_patch') else None
TTY_TEST_PATCH = ROOT / 'patch' / LOCK['tty_test_patch']['filename'] if LOCK.get('tty_test_patch') else None
TARGETS = {t['arch']: t for t in LOCK['targets']}
ALIASES = {'aarch64': 'arm64', 'armv7': 'arm', 'armv7a': 'arm',
           'x86_64': 'x64', **{t['name']: t['arch'] for t in LOCK['targets']}}
LIBDIRS = {'arm64': 'aarch64-linux-ohos', 'arm': 'arm-linux-ohos',
           'x64': 'x86_64-linux-ohos'}
MACHINES = {'arm64': 183, 'arm': 40, 'x64': 62}


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def run(argv, cwd=None, log=None):
    print('+', ' '.join(map(str, argv)), flush=True)
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open('w') as stream:
            result = subprocess.run(list(map(str, argv)), cwd=cwd,
                                    stdout=stream, stderr=subprocess.STDOUT)
        if result.returncode:
            print(log.read_text(errors='replace')[-12000:], file=sys.stderr)
            raise SystemExit(f'command failed ({result.returncode}); log: {log}')
    else:
        subprocess.run(list(map(str, argv)), cwd=cwd, check=True)


def check_patch():
    if digest(PATCH) != LOCK['patch']['sha256']:
        raise SystemExit('patch differs from manifest; regenerate its identity first')
    if NPM_PATCH and digest(NPM_PATCH) != LOCK['npm_patch']['sha256']:
        raise SystemExit('npm patch differs from manifest')
    if ARM_ABI_PATCH and digest(ARM_ABI_PATCH) != LOCK['arm_abi_patch']['sha256']:
        raise SystemExit('ARM ABI patch differs from manifest')
    if TEST_PATCH and digest(TEST_PATCH) != LOCK['test_patch']['sha256']:
        raise SystemExit('test patch differs from manifest')
    if TTY_TEST_PATCH and digest(TTY_TEST_PATCH) != LOCK['tty_test_patch']['sha256']:
        raise SystemExit('TTY test patch differs from manifest')


def apply_file(source, patch):
    reverse = subprocess.run(['git', 'apply', '--reverse', '--check', str(patch)],
                             cwd=source, capture_output=True)
    if reverse.returncode == 0:
        return
    run(['git', 'apply', '--check', patch], cwd=source)
    run(['git', 'apply', patch], cwd=source)


def apply_npm(source):
    if NPM_PATCH:
        apply_file(source, NPM_PATCH)


def apply_arm_abi(source):
    if ARM_ABI_PATCH:
        apply_file(source, ARM_ABI_PATCH)


def arm_abi_hash(arch):
    return digest(ARM_ABI_PATCH) if ARM_ABI_PATCH and arch == 'arm' else None


def apply_tests(source):
    if TEST_PATCH:
        apply_file(source, TEST_PATCH)
    if TTY_TEST_PATCH:
        apply_file(source, TTY_TEST_PATCH)


def remove_test_overlay(source):
    # Only test layers overlap the core patch. Leave the disjoint npm and ARM
    # layers in place so repeated preparation does not retouch V8 headers.
    for patch in [TTY_TEST_PATCH, TEST_PATCH]:
        if patch and subprocess.run(['git', 'apply', '--reverse', '--check', str(patch)],
                                     cwd=source, capture_output=True).returncode == 0:
            run(['git', 'apply', '--reverse', patch], cwd=source)


def apply(source):
    check_patch()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source,
                                   text=True).strip()
    if head != LOCK['node']['commit']:
        raise SystemExit(f'expected upstream {LOCK["node"]["commit"]}; got {head}')
    remove_test_overlay(source)
    apply_file(source, PATCH)
    apply_npm(source)
    apply_arm_abi(source)
    apply_tests(source)
    print('all pinned patches applied')


def prepare(a):
    source = a.source
    if not (source / '.git').exists():
        if source.exists() and any(source.iterdir()):
            raise SystemExit('source directory is nonempty and is not a Git checkout')
        source.parent.mkdir(parents=True, exist_ok=True)
        run(['git', 'clone', '--depth=1', '--branch', LOCK['node']['tag'],
             a.repository or LOCK['node']['repository'], source])
    apply(source)


def selections(names):
    selected = []
    for name in names.split(','):
        arch = ALIASES.get(name, name)
        if arch not in TARGETS:
            raise SystemExit('unknown target: ' + name)
        if arch not in selected:
            selected.append(arch)
    return selected


def sdk_root(value):
    if not value:
        raise SystemExit('set OHOS_NATIVE_SDK or pass --sdk /path/to/native')
    sdk = Path(value).expanduser().resolve()
    for p in [sdk, sdk / 'native']:
        if (p / 'sysroot/usr/include').is_dir() and (p / 'llvm/lib').is_dir():
            metadata = p / 'oh-uni-package.json'
            if not metadata.is_file() or json.loads(metadata.read_text()).get('version') != LOCK['sdk']['version']:
                raise SystemExit('this manifest requires native SDK ' + LOCK['sdk']['version'])
            if digest(metadata) != LOCK['sdk']['metadata_sha256']:
                raise SystemExit('native SDK metadata differs from the pinned manifest')
            return p
    raise SystemExit('not an OHOS native SDK: ' + str(sdk))


def build_source(a, arch):
    base = WORK / 'builds' / arch
    source = base / 'source'
    previous = base / 'applied.patch'
    base.mkdir(parents=True, exist_ok=True)
    if not (source / 'configure').exists():
        source.mkdir(parents=True, exist_ok=True)
        archive = subprocess.Popen(['git', 'archive', LOCK['node']['commit']],
                                   cwd=a.source, stdout=subprocess.PIPE)
        subprocess.run(['tar', '-x', '-C', str(source)], stdin=archive.stdout,
                       env=dict(os.environ, LC_ALL='C'), check=True)
        archive.stdout.close()
        if archive.wait():
            raise SystemExit('cannot export pinned upstream checkout')
        run(['git', 'init', '-q', source])
    if not (source / '.git').exists():
        raise SystemExit('build source needs its own Git directory: ' + str(source))
    if previous.exists() and digest(previous) == digest(PATCH):
        apply_npm(source)
        if arch == 'arm':
            apply_arm_abi(source)
        apply_tests(source)
        return source
    remove_test_overlay(source)
    if previous.exists():
        run(['git', 'apply', '--reverse', '--check', previous], cwd=source)
        run(['git', 'apply', '--reverse', previous], cwd=source)
    # Support a tree already prepared by an interrupted initial run.
    installed = subprocess.run(['git', 'apply', '--reverse', '--check', str(PATCH)],
                               cwd=source, capture_output=True)
    if installed.returncode:
        run(['git', 'apply', '--check', PATCH], cwd=source)
        run(['git', 'apply', PATCH], cwd=source)
    shutil.copy2(PATCH, previous)
    apply_npm(source)
    if arch == 'arm':
        apply_arm_abi(source)
    apply_tests(source)
    write_json(base / 'SOURCE-INFO.json', {'commit': LOCK['node']['commit'],
                                         'patch_sha256': digest(PATCH)})
    return source


def build(a):
    check_patch()
    sdk = sdk_root(a.sdk)
    if not a.skip_image:
        run(['docker', 'build', '--platform', 'linux/arm64', '-t', a.image,
             '-f', ROOT / 'scripts/Dockerfile', ROOT / 'scripts'],
            log=WORK / 'logs/build-image.log')
    for arch in selections(a.targets):
        source = build_source(a, arch)
        argv = ['docker', 'run', '--rm', '--pull', 'never', '--platform', 'linux/arm64',
                '-v', f'{source.resolve()}:/work', '-v', f'{sdk}:/sdk:ro']
        if arch == 'arm':
            for key, mode in [('CC_host', 'c'), ('CXX_host', 'c++'), ('LINK_host', 'c++')]:
                argv += ['-e', f'{key}=/work/tools/ohos/armv7-host-compiler {mode}']
            if LOCK['node'].get('requires_rust'):
                argv += ['-e', 'CARGO_TARGET_ARMV7_UNKNOWN_LINUX_GNUEABIHF_LINKER=arm-linux-gnueabihf-gcc']
        token = {'arm': 'armv7a', 'x64': 'x86_64'}.get(arch, arch)
        command = (f'python3 ohos_configure.py /sdk {token} && '
                   f'. out/ohos-toolchain/{arch}/build-env.sh && make -j{a.jobs}')
        argv += [a.image, 'sh', '-c', command]
        log = WORK / 'logs' / f'build-{arch}.log'
        run(argv, log=log)
        write_json(source.parent / 'BUILD-INFO.json', {
            'source_commit': LOCK['node']['commit'], 'patch_sha256': digest(PATCH),
            'arm_abi_patch_sha256': arm_abi_hash(arch),
            'source_directory': str(source.resolve()),
            'arch': arch, 'image': a.image, 'sdk': LOCK['sdk'],
            'log_sha256': digest(log), 'completed_unix': int(time.time()),
        })
        package_one(a, arch, source, sdk)


def llvm_tool(name):
    for p in [shutil.which(name), f'/opt/homebrew/opt/llvm/bin/{name}',
              f'/usr/local/opt/llvm/bin/{name}']:
        if p and Path(p).is_file():
            return str(p)
    raise SystemExit(name + ' is required for artifact verification')


def elf(path, arch):
    with path.open('rb') as f:
        header = f.read(64)
    if header[:4] != b'\x7fELF' or header[5] != 1:
        raise SystemExit('not a little-endian ELF: ' + str(path))
    if header[4] != (1 if arch == 'arm' else 2):
        raise SystemExit('wrong ELF pointer width: ' + str(path))
    if struct.unpack_from('<H', header, 18)[0] != MACHINES[arch]:
        raise SystemExit('wrong ELF machine: ' + str(path))
    if struct.unpack_from('<H', header, 16)[0] != 3:
        raise SystemExit('OHOS distribution ELF must be position independent: ' + str(path))
    if arch == 'arm' and struct.unpack_from('<I', header, 36)[0] & 0x400:
        raise SystemExit('ARM artifact incorrectly uses hard-float PCS')


def inspect(prefix, arch):
    binary = prefix / 'bin/node'
    runtime = prefix / 'lib/libc++_shared.so'
    elf(binary, arch)
    elf(runtime, arch)
    dynamic = subprocess.check_output([llvm_tool('llvm-readelf'), '-d', binary], text=True)
    if '$ORIGIN/../lib' not in dynamic:
        raise SystemExit('missing relocatable runtime library search path')
    for p in [binary, runtime]:
        dependencies = subprocess.check_output([llvm_tool('llvm-readelf'), '-d', p], text=True)
        needed = re.findall(r'Shared library: \[([^]]+)\]', dependencies)
        if not needed or set(needed) - {'libc.so', 'libc++_shared.so'}:
            raise SystemExit('unpackaged runtime dependency in ' + str(p) + ': ' + ', '.join(needed))
    program = subprocess.check_output([llvm_tool('llvm-readelf'), '-l', binary], text=True)
    loader = {'arm64': 'aarch64', 'arm': 'arm', 'x64': 'x86_64'}[arch]
    if f'/lib/ld-musl-{loader}.so.1' not in program:
        raise SystemExit('incorrect OHOS interpreter in ' + str(binary))
    for name in ['bin/npm', 'bin/npx', 'include/node/node_api.h',
                 'include/node/config.gypi', 'LICENSE', 'BUILD-INFO.json']:
        if not (prefix / name).exists():
            raise SystemExit('missing distribution file: ' + name)
    info = json.loads((prefix / 'BUILD-INFO.json').read_text())
    if info.get('node', {}).get('version') != VERSION:
        raise SystemExit('distribution Node.js version mismatch')
    if info['patch_sha256'] != digest(PATCH) or info['node_sha256'] != digest(binary):
        raise SystemExit('distribution provenance/hash mismatch')
    if info['runtime_sha256'] != digest(runtime):
        raise SystemExit('runtime library hash mismatch')
    if NPM_PATCH and info.get('npm_patch_sha256') != digest(NPM_PATCH):
        raise SystemExit('distribution npm patch identity mismatch')
    if info.get('arm_abi_patch_sha256') != arm_abi_hash(arch):
        raise SystemExit('distribution ARM ABI patch identity mismatch')
    if TEST_PATCH and info.get('test_patch_sha256') != digest(TEST_PATCH):
        raise SystemExit('distribution test patch identity mismatch')
    if TTY_TEST_PATCH and info.get('tty_test_patch_sha256') != digest(TTY_TEST_PATCH):
        raise SystemExit('distribution TTY test patch identity mismatch')
    for entry in ['npm-cli.js', 'npx-cli.js']:
        first = (prefix / 'lib/node_modules/npm/bin' / entry).read_bytes().splitlines()[0]
        if first != b'#!/system/bin/env node':
            raise SystemExit('npm entry point does not use the OHOS interpreter')
    if info.get('npm_bin_fix_sha256') != digest(prefix / 'lib/node_modules/npm/node_modules/bin-links/lib/fix-bin.js'):
        raise SystemExit('npm bin-link implementation hash mismatch')
    if info.get('packaging_script_sha256') != digest(Path(__file__)):
        raise SystemExit('distribution was created by another packaging script revision')
    corepack = prefix / 'lib/node_modules/corepack'
    expected_corepack = LOCK['node'].get('corepack_version')
    if expected_corepack:
        if info.get('corepack_version') != expected_corepack:
            raise SystemExit('incorrect Corepack release')
        shims = list((corepack / 'dist').glob('*.js'))
        hashes = {p.name: digest(p) for p in shims}
        if len(shims) != 7 or hashes != info.get('corepack_shims_sha256'):
            raise SystemExit('Corepack shim identity mismatch')
        if any(p.read_bytes().splitlines()[0] != b'#!/system/bin/env node' for p in shims):
            raise SystemExit('Corepack shim does not use the OHOS interpreter')
    elif info.get('corepack_version') is not None or corepack.exists():
        raise SystemExit('unexpected Corepack installation')
    return {'arch': arch, 'node_sha256': digest(binary),
            'runtime_sha256': digest(runtime), 'elf_dynamic': dynamic}


def package_one(a, arch, source, sdk):
    apply_npm(source)
    if arch == 'arm':
        apply_arm_abi(source)
    apply_tests(source)
    name = f'node-v{LOCK["node"]["version"]}-{TARGETS[arch]["name"]}'
    prefix = WORK / 'products' / name
    if prefix.exists():
        backup = prefix.with_name(prefix.name + f'.previous-{time.time_ns()}')
        prefix.rename(backup)
    prefix.mkdir(parents=True, exist_ok=True)
    run([sys.executable, 'tools/install.py', 'install', '--dest-dir', prefix,
         '--prefix', '/', '--silent'], cwd=source)
    # Corepack enables pnpm/yarn/npm later by linking these shipped files.
    # Upstream's installer only creates the corepack CLI link initially.
    expected_corepack = LOCK['node'].get('corepack_version')
    corepack = prefix / 'lib/node_modules/corepack'
    if expected_corepack:
        for entry in (corepack / 'dist').glob('*.js'):
            content = entry.read_bytes()
            updated = re.sub(rb'\A#![ \t]*/usr/bin/env(?=[ \t])',
                             b'#!/system/bin/env', content, count=1)
            if updated != content:
                entry.write_bytes(updated)
        corepack_version = json.loads((corepack / 'package.json').read_text())['version']
        corepack_shims = {p.name: digest(p) for p in sorted((corepack / 'dist').glob('*.js'))}
    else:
        if corepack.exists():
            raise SystemExit('Corepack was installed unexpectedly for this Node.js version')
        corepack_version = None
        corepack_shims = {}
    (prefix / 'lib').mkdir(exist_ok=True)
    shutil.copy2(sdk / 'llvm/lib' / LIBDIRS[arch] / 'libc++_shared.so', prefix / 'lib')
    strip = llvm_tool('llvm-strip')
    for binary in [prefix / 'bin/node', prefix / 'lib/libc++_shared.so']:
        binary.chmod(0o755)
        run([strip, '--strip-debug', binary])
    shutil.copy2(source / 'LICENSE', prefix / 'LICENSE')
    if (sdk / 'NOTICE.txt').is_file():
        shutil.copy2(sdk / 'NOTICE.txt', prefix / 'OHOS-SDK-NOTICE.txt')
    shutil.copy2(ROOT / 'scripts/sign-installed.sh', prefix / 'sign-installed.sh')
    shutil.copy2(ROOT / 'scripts/env.sh', prefix / 'env.sh')
    polyfill_dir = source / 'deps/ohos-polyfill/include'
    if polyfill_dir.is_dir():
        shutil.copytree(polyfill_dir, prefix / 'include/node/ohos-polyfill')
    info = {
        'node': LOCK['node'], 'arch': arch, 'platform': 'openharmony',
        'patch_sha256': digest(PATCH), 'sdk': LOCK['sdk'],
        'npm_patch_sha256': digest(NPM_PATCH) if NPM_PATCH else None,
        'arm_abi_patch_sha256': arm_abi_hash(arch),
        'test_patch_sha256': digest(TEST_PATCH) if TEST_PATCH else None,
        'tty_test_patch_sha256': digest(TTY_TEST_PATCH) if TTY_TEST_PATCH else None,
        'node_sha256': digest(prefix / 'bin/node'),
        'runtime_sha256': digest(prefix / 'lib/libc++_shared.so'),
        'config_sha256': digest(prefix / 'include/node/config.gypi'),
        'npm_bin_fix_sha256': digest(prefix / 'lib/node_modules/npm/node_modules/bin-links/lib/fix-bin.js'),
        'corepack_version': corepack_version,
        'corepack_shims_sha256': corepack_shims,
        'packaging_script_sha256': digest(Path(__file__)),
        'signing': 'run sign-installed.sh on the target device when code signing is enforced',
    }
    config = ast.literal_eval((source / 'config.gypi').read_text())['variables']
    build_record = WORK / 'builds' / arch / 'BUILD-INFO.json'
    if build_record.is_file():
        record = json.loads(build_record.read_text())
        if record.get('source_directory') == str(source.resolve()) and record.get('patch_sha256') == digest(PATCH):
            info['build_environment'] = record
    info['features'] = {k: config.get(k) for k in [
        'node_use_openssl', 'node_use_sqlite', 'node_use_amaro',
        'v8_enable_i18n_support', 'v8_enable_webassembly', 'v8_enable_temporal_support',
        'node_shared', 'node_module_version', 'node_use_node_snapshot',
        'node_use_node_code_cache']}
    write_json(prefix / 'BUILD-INFO.json', info)
    port = prefix / 'ohos-port'
    port.mkdir()
    shutil.copy2(ROOT / 'manifest.json', port / 'manifest.json')
    for filename in ['README.md', 'README.zh-CN.md', 'CONTRIBUTING.md', 'CONTRIBUTING.zh-CN.md', 'THIRD-PARTY-NOTICES.md']:
        if (ROOT / filename).exists():
            shutil.copy2(ROOT / filename, port / filename)
    for directory in ['patch', 'scripts', 'tests', 'docs']:
        ignored = ['__pycache__', '*.pyc']
        if directory == 'docs':
            # Final archive hashes and post-package smoke evidence live beside
            # the archive and in the patch repository, avoiding stale embedded
            # certification for a previous package with the same node binary.
            ignored += ['smoke-*.json', 'summary.json', 'qemu-smoke-*.log.gz', 'LOGS.json',
                        'release-status.json', 'host-organization-checks.json']
        shutil.copytree(ROOT / directory, port / directory,
                        ignore=shutil.ignore_patterns(*ignored))
    report = inspect(prefix, arch)
    a.output.mkdir(parents=True, exist_ok=True)
    archive = a.output / (name + '.tar.gz')
    with tarfile.open(archive, 'w:gz', compresslevel=6) as f:
        f.add(prefix, arcname=name)
    checksum = digest(archive)
    archive.with_name(archive.name + '.sha256').write_text(checksum + '  ' + archive.name + '\n')
    write_json(a.output / (name + '.json'), {
        **info, 'archive': archive.name, 'archive_sha256': checksum,
        'archive_size': archive.stat().st_size, 'static_validation': report,
    })
    print('packaged', archive, checksum, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=WORK / 'upstream/node')
    sub = p.add_subparsers(dest='command', required=True)
    prepare_parser = sub.add_parser('prepare')
    prepare_parser.add_argument('--repository', help='optional official Git mirror/SSH URL')
    sub.add_parser('apply')
    for command in ['build', 'package']:
        b = sub.add_parser(command)
        b.add_argument('--targets', default='arm64,arm,x64')
        b.add_argument('--sdk', default=os.environ.get('OHOS_NATIVE_SDK'))
        b.add_argument('--output', type=Path, default=DIST)
        b.add_argument('--build-source', type=Path, help='single existing build tree, package only')
        if command == 'build':
            b.add_argument('--jobs', type=int, default=4)
            b.add_argument('--image', default=DEFAULT_IMAGE)
            b.add_argument('--skip-image', action='store_true')
    v = sub.add_parser('verify')
    v.add_argument('--prefix', type=Path, required=True)
    v.add_argument('--arch', choices=TARGETS, required=True)
    a = p.parse_args()
    a.source = a.source.expanduser().resolve()
    if hasattr(a, 'output'):
        a.output = a.output.expanduser().resolve()
    if a.command == 'prepare':
        prepare(a)
    elif a.command == 'apply':
        apply(a.source)
    elif a.command == 'build':
        if a.jobs < 1:
            p.error('--jobs must be positive')
        build(a)
    elif a.command == 'package':
        check_patch()
        sdk = sdk_root(a.sdk)
        selected = selections(a.targets)
        if a.build_source and len(selected) != 1:
            p.error('--build-source requires a single target')
        for arch in selected:
            source = a.build_source.resolve() if a.build_source else WORK / 'builds' / arch / 'source'
            package_one(a, arch, source, sdk)
    else:
        check_patch()
        print(json.dumps(inspect(a.prefix.resolve(), a.arch), indent=2))


if __name__ == '__main__':
    main()
