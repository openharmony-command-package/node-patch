# OHOS validation

English | [简体中文](VALIDATION.zh-CN.md)

## Current patch status (`v22.23.5` on `release/22`)

The `v22.23.5` core patch SHA256 is
`aa8fb320736bc6830975d9e6509a9b54b1936753f9c409c024392fe24fa43ed2`.
It backports the OHOS three-architecture build/ABI/npm/test layers (including
C++20 `common_node.gypi` selection and C++17 `common.gypi` addon parity), the
libuv 64-bit `time_t` + `io_uring` sandbox fallback, and pre-V8 executable-memory
probing (`--jitless` fallback) onto Node.js `v22.23.5`
(`60553651579ec33ca1aef9e1eedab2c3855f1f7e`).

- Independent official checkout replay (`python3 scripts/check-source.py`): passed (`69` files, idempotent).
- Three-architecture Docker builds and packaging (`arm64`, `armv7a`, `x86_64`) into `dist/v22.23.5/` plus `manage.py verify`: passed.
- Host-only fixture and transport controls (`tests/app-sandbox-smoke.js`, `tests/test-hdc-wrapper.py`, `scripts/release-status.py`): passed.
- Full-system OHOS QEMU runtime suites and consuming-application sandbox execution have **not** been run on `v22.23.5`.

See [source reproduction](test-results/source-reproduction.json),
[current inventory](test-results/release-status.json), and
[host checks](test-results/host-organization-checks.json).
`release-status.json` intentionally classifies the `v22.23.5` archives as
`current-candidate` (`needs-build-and-runtime-validation`) until full-system
QEMU runtime suites are completed for `v22.23.5`. A successful compilation or
static ELF verification alone is not runtime certification.

## Runtime and package smoke scope

`tests/runtime-smoke.js` checks LTS/platform identity, ARM floating point,
file I/O and post-Y2038 timestamps, OpenSSL/WebCrypto, gzip/Brotli/Zstandard,
full ICU and time zones, ESM, TypeScript, VM, WebAssembly, JIT arithmetic,
workers/Atomics, a target-built N-API addon, SQLite, DNS, TCP, UDP, HTTP/fetch
and HTTPS/TLS. The test runner additionally exercises npm 10.9.9 / npx versions,
offline package packing and installation, executable shims and lifecycle scripts.
`tests/corepack-smoke.js` checks Corepack 0.36.0, enables/disables all six
npm/pnpm/yarn shims in a temporary directory, and directly executes them with an
empty cache and networking disabled.

## Reproduce full-system checks

```sh
python3 scripts/qemu.py --arch arm64 --port 5581 --server 18781 \
  --memory-mib 6144 --userdata-gib 12 --packages /path/to/qemu-archives boot
python3 scripts/test-qemu.py --arch arm64 provision \
  --sdk /path/to/native --signer /path/to/real/arm64/binary-sign-tool
python3 scripts/test-qemu.py --arch arm64 smoke
```

For ARMv7 use QEMU architecture `armv7a`, port 5582, memory 3072,
`--profile posix --vnc-display 82`, and test architecture `arm`.
For x64 use QEMU architecture `x86_64`, port 5583, `--profile posix`, and test architecture `x64`.
Native test fixtures can be built with:

```sh
python3 tools/ohos/build-test-addons.py --arch arm64 --sdk /path/to/native \
  --config-gypi config.gypi -j4 test/addons test/js-native-api test/node-api test/sqlite
```

These QEMU checks cover the native/POSIX runtime. They do not replace physical
device, application sandbox or device-specific signing policy validation.
Formal release certification requires `python3 scripts/verify-release.py` to pass.
