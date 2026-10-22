# OHOS validation

The machine-readable reports under `test-results/` identify the exact Node
source, patch, binary and system image. A successful compilation alone is not
runtime certification. Only checks with saved successful reports count as
completed.

## Runtime and package integration

`tests/runtime-smoke.js` checks LTS/platform identity, ARM floating point,
file I/O and post-Y2038 timestamps, OpenSSL/WebCrypto, gzip/Brotli/Zstandard,
full ICU and time zones, ESM, TypeScript, VM, WebAssembly, JIT arithmetic,
workers/Atomics, a target-built N-API addon, SQLite, DNS, TCP, UDP, HTTP/fetch
and HTTPS/TLS. The runner additionally exercises npm/npx versions, offline
package packing and installation, executable shims and lifecycle scripts.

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

For a custom build source use the global `--build-source /absolute/path`
option before the subcommand. The runner saves unedited test logs, preserves
target exit status and deploys target-side auxiliary executables. Test results
from another Node binary or an older patch do not establish current coverage.

These QEMU checks cover the native/POSIX runtime. They do not replace physical
device, application sandbox or device-specific signing policy validation.
