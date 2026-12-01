# 贡献与维护指南

[English](CONTRIBUTING.md) | 简体中文

使用与安装说明见 [README.zh-CN.md](README.zh-CN.md)，构建与 ABI 细节见
[docs/BUILD.zh-CN.md](docs/BUILD.zh-CN.md)，验证范围与当前状态见
[docs/VALIDATION.zh-CN.md](docs/VALIDATION.zh-CN.md)，历史记录与仓库维护规则见
[docs/MAINTAINING.zh-CN.md](docs/MAINTAINING.zh-CN.md)。

## 仓库目录结构

| 路径 | 内容 |
|---|---|
| `manifest.json` | 固定的上游 Node.js v24.23.0 提交、OpenHarmony SDK、QEMU 镜像与有序补丁身份 |
| `patch/` | 五层有序 `.patch` 补丁、`.sha256` 校验文件及 `*-source-paths.txt` 源码路径清单 |
| `scripts/` | 源码准备、Docker 构建、打包、状态盘点、QEMU 自动化与严格发布校验脚本 |
| `tests/` | 运行时、Corepack、npm、原生扩展、沙箱、架构回归列表与 HDC 宿主控制夹具 |
| `docs/` | 中英文说明文档（`BUILD`、`VALIDATION`、`MAINTAINING`）及 `test-results/` 测试报告与日志 |
| `.work/`、`dist/`、`artifacts/` | 按版本隔离的本地源码检出（`.work/v<VERSION>/`）、构建树、QEMU 磁盘、归档包（`dist/v<VERSION>/`）与交付索引，由 Git 忽略 |

## 修改补丁

1. 运行 `python3 scripts/manage.py prepare`，将固定的官方 Node.js `v24.23.0`
   提交（`77ab945455a12bfcef0b1dc6c4a0b1dc6c76cee5`）检出到 `.work/v24.23.0/upstream/node`
   并按顺序应用五层补丁。
2. 在 `.work/v24.23.0/upstream/node` 中修改源码；新增文件请先执行 `git add -N`，确保导出补丁时包含新文件。
3. 保持五层补丁边界清晰，并基于每一层紧邻的前置源码状态分别导出：
   - `patch/node-ohos-24.23.0.patch`（`patch/source-paths.txt`）
   - `patch/node-npm-ohos-24.23.0.patch`（`patch/npm-source-paths.txt`）
   - `patch/node-v8-arm-float-abi-24.23.0.patch`（`patch/arm-abi-source-paths.txt`）
   - `patch/node-test-ohos-24.23.0.patch`（`patch/test-source-paths.txt`）
   - `patch/node-test-tty-ohos-24.23.0.patch`（`patch/tty-source-paths.txt`）
4. 重新生成 `patch/` 下对应的 `.sha256` 校验文件，并同步更新 [manifest.json](manifest.json)
   中的哈希记录。
5. 运行 `python3 scripts/check-source.py`，在独立官方检出上重放全部有序补丁、验证幂等性，
   并核对清单内全部文件字节一致。
6. 重新构建受影响架构、重新打包，并完成对应的全系统 QEMU 与设备验证后，再更新认证报告。

## 保留验证溯源

- 除非同步重新构建并生成匹配的全套验证证据，否则请**不要**修改 `patch/*`、
  [manifest.json](manifest.json)、[scripts/manage.py](scripts/manage.py)、
  [scripts/release-status.py](scripts/release-status.py)、
  [scripts/verify-release.py](scripts/verify-release.py)、核心测试夹具
  （[tests/runtime-smoke.js](tests/runtime-smoke.js)、
  [tests/corepack-smoke.js](tests/corepack-smoke.js)、
  [tests/architecture-tests.txt](tests/architecture-tests.txt)、
  [tests/app-sandbox-smoke.js](tests/app-sandbox-smoke.js)）以及
  `docs/test-results/` 下已提交的测试报告与压缩日志。
- `python3 scripts/release-status.py` 为只读盘点脚本，用于比对当前补丁集、本地 `dist/`
  或候选归档与已保存的运行证据（附加 `--require-current` 时，若当前补丁的发行归档或运行证据缺失则会失败）。
- `python3 scripts/verify-release.py` 为严格发布门槛，强制校验 `manifest.json`、五层补丁、
  发布归档、内置 `BUILD-INFO.json`、`ohos-port/` 脚本、测试夹具、压缩 TAP 日志与报告之间的 SHA-256 一致性。

## 生成文件与文档同步

- 不要将 `.work/`、`dist/`、`artifacts/`、OpenHarmony SDK、QEMU 磁盘镜像或设备签名材料提交到 Git；
  二进制发行包独立于 Git 仓库发布。
- 保持中英文文档（`README*.md`、`CONTRIBUTING*.md`、`docs/BUILD*.md`、
  `docs/VALIDATION*.md`、`docs/MAINTAINING*.md`）同步。由于 `scripts/manage.py package`
  会将根目录 README 以及 `docs/`、`patch/`、`scripts/`、`tests/` 复制进产物的 `ohos-port/`
  目录，更新文档后需在分发新归档前重新打包，同时不得改变或虚报既有二进制的测试认证状态。
