# Repository maintenance

English | [简体中文](MAINTAINING.zh-CN.md) | [Contributing](../CONTRIBUTING.md)

The repository holds the reusable OHOS port for the pinned Node.js LTS
baseline. Follow [BUILD.md](BUILD.md) for construction and
[VALIDATION.md](VALIDATION.md) for evidence and limits.

| Path | Purpose |
|---|---|
| `manifest.json` | Upstream, SDK, QEMU and ordered patch identities |
| `patch/` | Patch files, SHA256 sidecars and source-path lists |
| `scripts/` | Preparation, packaging, inventory and validation tools |
| `tests/` | Runtime, package, addon, sandbox and host-control fixtures |
| `docs/test-results/` | Reports bound to their exact source and binaries |
| `.work/`, `dist/`, `artifacts/` | Ignored local source, builds, archives and delivery inventories |

Preserve existing uncommitted work before reorganizing it. Change production
behavior only on the pinned source, update the appropriate patch/path list
and all checksum identities, then reproduce the ordered patch set in an
independent checkout. Do not certify a changed binary with an older report.

Reports retain their original source, binary and log identities. When replacing
a source reproduction report, preserve its predecessor under `history/`.
`summary.json` can remain historical while current source is a candidate;
use `release-status.py` to compare identities rather than treating an isolated
`status=passed` as current certification. The strict release gate remains
`verify-release.py`.

Keep English and Chinese guides consistent. Packaging copies README files and
the `docs/`, `patch/`, `scripts/` and `tests/` trees into `ohos-port/`, so
documentation changes require repackaging before upload. A documentation
repackage does not authorize replacing tested production binaries.

Do not commit build caches, SDKs, QEMU disks, generated archives or device
signing material. Scripts in this repository do not push commits, create
tags, or publish releases automatically; binary distribution archives are
published separately from the Git repository.
