# Reproducible build and patch maintenance

English | [简体中文](BUILD.zh-CN.md) | [Usage](../README.md)

The current `v22.23.5` core patch targets **Node.js v22.23.5 (Jod LTS)** on
`release/22`, with application-sandbox compatibility and three-architecture built
distributions under `dist/v22.23.5/`. Check [validation status](VALIDATION.md)
before reusing or distributing artifacts.

The upstream baseline is the annotated official tag `v22.23.5`, peeled to
`60553651579ec33ca1aef9e1eedab2c3855f1f7e`. The patch is specific to this
release. `manage.py apply` checks both the source commit and patch SHA256,
and recognizes an already applied patch.
The ordered patch set has five separately hashed layers:

| Layer | Scope | Required validation after changes |
|---|---|---|
| `node-ohos-22.23.5.patch` | Core build, runtime ABI and initial test port | Rebuild and execute affected targets |
| `node-npm-ohos-22.23.5.patch` | npm bins, installer and integration test | Repackage and run npm/npx integration |
| `node-v8-arm-float-abi-22.23.5.patch` | ARM V8 generated-code ABI | Rebuild and execute ARMv7 |
| `node-test-ohos-22.23.5.patch` | Test environment and HDC transport | Rerun affected tests and transport controls |
| `node-test-tty-ohos-22.23.5.patch` | Test terminal flags, initial state and outer PTY echo | Rebuild test helpers and run pseudo-TTY tests |

The canonical prepared tree includes all layers. Independent build trees need
the ARM V8 layer only for ARMv7. Production binary, npm and test identities are
recorded separately so a test-only correction does not imply a new executable.

The reference development fork is `richerfu/node` at
`d61256d9b9ec59af37d1d8dd4079dbf4626c00da`. The v22 LTS patch backports its
build, ABI, and sandbox adaptations onto the `v22.23.5` C++17 codebase while
retaining v22 upstream implementations and excluding Rust/FFI/Perfetto features.

## Build layout

- `.work/v22.23.5/upstream/node`: pinned official checkout plus patch.
- `.work/v22.23.5/builds/ARCH/source`: independent source, configure state and `out/`.
- `.work/v22.23.5/logs`: command logs.
- `.work/v22.23.5/products`: expanded distributions.
- `dist/v22.23.5`: `.tar.gz`, `.sha256` and JSON artifact metadata.

The Docker driver uses Clang/LLD 19 with the SDK's sysroot, libc++ headers,
compiler-rt and CRT objects. Darwin SDK binaries are not executed in Linux.
The generated toolchain file is under each source tree's `out/ohos-toolchain/`.
Node.js `v22.23.5` (V8 12.4) compiles Node core, `ncrypto`, and V8 targets at
`-std=gnu++20` via `common_node.gypi` (updated in the core patch to include
`openharmony`), while `common.gypi` retains `-std=gnu++17` for external native
addons (`test/addons/common.gypi` also includes `openharmony`). The polyfill
headers under `deps/ohos-polyfill/` supply missing C++20 libc++ facilities and
remain guarded with `#if __cplusplus >= 202002L` so C++17 addons build cleanly.

ARMv7 target objects use `-mfloat-abi=softfp -mfpu=vfpv3`; the V8 snapshot
generator separately receives `--mfloat-abi=softfp`. Linux ARM32 host tools
retain their hard-float ABI. V8 12.4 in this LTS lacks that flag; the ARM layer
backports the explicit selection and per-assembler ABI state from the newer
V8 in the pinned reference checkout. This controls both embedded builtins and
runtime code generation. The configure helper compiles and executes a
32-bit host probe before accepting this configuration. OHOS's 64-bit `time_t`
is matched by the OHOS libuv (1.51.0) public time structures, including on ARMv7.

OpenSSL uses `/system/etc/openssl.cnf` by default and keeps explicit overrides.
The no-assembly OpenSSL configuration is enabled for all three targets.
Packaged executables use `$ORIGIN/../lib` to find the matching bundled
`libc++_shared.so`.

## Build and package

```sh
python3 scripts/manage.py prepare
python3 scripts/manage.py build --sdk /absolute/path/to/native --jobs 4
python3 scripts/manage.py build --sdk /absolute/path/to/native --targets armv7a --skip-image
```

The normal build runs `make` with all upstream default features, then uses
the upstream `tools/install.py` for the distribution layout, including npm 10.9.9,
npx, Corepack 0.36.0 and headers. Packaging normalizes all shipped Corepack entry
points, including those linked later by `corepack enable`. It removes debug
information, includes the runtime
and licenses, and records hashes in `BUILD-INFO.json`. ARM ELF class, machine,
soft-float PCS, runpath and required distribution files are inspected.

To package an existing single build tree:

```sh
python3 scripts/manage.py package --targets arm64 \
  --build-source /absolute/path/to/built/source --sdk /absolute/path/to/native
python3 scripts/manage.py verify --arch arm64 \
  --prefix .work/v22.23.5/products/node-v22.23.5-openharmony-arm64
```

Artifact hashes identify unsigned, stripped distribution files. Device
installation signing changes ELF bytes; runtime reports must retain the original
package identity and the QEMU image/profile identity.

## Update the patch

Edit only the pinned patched source. Include new files with `git add -N`.
Each layer's paths are listed under `patch/`. Export each layer against the
source state immediately preceding it; the test layer modifies the wrapper
introduced by the core layer, so it must not be exported against the bare tag.
Regenerate SHA256 sidecars and manifest identities, then run
`python3 scripts/check-source.py` to compare ordered application in an
independent exact checkout and verify idempotence.
Rebuild and rerun runtime validation when compiled code changes; installer/npm
changes require repackaging and package integration checks. Generated
configurations and binaries do not belong in the patch repository.

## Inspect release readiness

```sh
python3 scripts/release-status.py --output docs/test-results/release-status.json
python3 scripts/release-status.py --require-current
python3 scripts/verify-release.py
```

The first command inventories archives and compares saved evidence without
running the target binaries. The second rejects stale or missing distributions
and evidence. It does not replace the strict release verifier in the last
command. Only run that verifier after completing the required current-patch
full-system tests. Existing reports retain their original patch identity.

Use `--candidate-dist /path/to/candidates` to inventory additional candidate
directories. See [maintenance](MAINTAINING.md) for the repository layout and
provenance rules.
