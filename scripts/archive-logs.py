#!/usr/bin/env python3
"""Keep byte-exact compressed upstream and final package logs with the reports."""
import gzip
import json

import manage

results = manage.ROOT / 'docs/test-results'
destination = results / 'logs'
destination.mkdir(exist_ok=True)
entries = []
for path in sorted(results.glob('*.json')):
    report = json.loads(path.read_text())
    if 'log_sha256' not in report:
        continue
    if path.name.startswith('upstream-'):
        name = path.stem + '.log'
        source = manage.ROOT / '.work/logs' / name
    elif path.name.startswith('smoke-'):
        name = 'qemu-' + path.stem + '.log'
        source = manage.ROOT / '.work/logs' / name
    elif path.name.startswith('addons-build-'):
        name = 'addons-' + report['arch'] + '.log'
        source = manage.ROOT / '.work' / name
    else:
        continue
    if manage.digest(source) != report['log_sha256']:
        raise SystemExit('log differs from its saved report: ' + str(source))
    archive = destination / (name + '.gz')
    with archive.open('wb') as raw:
        with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as f:
            f.write(source.read_bytes())
    entries.append({'report': path.name, 'log': 'logs/' + archive.name,
                    'log_sha256': report['log_sha256'],
                    'gzip_sha256': manage.digest(archive)})
manage.write_json(results / 'LOGS.json', entries)
print('archived', len(entries), 'unedited test logs')
