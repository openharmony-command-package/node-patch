#!/usr/bin/env python3
"""Check that only a connection failure before command submission is retried."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='node-ohos-hdc-') as directory:
    root = Path(directory)
    fake = root / 'hdc'
    fake.write_text('''#!/usr/bin/env python3
import os,re,sys
from pathlib import Path
counter=Path(os.environ['HDC_COUNTER'])
count=int(counter.read_text())+1 if counter.exists() else 1
counter.write_text(str(count))
mode=os.environ['HDC_TEST_MODE']
assert 'NODE_TEST_REMOTE_PTY=' not in sys.argv[-1]
if mode=='reconnect' and count==1:
 print('Connect server failed')
 sys.exit(1)
if mode=='incomplete':
 print('command already ran; Connect server failed')
 sys.exit(0)
command=sys.argv[-1]
out=re.search(r'__NODE_OHOS_STDOUT_[a-z0-9_]+__',command)[0]
end=re.search(r'__NODE_OHOS_EXIT_[a-z0-9_]+__=',command)[0]
print('stdout'+out+'stderr'+end+('7' if mode=='nonzero' else '0'),end='')
''')
    fake.chmod(0o755)
    results = []
    for mode, status, attempts in [('reconnect', 0, 2), ('incomplete', 125, 1),
                                    ('nonzero', 7, 1)]:
        counter = root / ('counter-' + mode)
        result = subprocess.run([sys.executable, str(source / 'tools/ohos/node-test-wrapper.py'),
                                 '-e', 'process.exit(0)'], capture_output=True, text=True,
                                env=dict(os.environ, OHOS_HDC=str(fake),
                                         HDC_COUNTER=str(counter), HDC_TEST_MODE=mode,
                                         NODE_TEST_REMOTE_PTY='1',
                                         OHOS_HOST_ROOT=str(source)))
        assert result.returncode == status, (mode, result)
        assert int(counter.read_text()) == attempts, (mode, counter.read_text())
        if mode != 'incomplete':
            assert result.stdout == 'stdout', result
            assert result.stderr == 'stderr', result
        results.append({'mode': mode, 'exit_code': status, 'hdc_attempts': attempts})
    print(json.dumps({'status': 'passed', 'scope': 'host-only HDC transport control',
                      'cases': results}, indent=2))
