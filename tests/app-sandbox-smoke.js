'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { Worker } = require('node:worker_threads');
const { once } = require('node:events');

async function main() {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'node-sandbox-'));
  const filename = path.join(directory, 'fixture');
  try {
    await fs.writeFile(filename, 'sandbox io');
    assert.equal(await fs.readFile(filename, 'utf8'), 'sandbox io');

    for (const setting of [undefined, '0', '1']) {
      const environment = { ...process.env };
      if (setting === undefined) delete environment.UV_USE_IO_URING;
      else environment.UV_USE_IO_URING = setting;
      const child = spawnSync(process.execPath, ['-e', `
        require('node:fs/promises').readFile(process.argv[1], 'utf8')
          .then(value => process.stdout.write(value))
          .catch(error => { console.error(error); process.exitCode = 1; });
      `, filename], { env: environment, encoding: 'utf8', timeout: 10000 });
      assert.ifError(child.error);
      assert.equal(child.signal, null, child.stderr);
      assert.equal(child.status, 0, child.stderr);
      assert.equal(child.stdout, 'sandbox io');
    }

    const worker = new Worker(`
      const { parentPort, workerData } = require('node:worker_threads');
      require('node:fs/promises').readFile(workerData, 'utf8')
        .then(value => parentPort.postMessage(value));
    `, { eval: true, workerData: filename });
    const message = once(worker, 'message');
    const exit = once(worker, 'exit');
    assert.deepEqual(await message, ['sandbox io']);
    assert.deepEqual(await exit, [0]);
    console.log('PASS app sandbox: startup, async files, child processes, workers');
  } finally {
    await fs.rm(directory, { recursive: true, force: true });
  }
}

const timeout = setTimeout(() => {
  console.error('App sandbox smoke test timed out');
  process.exit(1);
}, 30000);
main().catch(error => {
  console.error(error);
  process.exitCode = 1;
}).finally(() => clearTimeout(timeout));
