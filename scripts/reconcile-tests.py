#!/usr/bin/env python3
"""Preserve a complete baseline and replace only explicitly rerun test results."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import re

import manage


def read_run(arch, run):
    filename = f'upstream-{arch}-{run}'
    path = manage.ROOT / 'docs/test-results' / (filename + '.json')
    value = json.loads(path.read_text())
    log = manage.ROOT / '.work/logs' / (filename + '.log')
    if manage.digest(log) != value['log_sha256']:
        raise SystemExit('test log changed: ' + str(log))
    body = log.read_text(errors='replace')
    entries = []
    for match in re.finditer(r'^(not )?ok \d+ (.+)$', body, re.MULTILINE):
        label, _, directive = match[2].partition(' # ')
        outcome = ('skipped' if directive.lower().startswith('skip ') else
                   'upstream_flaky' if match[1] and directive.startswith('TODO') else
                   'failed' if match[1] else 'passed')
        entries.append({'label': label, 'outcome': outcome})
    if len(entries) != value['registered'] or value['completed'] != len(entries):
        raise SystemExit('a partial baseline/recheck cannot be reconciled')
    return value, entries, {'report': path.name, 'report_sha256': manage.digest(path),
                            'log_sha256': manage.digest(log)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--arch', required=True, choices=manage.TARGETS)
    p.add_argument('--baseline', default='full-r1')
    p.add_argument('--recheck', required=True)
    p.add_argument('--run-id', default='validated-default')
    a = p.parse_args()
    baseline, initial, baseline_ref = read_run(a.arch, a.baseline)
    recheck, repeated, recheck_ref = read_run(a.arch, a.recheck)
    if recheck['status'] != 'passed' or recheck['unexpected_failures']:
        raise SystemExit('rechecks have unresolved failures')
    for value in [baseline, recheck]:
        if value['patch_sha256'] != manage.digest(manage.PATCH):
            raise SystemExit('core source changed since the test run')
        if value['npm_patch_sha256'] != manage.digest(manage.NPM_PATCH):
            raise SystemExit('npm source changed since the test run')
        if value.get('arm_abi_patch_sha256') != manage.arm_abi_hash(a.arch):
            raise SystemExit('ARM runtime ABI changed since the test run')
    if baseline['node_sha256'] != recheck['node_sha256']:
        raise SystemExit('baseline and recheck used different runtime binaries')
    if recheck.get('test_patch_sha256') != manage.digest(manage.TEST_PATCH):
        raise SystemExit('recheck did not use the final test adaptation')
    original_counts = Counter(e['label'] for e in initial)
    repeated_counts = Counter(e['label'] for e in repeated)
    for label, count in repeated_counts.items():
        if original_counts[label] != count:
            raise SystemExit('all variants of a selected test must be rerun: ' + label)
    missing = {e['label'] for e in initial if e['outcome'] == 'failed'} - repeated_counts.keys()
    if missing:
        raise SystemExit('unresolved baseline failures: ' + ', '.join(sorted(missing)))
    # Every directly edited JS test must be exercised under the final test patch.
    modified = (manage.ROOT / 'patch/test-source-paths.txt').read_text().splitlines()
    for name in modified:
        if name.startswith('test/') and name.endswith('.js'):
            label = name.removeprefix('test/').removesuffix('.js')
            if label not in repeated_counts:
                raise SystemExit('modified test needs a final recheck: ' + label)
    final = [e for e in initial if e['label'] not in repeated_counts] + repeated
    counts = Counter(e['outcome'] for e in final)
    if counts['failed'] or len(final) != len(initial):
        raise SystemExit('reconciliation left failures or changed the test plan')
    value = {
        **recheck, 'status': 'passed', 'run_id': a.run_id,
        'selection': baseline['selection'],
        'selection_file_sha256': baseline.get('selection_file_sha256'),
        'validation_mode': 'complete baseline plus explicit targeted rechecks',
        'registered': len(initial), 'completed': len(final),
        'passed': counts['passed'], 'skipped': counts['skipped'],
        'unexpected_failures': [],
        'upstream_flaky_failures': [e['label'] for e in final if e['outcome'] == 'upstream_flaky'],
        'initial_unexpected_failures': baseline['unexpected_failures'],
        'rechecked_cases': len(repeated), 'rechecked_tests': sorted(repeated_counts),
        'evidence': [baseline_ref, recheck_ref],
        'duration_seconds': baseline['duration_seconds'] + recheck['duration_seconds'],
        'validated_at': datetime.now(timezone.utc).isoformat(),
    }
    value.pop('log_sha256', None)
    path = manage.ROOT / 'docs/test-results' / f'upstream-{a.arch}-{a.run_id}.json'
    manage.write_json(path, value)
    print(json.dumps(value, indent=2))


if __name__ == '__main__':
    main()
