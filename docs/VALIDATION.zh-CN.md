# OHOS 验证状态

[English](VALIDATION.md) | 简体中文

## 当前 `v26.14.0` 补丁状态（`main` 分支）

当前 `v26.14.0` 核心补丁 SHA256：
`abe5593536280fd08e8449879f6a48b621c82691d3c193ddb9587424de9f79bd`。
本版本将 OHOS 禁用 `io_uring` 路径、libuv 64 位 `time_t`、V8 初始化前的可执行内存探测与 `--jitless` 回退，以及三架构构建/Rust Temporal 交叉目标/npm/测试分层移植到 Node.js `v26.14.0`（`193c052e408b17c35a6c867858c16bcdfe89f5da`）。

| 检查 | 当前状态 |
|---|---|
| 独立官方 `v26.14.0` 检出的补丁重放 | 71 个文件一致，重复应用通过 |
| 三架构构建打包与静态校验（`manage.py verify`，`v8_enable_temporal_support=1`） | 已完成，归档位于 `dist/v26.14.0/`（`arm64`、`armv7a`、`x86_64`） |
| 应用沙箱与 HDC 宿主控制检查 | 宿主检查通过；不能替代 OHOS 运行验证 |
| 当前 `v26.14.0` 三架构全系统和应用沙箱运行 | 尚无验收记录（候选构建） |

源码记录见 [source-reproduction.json](test-results/source-reproduction.json)，宿主检查见
[host-organization-checks.json](test-results/host-organization-checks.json)，当前盘点状态见
[release-status.json](test-results/release-status.json)。

## 适用范围

`release-status.json` 将当前三架构归档准确标记为 `current-candidate`（状态为
`needs-build-and-runtime-validation`）。仅有构建完成与静态 ELF 校验不能替代
OHOS 全系统与真实应用 UID/沙箱权限验证。

正式发布必须完成对应的全系统 QEMU 测试并通过 `python3 scripts/verify-release.py`。
