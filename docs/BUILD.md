# Reproducible build and patch maintenance

The upstream baseline is the annotated official tag `v24.22.1`, peeled to
`ce7aaf1cee78b8cf0ce17364260535c418d3ed26`. The patch is specific to this
release. `manage.py apply` checks both the source commit and patch SHA256,
and recognizes an already applied patch.

The reference development fork is `richerfu/node` at
`d61256d9b9ec59af37d1d8dd4079dbf4626c00da`. The LTS patch migrates its build
and testing changes while retaining LTS source where upstream has already
fixed timeouts or uses a different implementation. It does not copy the
development branch's Rust/FFI/Perfetto features into LTS.

## Build layout

- `.work/upstream/node`: pinned official checkout plus patch.
- `.work/builds/ARCH/source`: independent source, configure state and `out/`.
- `.work/logs`: command logs.
- `.work/products`: expanded distributions.
- `dist`: `.tar.gz`, `.sha256` and JSON artifact metadata.

The Docker driver uses Clang/LLD 19 with the SDK's sysroot, libc++ headers,
compiler-rt and CRT objects. Darwin SDK binaries are not executed in Linux.
The generated toolchain file is under each source tree's `out/ohos-toolchain/`.
The Node/V8 language level remains C++20. A narrow compatibility header supplies
SDK libc++ facilities such as `atomic_ref` and `source_location`.

ARMv7 target objects use `-mfloat-abi=softfp -mfpu=vfpv3`; the V8 snapshot
generator separately receives `--mfloat-abi=softfp`. Linux ARM32 host tools
retain their hard-float ABI. The configure helper compiles and executes a
32-bit host probe before accepting this configuration. OHOS's 64-bit `time_t`
is matched by the OHOS libuv public time structures, including on ARMv7.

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
the upstream `tools/install.py` for the distribution layout, including npm,
npx and headers. Packaging removes debug information, includes the runtime
and licenses, and records hashes in `BUILD-INFO.json`. ARM ELF class, machine,
soft-float PCS, runpath and required distribution files are inspected.

To package an existing single build tree:

```sh
python3 scripts/manage.py package --targets arm64 \
  --build-source /absolute/path/to/built/source --sdk /absolute/path/to/native
python3 scripts/manage.py verify --arch arm64 \
  --prefix .work/products/node-v24.22.1-openharmony-arm64
```

Artifact hashes identify unsigned, stripped distribution files. Device
installation signing changes ELF bytes; runtime reports retain the original
package identity and the QEMU image/profile identity.

## Update the patch

Edit only the pinned patched source. Include new files with `git add -N`,
export `git diff --binary v24.22.1` to `patch/node-ohos-24.22.1.patch`, regenerate
the sidecar SHA256 and `manifest.json` patch hash, then verify application to
a clean exact source tree. Rebuild and rerun runtime validation whenever
runtime code changes. Generated configurations and binaries do not belong in
the patch repository.
