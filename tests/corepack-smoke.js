'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync, spawnSync } = require('node:child_process');

const manifestPath = path.resolve(__dirname, '../manifest.json');
const manifest = fs.existsSync(manifestPath)
  ? JSON.parse(fs.readFileSync(manifestPath, 'utf8'))
  : null;
const expectedVersion = process.env.OHOS_EXPECTED_COREPACK_VERSION ||
  (manifest && manifest.node ? manifest.node.corepack_version : null) ||
  '0.36.0';
assert.equal(execFileSync('corepack', ['--version'], { encoding: 'utf8' }).trim(), expectedVersion);
const root = fs.mkdtempSync(path.join(os.tmpdir(), 'ohos-corepack-'));
const shims = path.join(root, 'shims');
fs.mkdirSync(shims);
const commands = ['npm', 'npx', 'pnpm', 'pnpx', 'yarn', 'yarnpkg'];
try {
  execFileSync('corepack', ['enable', '--install-directory', shims, 'npm', 'pnpm', 'yarn']);
  for (const name of commands) {
    const shim = path.join(shims, name);
    assert.ok(fs.lstatSync(shim).isSymbolicLink(), name);
    assert.equal(fs.readFileSync(shim, 'utf8').split('\n')[0], '#!/system/bin/env node');
    // An empty cache and disabled networking exercise each executable shim
    // without downloading or claiming to bundle the package managers.
    const result = spawnSync(shim, ['--version'], {
      cwd: root, encoding: 'utf8',
      env: { ...process.env, COREPACK_HOME: path.join(root, 'cache'),
        COREPACK_ENABLE_NETWORK: '0', COREPACK_ENABLE_DOWNLOAD_PROMPT: '0',
        COREPACK_ENABLE_AUTO_PIN: '0' },
    });
    assert.ifError(result.error);
    assert.equal(result.signal, null, name);
    assert.notEqual(result.status, 0, name);
    assert.match(result.stdout + result.stderr, /Network access disabled/, name);
  }
  execFileSync('corepack', ['disable', '--install-directory', shims, 'npm', 'pnpm', 'yarn']);
  assert.deepEqual(fs.readdirSync(shims), []);
  console.log(JSON.stringify({ component: 'corepack', status: 'passed', version: expectedVersion,
    commands, scope: 'CLI, enable/disable and executable offline shims' }));
} finally {
  fs.rmSync(root, { recursive: true, force: true });
}
