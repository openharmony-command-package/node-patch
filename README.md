# Node.js OHOS LTS Patch

English | [简体中文](README.zh-CN.md)

Build **Node.js v24.22.1 LTS (Krypton)** for OpenHarmony ARM64, ARMv7 and
x86_64. The official release tag, source commit, SDK version and QEMU images
are pinned in [manifest.json](manifest.json). v24.22.1 was the latest LTS on
2026-10-22, checked against the [official release index](https://nodejs.org/dist/index.json).

| Distribution | `process.arch` | OHOS loader |
|---|---|---|
| `node-v24.22.1-openharmony-arm64.tar.gz` | `arm64` | `/lib/ld-musl-aarch64.so.1` |
| `node-v24.22.1-openharmony-armv7a.tar.gz` | `arm` | `/lib/ld-musl-arm.so.1` |
| `node-v24.22.1-openharmony-x86_64.tar.gz` | `x64` | `/lib/ld-musl-x86_64.so.1` |

Each archive contains Node, npm 11.19.1, npx, Corepack 0.36.0, development headers, target
`config.gypi`, the matching SDK C++ runtime, upstream licenses, build identity
and this reusable port. `process.platform` reports `openharmony`. ICU, OpenSSL,
SQLite, inspector, workers, WebAssembly and TypeScript stripping keep the LTS
defaults. Cross compilation follows upstream's default of omitting the Node
startup snapshot/code cache; V8 snapshots remain enabled.
The ordered patches cover the core port, npm portability, ARM V8 floating-point
ABI selection and test environment integration. Entry points and newly installed
package bins use OHOS's `/system/bin/env`. Packaging also normalizes the
Corepack shims that `corepack enable` later links into PATH.

## Install on OHOS

Transfer and extract the archive matching the device, then run on the device:

```sh
tar -xzf node-v24.22.1-openharmony-arm64.tar.gz
cd node-v24.22.1-openharmony-arm64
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
Linux container driver. Docker must execute ARM32 host generators through
binfmt/QEMU for ARMv7.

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
Archives and SHA256 sidecars go to `dist/`; expanded trees go to
`.work/products/`. Generated files, SDKs and images are excluded from Git.

To apply the patch to an existing exact upstream checkout:

```sh
python3 scripts/manage.py --source /path/to/node-v24.22.1 apply
```

See [BUILD.md](docs/BUILD.md) for ABI details, packaging and patch maintenance,
and [VALIDATION.md](docs/VALIDATION.md) for actual runtime coverage and limits.
The [third-party notices](THIRD-PARTY-NOTICES.md) identify the reference port
and QEMU tooling. No repository or release is published by these scripts.
