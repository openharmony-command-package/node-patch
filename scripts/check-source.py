#!/usr/bin/env python3
"""Reproduce the ordered patches in an independent official LTS checkout."""
import argparse
import json
from pathlib import Path

import manage

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--source', type=Path, default=manage.WORK / 'upstream/node')
p.add_argument('--reproduction', type=Path,
               default=manage.WORK / 'reproduce/node')
a = p.parse_args()
if not (a.reproduction / '.git').exists():
    a.reproduction.parent.mkdir(parents=True, exist_ok=True)
    manage.run(['git', 'worktree', 'add', '--detach', a.reproduction,
                manage.LOCK['node']['commit']], cwd=a.source)
manage.apply(a.reproduction)
# Applying twice also verifies idempotence when an overlay changes core lines.
manage.apply(a.reproduction)
paths = set()
path_lists = ['source-paths.txt', 'npm-source-paths.txt']
if manage.ARM_ABI_PATCH:
    path_lists.append('arm-abi-source-paths.txt')
path_lists += ['test-source-paths.txt', 'tty-source-paths.txt']
for name in path_lists:
    paths.update((manage.ROOT / 'patch' / name).read_text().splitlines())
for name in sorted(paths):
    actual = a.source / name
    expected = a.reproduction / name
    if actual.is_symlink() or expected.is_symlink():
        import os
        assert actual.is_symlink() and expected.is_symlink(), name
        assert os.readlink(actual) == os.readlink(expected), name
    elif actual.read_bytes() != expected.read_bytes():
        raise SystemExit('reproduced source differs: ' + name)
value = {'status': 'passed', 'upstream_commit': manage.LOCK['node']['commit'],
         'patch_sha256': manage.digest(manage.PATCH),
         'npm_patch_sha256': manage.digest(manage.NPM_PATCH),
         'arm_abi_patch_sha256': manage.digest(manage.ARM_ABI_PATCH) if manage.ARM_ABI_PATCH else None,
         'test_patch_sha256': manage.digest(manage.TEST_PATCH),
         'tty_test_patch_sha256': manage.digest(manage.TTY_TEST_PATCH),
         'matched_files': len(paths), 'idempotent': True}
manage.write_json(manage.ROOT / 'docs/test-results/source-reproduction.json', value)
print(json.dumps(value, indent=2))
