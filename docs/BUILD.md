# Reproducible build and patch maintenance

English | [简体中文](BUILD.zh-CN.md) | [Usage](../README.md)

The current `v26.14.0` core patch targets **Node.js v26.14.0 (Lithium LTS)** on
`main`, with application-sandbox compatibility, Rust-backed bundled Temporal
support, and three-architecture built distributions under `dist/v26.14.0/`.
Check [validation status](VALIDATION.md) before reusing or distributing artifacts.

The upstream baseline is the annotated official tag `v26.14.0`, peeled to
`193c052e408b17c35a6c867858c16bcdfe89f5da`. The patch is specific to this
release. `manage.py apply` checks both the source commit and patch SHA256,
and recognizes an already applied patch.
The ordered patch set has four separately hashed layers:

| Layer | Scope | Required validation after changes |
|---|---|---|
| `node-ohos-26.14.0.patch` | Core build, Rust/Temporal cross-targets, runtime ABI and initial test port | Rebuild and execute affected targets |
| `node-npm-ohos-26.14.0.patch` | npm bins, installer and integration test | Repackage and run npm/npx integration |
| `node-test-ohos-26.14.0.patch` | Test environment and HDC transport | Rerun affected tests and transport controls |
| `node-test-tty-ohos-26.14.0.patch` | Test terminal flags, initial state and outer PTY echo | Rebuild test helpers and run pseudo-TTY tests |

Production binary, npm and test identities are recorded separately so a test-only
correction does not imply a new executable. V8 14.6 natively implements
`--mfloat-abi=softfp`, so no separate `arm_abi_patch` is needed on `v26.x`.

The reference development fork is `richerfu/node` at
`d61256d9b9ec59af37d1d8dd4079dbf4626c00da`. The `v26.14.0` patch adapts its
build, sandbox, OHOS Rust triple mapping, and test helpers onto Node.js 26.

## Build layout

- `.work/v26.14.0/upstream/node`: pinned official checkout plus patch.
- `.work/v26.14.0/builds/ARCH/source`: independent source, configure state and `out/`.
- `.work/v26.14.0/logs`: command logs.
- `.work/v26.14.0/products`: expanded distributions.
- `dist/v26.14.0`: `.tar.gz`, `.sha256` and JSON artifact metadata.

The Docker driver (`scripts/Dockerfile`, `node-ohos-rust:1.90.0`) uses Clang/LLD
19 with the SDK's sysroot, libc++ headers, compiler-rt and CRT objects, plus
Rust 1.90.0 with vendored offline crates (`deps/crates`) for Temporal
(`v8_enable_temporal_support=1`). `rustup` installs `aarch64-unknown-linux-ohos`,
`armv7-unknown-linux-ohos`, `x86_64-unknown-linux-ohos`, and
`armv7-unknown-linux-gnueabihf`. For ARMv7, `configure.py` maps host/target
Rust triples cleanly and `manage.py build` passes
`CARGO_TARGET_ARMV7_UNKNOWN_LINUX_GNUEABIHF_LINKER=arm-linux-gnueabihf-gcc`.
Darwin SDK binaries are not executed in Linux.
The generated toolchain file is under each source tree's `out/ohos-toolchain/`.
The Node/V8 language level is C++20 (`-std=gnu++20`). A narrow compatibility header
supplies SDK libc++ facilities such as `atomic_ref` and `source_location`.

ARMv7 target objects use `-mfloat-abi=softfp -mfpu=vfpv3`; the V8 snapshot
generator separately receives `--mfloat-abi=softfp` via V8 14.6's native
flag. Linux ARM32 host tools retain their hard-float ABI. The configure helper
compiles and executes a 32-bit host probe before accepting this configuration.
OHOS's 64-bit `time_t` is matched by the OHOS libuv (1.52.1) public time
structures, including on ARMv7.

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
the upstream `tools/install.py` for the distribution layout, including npm 11.21.3,
npx and headers (Corepack is not bundled by upstream Node 26). It removes debug
information, includes the runtime and licenses, and records hashes in `BUILD-INFO.json`.
ARM ELF class, machine, soft-float PCS, runpath and required distribution files are inspected.

To package an existing single build tree:

```sh
python3 scripts/manage.py package --targets arm64 \
  --build-source /absolute/path/to/built/source --sdk /absolute/path/to/native
python3 scripts/manage.py verify --arch arm64 \
  --prefix .work/v26.14.0/products/node-v26.14.0-openharmony-arm64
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
