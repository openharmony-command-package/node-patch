# OHOS 验证状态

[English](VALIDATION.md) | 简体中文

## 当前 `v24.23.0` 补丁状态（`release/24` 分支）

当前 `v24.23.0` 核心补丁 SHA256：
`a18862a3c5524c2ec7fa5ae4b5246d432e759efde837faa9238f79ca3a5ecbc3`。
本版本将 OHOS 禁用 `io_uring` 路径、V8 初始化前的可执行内存探测与 `--jitless` 回退，以及三架构构建/ABI/npm/测试分层移植到 Node.js `v24.23.0`（`77ab945455a12bfcef0b1dc6c4a0b1dc6c76cee5`）。

| 检查 | 当前状态 |
|---|---|
| 两个独立官方 `v24.23.0` 检出的补丁重放 | 74 个文件一致，重复应用通过 |
| 三架构构建打包与静态校验（`manage.py verify`） | 已完成，归档位于 `dist/v24.23.0/`（`arm64`、`armv7a`、`x86_64`） |
| 应用沙箱与 HDC 宿主控制检查 | 宿主检查通过；不能替代 OHOS 运行验证 |
| 当前 `v24.23.0` 三架构全系统和应用沙箱运行 | 尚无验收记录 |

源码记录见 [source-reproduction.json](test-results/source-reproduction.json)，宿主检查见
[host-organization-checks.json](test-results/host-organization-checks.json)。

## 历史 `v24.22.1` 发行包记录

`docs/test-results/` 中的历史运行报告对应 2026-10-23 的 `v24.22.1` 核心补丁：
`b8b3dfe2696f467fa458786e086b486e9f35291e48187ce1d5e25a7b85ed983c`，不用于认证当前 `v24.23.0` 归档。
原仓库提交 `924f929` 的严格复核结果见[历史复核](test-results/historical-release-audit.json)。

| 架构 | 上游选择 | 通过 / 跳过 | 原生测试通过 / 跳过 | PTY |
|---|---|---|---|---|
| ARM64 | 完整默认套件，5555 项 | 5132 / 423 | 175 / 6 | 40 / 40 |
| ARMv7 | 架构选择，94 项 | 92 / 2 | 175 / 6 | 40 / 40 |
| x86_64 | 架构选择，95 项 | 93 / 2 | 175 / 6 | 40 / 40 |

这些结果只认证旧补丁。ARM64 汇总保留了初始失败和后续明确复测的证据；ARMv7/x86_64
不宣称执行了完整默认套件。每架构构建了 109 个原生夹具，并运行发行包的运行时、
npm/npx 和 Corepack smoke。日志、计数和环境细节保留在[英文验证记录](VALIDATION.md)。

当前 `summary.json` 仍是旧补丁的历史汇总；旧源码重放记录保存在
[history/2026-10-23](test-results/history/2026-10-23/source-reproduction.json)。
[release-status.json](test-results/release-status.json) 比较当前源码、发行包、候选包与运行证据，
避免仅凭某个 `status=passed` 就误判新补丁通过。

## 适用范围

历史运行发生在固定校验的完整 OHOS QEMU 中。ARM64 使用 HVF；ARMv7/x86_64 使用 TCG
及文档记录的私有 POSIX 镜像配置，不能据此认证 stock 图形服务。
真实设备、实际应用 UID/沙箱权限及新补丁的运行行为仍需相应环境验证。
原生扩展的构建和签名遵循目标设备的部署机制。

正式发布必须执行 `python3 scripts/verify-release.py`，不接受其他补丁的历史报告作为
当前补丁的认证。仅有构建、ELF 静态检查或宿主 smoke 不能替代该门槛。
