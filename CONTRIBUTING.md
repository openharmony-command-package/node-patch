# Contributing

English | [简体中文](CONTRIBUTING.zh-CN.md)

Usage and installation instructions are in [README.md](README.md). Detailed
build, ABI, and packaging notes are in [docs/BUILD.md](docs/BUILD.md),
validation scope and evidence are in [docs/VALIDATION.md](docs/VALIDATION.md),
and historical/provenance maintenance rules are in
[docs/MAINTAINING.md](docs/MAINTAINING.md).

## Repository layout

| Path | Contents |
|---|---|
| `manifest.json` | Pinned upstream Node.js v24.23.0 commit, OpenHarmony SDK, QEMU images, and ordered patch identities |
| `patch/` | Five ordered `.patch` layers, `.sha256` sidecars, and `*-source-paths.txt` manifests |
| `scripts/` | Source preparation, Docker build, packaging, inventory, QEMU automation, and strict verification scripts |
| `tests/` | Runtime, Corepack, npm, native addon, sandbox, architecture-selection, and HDC host-control fixtures |
| `docs/` | Bilingual guides (`BUILD`, `VALIDATION`, `MAINTAINING`) and source/QEMU test reports and logs (`test-results/`) |
| `.work/`, `dist/`, `artifacts/` | Version-scoped local upstream checkouts (`.work/v<VERSION>/`), build trees, QEMU disks, archives (`dist/v<VERSION>/`), and delivery inventories; ignored by Git |

## Modifying the patch

1. Run `python3 scripts/manage.py prepare` to check out the pinned Node.js
   `v24.23.0` commit (`77ab945455a12bfcef0b1dc6c4a0b1dc6c76cee5`) into
   `.work/v24.23.0/upstream/node` and apply all five ordered patch layers.
2. Edit files in `.work/v24.23.0/upstream/node`, registering any new files with
   `git add -N` so they are included in exported diffs.
3. Keep the five ordered patch layers cleanly separated and export each layer
   against the source state immediately preceding it:
   - `patch/node-ohos-24.23.0.patch` (`patch/source-paths.txt`)
   - `patch/node-npm-ohos-24.23.0.patch` (`patch/npm-source-paths.txt`)
   - `patch/node-v8-arm-float-abi-24.23.0.patch` (`patch/arm-abi-source-paths.txt`)
   - `patch/node-test-ohos-24.23.0.patch` (`patch/test-source-paths.txt`)
   - `patch/node-test-tty-ohos-24.23.0.patch` (`patch/tty-source-paths.txt`)
4. Regenerate each `.sha256` sidecar under `patch/` and update the matching
   hashes in [manifest.json](manifest.json).
5. Run `python3 scripts/check-source.py` to replay the ordered patch set on an
   independent official checkout, verify idempotence, and confirm all tracked
   paths match.
6. Rebuild affected targets, repackage archives, and rerun full-system QEMU and
   device validation before updating certification records.

## Preserving validation provenance

- Do **not** edit `patch/*`, [manifest.json](manifest.json),
  [scripts/manage.py](scripts/manage.py),
  [scripts/release-status.py](scripts/release-status.py),
  [scripts/verify-release.py](scripts/verify-release.py), core test fixtures
  ([tests/runtime-smoke.js](tests/runtime-smoke.js),
  [tests/corepack-smoke.js](tests/corepack-smoke.js),
  [tests/architecture-tests.txt](tests/architecture-tests.txt),
  [tests/app-sandbox-smoke.js](tests/app-sandbox-smoke.js)), or committed
  reports and compressed logs under `docs/test-results/` unless you are
  regenerating matching build and verification evidence.
- `python3 scripts/release-status.py` performs a read-only inventory comparing
  the current patch set, local `dist/` or candidate archives, and saved runtime
  evidence (`--require-current` fails when current-patch distributions or
  runtime evidence are incomplete).
- `python3 scripts/verify-release.py` is the strict release gate and enforces
  exact SHA-256 consistency across `manifest.json`, all five patch layers,
  packaged archives, embedded `BUILD-INFO.json` metadata, `ohos-port/`
  scripts, test fixtures, compressed TAP logs, and reports.

## Generated files and documentation

- Keep `.work/`, `dist/`, `artifacts/`, OpenHarmony SDKs, QEMU system disks,
  and device signing material out of Git. Release archives are published
  separately from the Git repository.
- Keep English and Simplified Chinese documentation (`README*.md`,
  `CONTRIBUTING*.md`, `docs/BUILD*.md`, `docs/VALIDATION*.md`,
  `docs/MAINTAINING*.md`) synchronized. Because `scripts/manage.py package`
  copies root READMEs, `docs/`, `patch/`, `scripts/`, and `tests/` into
  `ohos-port/`, documentation changes require repackaging before distributing
  new archives without misrepresenting existing binary test status.
