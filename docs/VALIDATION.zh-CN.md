# OHOS 验证状态

[English](VALIDATION.md) | 简体中文

## 当前 `v25.9.0` 补丁状态（`release/25` 分支）

当前 `v25.9.0` 核心补丁 SHA256：
`7d6cef96db518175321ead6a8f6d5a7d69b9c55b2fdc8c9bec8d0d8da51af794`。
本版本将 OHOS 禁用 `io_uring` 路径、libuv 64 位 `time_t`、V8 初始化前的可执行内存探测与 `--jitless` 回退，以及三架构构建/ABI/npm/测试分层移植到 Node.js `v25.9.0`（`9f5a2c929274d4ece400a5890582adc9ab779492`）。

| 检查 | 当前状态 |
|---|---|
| 独立官方 `v25.9.0` 检出的补丁重放 | 71 个文件一致，重复应用通过 |
| 三架构构建打包与静态校验（`manage.py verify`） | 已完成，归档位于 `dist/v25.9.0/`（`arm64`、`armv7a`、`x86_64`） |
| 应用沙箱与 HDC 宿主控制检查 | 宿主检查通过；不能替代 OHOS 运行验证 |
| 当前 `v25.9.0` 三架构全系统和应用沙箱运行 | 尚无验收记录（候选构建） |

源码记录见 [source-reproduction.json](test-results/source-reproduction.json)，宿主检查见
[host-organization-checks.json](test-results/host-organization-checks.json)，当前盘点状态见
[release-status.json](test-results/release-status.json)。

## 适用范围

`release-status.json` 将当前三架构归档准确标记为 `current-candidate`（状态为
`needs-build-and-runtime-validation`）。仅有构建完成与静态 ELF 校验不能替代
OHOS 全系统与真实应用 UID/沙箱权限验证。

正式发布必须完成对应的全系统 QEMU 测试并通过 `python3 scripts/verify-release.py`。
