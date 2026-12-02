# Node.js OHOS Patch

English | [简体中文](README.zh-CN.md)

Build **Node.js v26.14.0 LTS (Lithium)** for OpenHarmony ARM64, ARMv7 and
x86_64 (`main` branch). The official release tag, source commit, SDK version
and QEMU images are pinned in [manifest.json](manifest.json). `v26.14.0` was
the latest v26.x Active LTS on 2026-12-01, checked against the
[official download page](https://nodejs.org/en/download).

## Maintained branches

| Branch | Node.js Version | Upstream Status | Notes |
|---|---|---|---|
| `main` | `v26.14.0` (Lithium) | Active LTS | Rust 1.90.0 / bundled Temporal enabled, native V8 14.6 `--mfloat-abi`, 4 patch layers (`arm_abi_patch: null`) |
| `release/25` | `v25.9.0` | End-of-Life (2026-06-01) | Final v25 release, no Rust/Temporal by default, 5 patch layers |
| `release/24` | `v24.23.0` (Krypton) | Active LTS | Includes Corepack 0.36.0, no Rust required, 5 patch layers |
| `release/22` | `v22.23.5` (Jod) | Maintenance LTS | Earliest OHOS major line, includes Corepack 0.36.0, no Rust required, 5 patch layers |

Archived distributions produced on this host are stored outside Git by version
under `dist/v<VERSION>/`.

## Current source and distributions (`v26.14.0`)

The `v26.14.0` patch set includes the OHOS three-architecture port and application-sandbox
compatibility fixes described below. It has passed independent source reproduction
(`check-source.py`, `71` files, idempotent), three-architecture Docker builds
(`arm64`, `armv7a`, `x86_64` with bundled Temporal via Rust 1.90.0), and static
ELF/ABI/npm packaging verification (`manage.py verify`), with archives stored
locally under `dist/v26.14.0/`. Full-system OHOS QEMU runtime suites and physical
application-sandbox execution have not been run for `v26.14.0`.

| Item | Location | Status |
|---|---|---|
| Current reusable source and patches | `patch/`, `manifest.json` | `v26.14.0` + sandbox adaptation; runtime validation pending |
| Current three-architecture archives | `dist/v26.14.0/` | Built and statically verified (`arm64`, `armv7a`, `x86_64`); runtime unverified |
| Host fixture & transport checks | [host-organization-checks.json](docs/test-results/host-organization-checks.json) | Host-only checks passed |
| Source/evidence/archive inventory | [release-status.json](docs/test-results/release-status.json) | Records exact patch and binary identities |

Run `python3 scripts/release-status.py` to refresh the local inventory.
`--require-current` also requires distribution archives and runtime evidence
for the current patch; the separate strict release gate remains
`python3 scripts/verify-release.py`. See [validation](docs/VALIDATION.md) and
[maintenance](docs/MAINTAINING.md) before preparing a certified upload.

| Distribution | `process.arch` | OHOS loader |
|---|---|---|
| `node-v26.14.0-openharmony-arm64.tar.gz` | `arm64` | `/lib/ld-musl-aarch64.so.1` |
| `node-v26.14.0-openharmony-armv7a.tar.gz` | `arm` | `/lib/ld-musl-arm.so.1` |
| `node-v26.14.0-openharmony-x86_64.tar.gz` | `x64` | `/lib/ld-musl-x86_64.so.1` |

Each archive contains Node, npm 11.21.3, npx, development headers, target
`config.gypi`, the matching SDK C++ runtime, upstream licenses, build identity
and this reusable port. Upstream Node.js 26 does **not** install Corepack by
default. `process.platform` reports `openharmony`. ICU, OpenSSL, SQLite,
Temporal (`v8_enable_temporal_support=1` built with Rust 1.90.0), inspector,
workers, WebAssembly and TypeScript stripping keep the LTS defaults. Cross
compilation follows upstream's default of omitting the Node startup
snapshot/code cache; V8 snapshots remain enabled.
The four ordered patches cover the core port, npm portability and test
environment integration (V8 14.6 natively handles `--mfloat-abi=softfp`, so no
separate ARM ABI backport patch is needed). Entry points and newly installed
package bins use OHOS's `/system/bin/env`.

OHOS application sandboxes can terminate `io_uring_setup` with `SIGSYS` instead
of returning an error. The port uses libuv's existing sandbox fallback to epoll
and worker threads. `UV_USE_IO_URING=0` alone does not disable epoll batching in
this libuv version, so this is selected at compile time for OHOS.
Before initializing V8, the port probes the anonymous executable-memory
permission used by its code allocator. If the sandbox rejects it, Node warns
and enables `--jitless`; otherwise JIT stays enabled. Interpreter mode reduces
performance and disables WebAssembly, including Node's built-in `fetch` HTTP
parser. It does not grant JIT permissions or bypass the device's policy.
Run `node tests/app-sandbox-smoke.js` inside the consuming application's sandbox
to check startup, asynchronous files, child processes and workers. An emulator
or a privileged device shell does not establish that the app's syscall policy
permits the same operations.

## Install on OHOS

Transfer and extract the archive matching the device, then run on the device:

```sh
tar -xzf node-v26.14.0-openharmony-arm64.tar.gz
cd node-v26.14.0-openharmony-arm64
# Required on devices enforcing executable signatures:
sh sign-installed.sh "$PWD"
. ./env.sh
node --version
npm --version
npx --version
node -p 'process.platform + " " + process.arch'
```

`sign-installed.sh` uses a real `binary-sign-tool` from the device's PATH;
`BINARY_SIGN_TOOL=/absolute/path` selects another location. It signs Node and
the bundled C++ runtime and fails if signing fails. Native addons need their
own target build and the device's normal signing/deployment process.

The bundled library is resolved with `$ORIGIN/../lib`, so installation is
relocatable and does not require setting `LD_LIBRARY_PATH`. The system OHOS
musl loader/libc remain prerequisites; these are OHOS binaries.
`env.sh` adds Node to PATH and chooses writable home/temp directories if the
device shell's defaults are unavailable (HDC may start with `HOME=/`).
It also points node-gyp at the packaged target headers through
`npm_package_config_node_gyp_nodedir`; ARMv7 addons use the port's matching libuv ABI.

## Reproduce

Prerequisites: Git, Python 3.11+, Docker, an OpenHarmony native SDK, and host
LLVM tools for packaging. The checked build uses SDK 26.0.0.105 and an ARM64
Linux container driver (`scripts/Dockerfile`, installing Clang/LLD 19 and
Rust 1.90.0 with `aarch64-unknown-linux-ohos`, `armv7-unknown-linux-ohos`,
`x86_64-unknown-linux-ohos`, and `armv7-unknown-linux-gnueabihf` targets).
Docker must execute ARM32 host generators through binfmt/QEMU for ARMv7.

```sh
python3 scripts/manage.py prepare
export OHOS_NATIVE_SDK=/absolute/path/to/openharmony/native
python3 scripts/manage.py build
```

For an SSH connection to the official repository:

```sh
python3 scripts/manage.py prepare --repository git@github.com:nodejs/node.git
```

Choose one target with `build --targets arm64` (also `armv7a`, `x86_64`), and
control compiler parallelism with `--jobs 4`. Builds have separate source and
output directories. `--skip-image` reuses the already built container.
Archives and SHA256 sidecars go to `dist/v26.14.0/`; expanded trees go to
`.work/v26.14.0/products/`. Generated files, SDKs and images are excluded from Git.

To apply the patch to an existing exact upstream checkout:

```sh
python3 scripts/manage.py --source /path/to/node-v26.14.0 apply
```

See [BUILD.md](docs/BUILD.md) / [中文构建说明](docs/BUILD.zh-CN.md) for ABI details, packaging and patch maintenance,
[VALIDATION.md](docs/VALIDATION.md) / [中文验证说明](docs/VALIDATION.zh-CN.md) for validation coverage and limits,
[MAINTAINING.md](docs/MAINTAINING.md) / [维护说明](docs/MAINTAINING.zh-CN.md) and
[CONTRIBUTING.md](CONTRIBUTING.md) / [贡献指南](CONTRIBUTING.zh-CN.md) for provenance and contribution rules,
and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for source and QEMU tooling attribution.
No repository or release is published automatically by these scripts.
