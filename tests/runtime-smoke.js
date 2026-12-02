'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const zlib = require('node:zlib');
const http = require('node:http');
const https = require('node:https');
const net = require('node:net');
const dgram = require('node:dgram');
const dns = require('node:dns/promises');
const { spawnSync } = require('node:child_process');
const { Worker } = require('node:worker_threads');
const { once } = require('node:events');

const passed = [];
let completed = false;
process.once('beforeExit', () => {
  if (!completed && !process.exitCode) {
    console.error('runtime smoke ended before all checks completed');
    process.exitCode = 1;
  }
});
const temporary = fs.mkdtempSync(path.join(process.env.TMPDIR || os.tmpdir(), 'node-ohos-smoke-'));
function check(name, fn) {
  return Promise.resolve().then(fn).then(() => {
    passed.push(name);
    console.log('PASS', name);
  });
}
function child(args, options = {}) {
  const result = spawnSync(process.execPath, args, { encoding: 'utf8', ...options });
  assert.equal(result.status, 0, result.stderr || result.error?.message);
  assert.equal(result.signal, null);
  return result.stdout.trim();
}

async function main() {
  const manifestPath = path.resolve(__dirname, '../manifest.json');
  const manifest = fs.existsSync(manifestPath)
    ? JSON.parse(fs.readFileSync(manifestPath, 'utf8'))
    : null;
  const expectedVersion = process.env.OHOS_EXPECTED_NODE_VERSION ||
    (manifest ? `v${manifest.node.version}` : process.version);
  const expectedLts = Object.prototype.hasOwnProperty.call(process.env, 'OHOS_EXPECTED_NODE_LTS')
    ? (process.env.OHOS_EXPECTED_NODE_LTS || undefined)
    : (manifest ? (manifest.node.lts || undefined) : process.release.lts);
  await check('LTS identity and ARM floating-point ABI', () => {
    assert.equal(process.version, expectedVersion);
    assert.equal(process.release.lts, expectedLts);
    assert.equal(process.platform, 'openharmony');
    if (process.env.OHOS_EXPECTED_MODULES_VERSION) {
      assert.equal(process.versions.modules, process.env.OHOS_EXPECTED_MODULES_VERSION);
    } else {
      assert.match(process.versions.modules, /^\d+$/);
    }
    assert.ok(['arm64', 'arm', 'x64'].includes(process.arch));
    assert.equal(Math.pow(2, 16), 65536);
    assert.ok(Math.abs(Math.pow(1.5, 1.5) - 1.8371173070873836) < 1e-14);
    assert.equal(new Response().status, 200);
    assert.equal(child(['-p', 'process.arch']), process.arch);
  });
  await check('files, bigint stat and timestamps beyond Y2038', async () => {
    const filename = path.join(temporary, 'data');
    fs.writeFileSync(filename, 'OHOS Node.js');
    assert.equal(await fs.promises.readFile(filename, 'utf8'), 'OHOS Node.js');
    const seconds = 4102444800; // 2100-01-01: exposes 32-bit time truncation.
    fs.utimesSync(filename, seconds, seconds);
    assert.equal(fs.statSync(filename).mtimeMs, seconds * 1000);
    assert.equal(fs.statSync(filename, { bigint: true }).mtimeNs, BigInt(seconds) * 1000000000n);
    fs.renameSync(filename, filename + '.renamed');
    fs.unlinkSync(filename + '.renamed');
  });
  await check('OpenSSL hashing, signatures and WebCrypto', async () => {
    const expected = 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad';
    assert.equal(crypto.createHash('sha256').update('abc').digest('hex'), expected);
    assert.equal(Buffer.from(await crypto.webcrypto.subtle.digest('SHA-256', Buffer.from('abc'))).toString('hex'), expected);
    const { privateKey, publicKey } = crypto.generateKeyPairSync('ed25519');
    const input = Buffer.from('OHOS signatures');
    assert.ok(crypto.verify(null, input, publicKey, crypto.sign(null, input, privateKey)));
    assert.notEqual(crypto.randomBytes(32).toString('hex'), '00'.repeat(32));
  });
  await check('gzip, Brotli and Zstandard', () => {
    const input = Buffer.from('OHOS compression '.repeat(100));
    assert.deepEqual(zlib.gunzipSync(zlib.gzipSync(input)), input);
    assert.deepEqual(zlib.brotliDecompressSync(zlib.brotliCompressSync(input)), input);
    assert.deepEqual(zlib.zstdDecompressSync(zlib.zstdCompressSync(input)), input);
  });
  await check('full ICU, Chinese locale and time zones', () => {
    assert.equal(Intl.DateTimeFormat.supportedLocalesOf(['zh-CN', 'ar-EG']).length, 2);
    assert.equal(new Intl.DateTimeFormat('en', { timeZone: 'Asia/Shanghai', hour: 'numeric', hourCycle: 'h23' }).format(new Date(0)), '08');
    assert.equal([...new Intl.Segmenter('zh-CN').segment('你好')].length, 2);
  });
  await check('ESM, TypeScript stripping and VM execution', () => {
    assert.equal(child(['--input-type=module', '-e', 'console.log(await Promise.resolve(42))']), '42');
    assert.equal(child(['--input-type=module-typescript', '-e', 'const n: number = 42; console.log(n)']), '42');
    assert.equal(require('node:vm').runInNewContext('21 * 2'), 42);
  });
  await check('WebAssembly and JIT arithmetic', async () => {
    const bytes = Buffer.from('0061736d0100000001070160027f7f017f030201000707010361646400000a09010700200020016a0b', 'hex');
    const { instance } = await WebAssembly.instantiate(bytes);
    assert.equal(instance.exports.add(17, 25), 42);
    function hot(base, exponent) { return Math.pow(base, exponent); }
    const powers = [[1.5, 1.5, 1.8371173070873836],
                    [2, 0.25, 1.189207115002721], [2, 16, 65536]];
    for (let n = 0; n < 50000; n++) {
      const [base, exponent, expected] = powers[n % powers.length];
      assert.ok(Math.abs(hot(base, exponent) - expected) < 1e-14);
    }
  });
  await check('worker threads, Atomics and native addon loading', async () => {
    const addonPath = process.env.OHOS_TEST_ADDON;
    assert.ok(addonPath, 'OHOS_TEST_ADDON must name the matching native fixture');
    const addon = require(addonPath);
    assert.equal(addon.square(7), 49);
    assert.throws(() => addon.square('bad'), /expected one int32/);
    const worker = new Worker(`
      const { parentPort, workerData } = require('node:worker_threads');
      const addon = require(workerData.addon);
      const values = new Int32Array(workerData.shared);
      Atomics.store(values, 0, addon.square(9));
      parentPort.postMessage(Atomics.load(values, 0));
    `, { eval: true, workerData: { addon: addonPath, shared: new SharedArrayBuffer(4) } });
    const message = once(worker, 'message');
    const exited = once(worker, 'exit');
    assert.equal((await message)[0], 81);
    assert.equal((await exited)[0], 0);
  });
  await check('SQLite database and prepared statement', () => {
    const { DatabaseSync } = require('node:sqlite');
    const db = new DatabaseSync(path.join(temporary, 'test.db'));
    db.exec('CREATE TABLE example (value INTEGER)');
    db.prepare('INSERT INTO example VALUES (?)').run(42);
    assert.equal(db.prepare('SELECT value FROM example').get().value, 42);
    db.close();
  });
  await check('DNS lookup, c-ares resolution and TCP loopback', async () => {
    assert.ok((await dns.lookup('localhost')).address);
    const dnsServer = dgram.createSocket('udp4');
    dnsServer.on('message', (query, peer) => {
      let end = 12;
      while (query[end] !== 0) end += query[end] + 1;
      end += 5; // Root label, question type and class.
      const header = Buffer.alloc(12);
      header.writeUInt16BE(query.readUInt16BE(0), 0);
      header.writeUInt16BE(0x8180, 2);
      header.writeUInt16BE(1, 4);
      header.writeUInt16BE(1, 6);
      const answer = Buffer.from('c00c000100010000003c00047f00002a', 'hex');
      dnsServer.send(Buffer.concat([header, query.subarray(12, end), answer]),
                     peer.port, peer.address);
    });
    dnsServer.bind(0, '127.0.0.1');
    await once(dnsServer, 'listening');
    const resolver = new dns.Resolver({ timeout: 5000, tries: 1 });
    resolver.setServers([`127.0.0.1:${dnsServer.address().port}`]);
    try {
      assert.deepEqual(await resolver.resolve4('node-ohos.invalid'), ['127.0.0.42']);
    } finally {
      resolver.cancel();
      await new Promise(resolve => dnsServer.close(resolve));
    }
    const server = net.createServer(socket => socket.pipe(socket));
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    const client = net.connect(server.address().port, '127.0.0.1');
    client.end('OHOS TCP');
    let data = '';
    for await (const chunk of client) data += chunk;
    assert.equal(data, 'OHOS TCP');
    await new Promise(resolve => server.close(resolve));
  });
  await check('UDP loopback', async () => {
    const socket = dgram.createSocket('udp4');
    socket.bind(0, '127.0.0.1');
    await once(socket, 'listening');
    const message = once(socket, 'message');
    socket.send(Buffer.from('OHOS UDP'), socket.address().port, '127.0.0.1');
    assert.equal((await message)[0].toString(), 'OHOS UDP');
    socket.close();
  });
  await check('HTTP server and fetch', async () => {
    const server = http.createServer((request, response) => response.end('OHOS HTTP'));
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    try {
      assert.equal(await (await fetch(`http://127.0.0.1:${server.address().port}`)).text(), 'OHOS HTTP');
    } finally {
      server.closeAllConnections();
      await new Promise(resolve => server.close(resolve));
    }
  });
  await check('HTTPS and TLS handshake', async () => {
    const server = https.createServer({
      key: fs.readFileSync(path.join(__dirname, 'keys/key.pem')),
      cert: fs.readFileSync(path.join(__dirname, 'keys/cert.pem')),
    }, (request, response) => response.end('OHOS TLS'));
    server.listen(0, '127.0.0.1');
    await once(server, 'listening');
    try {
      const result = await new Promise((resolve, reject) => {
        https.get({ host: '127.0.0.1', port: server.address().port, rejectUnauthorized: false }, response => {
          let data = '';
          response.setEncoding('utf8');
          response.on('data', chunk => { data += chunk; });
          response.on('end', () => resolve(data));
        }).on('error', reject);
      });
      assert.equal(result, 'OHOS TLS');
    } finally {
      server.closeAllConnections();
      await new Promise(resolve => server.close(resolve));
    }
  });
  console.log(JSON.stringify({ status: 'passed', version: process.version,
    platform: process.platform, arch: process.arch, checks: passed,
    versions: process.versions }));
  completed = true;
}

main().catch(error => { console.error(error); process.exitCode = 1; }).finally(() => {
  fs.rmSync(temporary, { recursive: true, force: true });
});
