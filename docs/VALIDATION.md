# OHOS validation

English | [简体中文](VALIDATION.zh-CN.md)

## Current patch status (`v24.23.0` on `release/24`)

The current `v24.23.0` core patch is
`a18862a3c5524c2ec7fa5ae4b5246d432e759efde837faa9238f79ca3a5ecbc3`.
It carries forward the OHOS `io_uring` sandbox fallback, executable-memory probe
with `--jitless` fallback, and all three-architecture build/ABI/npm/test layers
onto Node.js `v24.23.0` (`77ab945455a12bfcef0b1dc6c4a0b1dc6c76cee5`).

- Independent official checkout replay (`python3 scripts/check-source.py`): passed (`74` files, idempotent).
- Three-architecture Docker builds and packaging (`arm64`, `armv7a`, `x86_64`) into `dist/v24.23.0/` plus `manage.py verify`: passed.
- Host-only fixture and transport controls (`tests/app-sandbox-smoke.js`, `tests/test-hdc-wrapper.py`, `scripts/release-status.py`): passed.
- Full-system OHOS QEMU runtime suites and consuming-application sandbox execution have **not** been rerun on `v24.23.0`.

The tables and runtime reports below certify only the historical `2026-10-23`
`v24.22.1` core patch
`b8b3dfe2696f467fa458786e086b486e9f35291e48187ce1d5e25a7b85ed983c`.
They do not certify `v24.23.0`. See [historical audit](test-results/historical-release-audit.json),
[current inventory](test-results/release-status.json) and
[host checks](test-results/host-organization-checks.json).

The original `v24.22.1` source reproduction report is retained in
[history/2026-10-23](test-results/history/2026-10-23/source-reproduction.json).
The top-level `source-reproduction.json` now describes `v24.23.0`.

## Historical release evidence

The final archive checksums and package smoke reports are stored beside the
archives and in this patch repository, rather than embedded in their own
archives. The machine-readable reports under `test-results/` identify the exact Node
source, patch, binary and system image. A successful compilation alone is not
runtime certification. Only checks with saved successful reports count as
completed.

## Recorded upstream results

All registered cases in the selections below completed. Counts distinguish
passing cases from explicit platform/build skips.

| Node arch | Upstream selection and registered cases | Passed / skipped | Native registered: passed / skipped | TTY passed / registered |
|---|---|---|---|---|
| `arm64` | complete default suite: 5555 | 5132 / 423 | 181: 175 / 6 | 40 / 40 |
| `arm` | architecture selection: 94 | 92 / 2 | 181: 175 / 6 | 40 / 40 |
| `x64` | architecture selection: 95 | 93 / 2 | 181: 175 / 6 | 40 / 40 |

ARM64's default result combines the complete baseline and 16 explicit
rechecks after environment/helper corrections. The original 16 failures and
both evidence hashes remain in `upstream-arm64-validated-default.json`.
Each architecture also built 109 native fixtures. Final archive-level
runtime/npm/npx/Corepack evidence is kept in the external smoke reports and
`summary.json` after packaging.

## Runtime and package integration

`tests/runtime-smoke.js` checks LTS/platform identity, ARM floating point,
file I/O and post-Y2038 timestamps, OpenSSL/WebCrypto, gzip/Brotli/Zstandard,
full ICU and time zones, ESM, TypeScript, VM, WebAssembly, JIT arithmetic,
workers/Atomics, a target-built N-API addon, SQLite, DNS, TCP, UDP, HTTP/fetch
and HTTPS/TLS. The runner additionally exercises npm/npx versions, offline
package packing and installation, executable shims and lifecycle scripts.
Corepack checks its version, enables/disables all six npm/pnpm/yarn shims in
a temporary directory and directly executes them with an empty cache and
networking disabled. Package managers downloaded by Corepack are not bundled.

These run inside checksum-pinned full OHOS systems. ARM64 uses HVF on this
macOS ARM64 host; ARMv7 and x86_64 use TCG. Each instance has private disks,
ports and state. ARMv7 and x86_64 use the POSIX image profile: the private
foundation/graphic critical flags are disabled and those graphical services
are stopped because repeated graphical-service crashes trigger init's kernel
panic. The x86_64 failure was captured before any Node binary was installed.
This is a POSIX runtime test and does not certify stock desktop services.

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
The Node arch aliases and loader identities are documented in the README.

## Upstream tests and native fixtures

Build native test fixtures with the exact target configuration before
deploying them. The helper runs node-gyp on the build host, forces its
OpenHarmony generator flavor and cross builds the original fixture sources:

```sh
python3 tools/ohos/build-test-addons.py --arch arm64 --sdk /path/to/native \
  --config-gypi config.gypi -j4 test/addons test/js-native-api test/node-api test/sqlite
```

Then deploy the full tracked Node source/test tree and run its host-side driver:

```sh
python3 scripts/test-qemu.py --arch arm64 deploy-source
python3 scripts/test-qemu.py --arch arm64 upstream --jobs 4
python3 scripts/test-qemu.py --arch arm64 upstream --jobs 4 \
  --run-id native-r1 addons js-native-api node-api sqlite
```

ARM64 runs the complete upstream default selection. The ARMv7 and x86_64
TCG systems run the explicit 96-test selection in `tests/architecture-tests.txt`
and the complete native suites. All three architectures also run the complete
`pseudo-tty` suite with the SDK-built terminal helper. This exercises architecture-sensitive math,
crypto, time64, files, processes, networking/TLS/HTTP2, ICU, ESM/TypeScript,
V8 snapshots, WebAssembly, workers, SQLite, npm and the OHOS configuration.
The default x86_64 attempt was intentionally interrupted after 20 passing
cases; its partial report is retained and does not count as release coverage.

```sh
python3 scripts/test-qemu.py --arch x64 upstream --jobs 4 --timeout 600 \
  --run-id architecture-r1 --selection-file tests/architecture-tests.txt
```

`reconcile-tests.py` can combine a complete baseline with explicit rechecks
of failed/edited tests when only test-environment corrections are needed. It
preserves the original failure list, hashes both evidence reports/logs, checks
all variants, and requires the same runtime binary and production patch.
It never treats a partial baseline as complete coverage. Unedited TAP and
package logs are saved under `test-results/logs/` as deterministic gzip files;
`LOGS.json` records compressed and uncompressed SHA256 values.

For a custom build source use the global `--build-source /absolute/path`
option before the subcommand. The runner saves unedited test logs, preserves
target exit status and deploys target-side auxiliary executables. Test results
from another Node binary or an older patch do not establish current coverage.

The runner uses `TERM=xterm-256color` and excludes inherited IDE Node settings
from the test environment. Each test run has its own temporary root and
`NODE_COMMON_PORT` base. The outer host PTY disables duplicate echo, and the
guest starts with the same ONLCR setting as the upstream local PTY helper.
The `stty` helper reads the real kernel terminal flags. An inherited `TERM=dumb` reproduces eight REPL
failures even on the unmodified macOS host Node; the saved host control and
successful OHOS rechecks distinguish that environment issue from runtime code.
The loopback c-ares reverse check requires `/etc/hosts`, which these images
omit. It is skipped only when that OHOS prerequisite is absent. The directory
permission-denial test skips root, which legitimately bypasses those permissions.

The six native-suite skips on all three architectures cover three unavailable
OpenSSL engine fixtures, the Windows-only handle API, the OHOS
`RTLD_GLOBAL` cross-addon case and SEA addon injection. The saved TAP logs
contain each reason. SEA injection and cross-addon global symbol loading
remain outside this release's validated scope.

These QEMU checks cover the native/POSIX runtime. They do not replace physical
device, application sandbox or device-specific signing policy validation.
