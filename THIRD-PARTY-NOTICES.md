# Source and tooling attribution

- Node.js v26.14.0 comes from <https://github.com/nodejs/node>, commit
  `193c052e408b17c35a6c867858c16bcdfe89f5da`. The repository [LICENSE](LICENSE)
  retains the upstream Node.js and bundled dependency notices.
- OHOS build/test adaptation references <https://github.com/richerfu/node>,
  commits `83ce825d6e9cacaaacfd615739e34a7c14c0ca0a` and
  `d61256d9b9ec59af37d1d8dd4079dbf4626c00da`.
- **Original repository additions**: The build, packaging, inventory, and
  QEMU verification scripts, bilingual documentation, and patch tooling in this
  repository are maintained by `richerfu` and the `openharmony-command-package`
  contributors.
- Repository layout and full-system QEMU helper reference
  <https://github.com/openharmony-command-package/go-patch> at commit
  `e44df79c6a749ec33204a98b16642b45ead13846`. `scripts/qemu.py` is adapted
  from its helper. The reference license is retained in
  [docs/GO-PATCH-LICENSE](docs/GO-PATCH-LICENSE).
- System image archives originate from <https://github.com/harmony-contrib/ohos-qemu>;
  fixed revisions/checksums are in `manifest.json`. Images are external
  validation dependencies and are not included in the Node archives.
- Packaged `libc++_shared.so` comes from OpenHarmony native SDK 26.0.0.105.
  The SDK's `NOTICE.txt` is retained as `OHOS-SDK-NOTICE.txt` in each archive.
  SDK headers, compilers, loaders and libc are separate dependencies.
- `tests/keys` contains public test-only Node.js fixture keys/certificates,
  copied from the exact upstream source under its license.

The real `binary-sign-tool` used for local full-system validation was built
by `go-patch` from pinned OpenHarmony hapsigner sources. It is a test/deployment
dependency and is not redistributed in the Node runtime archive.
