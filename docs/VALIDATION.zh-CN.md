# OHOS 验证状态

[English](VALIDATION.md) | 简体中文

## 当前 `v22.23.5` 补丁状态（`release/22` 分支）

当前 `v22.23.5` 核心补丁 SHA256：
`aa8fb320736bc6830975d9e6509a9b54b1936753f9c409c024392fe24fa43ed2`。
本版本将 OHOS 禁用 `io_uring` 路径、libuv 64 位 `time_t`、V8 初始化前的可执行内存探测与 `--jitless` 回退，以及三架构构建/ABI/npm/测试分层（含 `common_node.gypi` C++20 核心配置与 `common.gypi` C++17 扩展兼容）移植到 Node.js `v22.23.5`（`60553651579ec33ca1aef9e1eedab2c3855f1f7e`）。

| 检查 | 当前状态 |
|---|---|
| 独立官方 `v22.23.5` 检出的补丁重放 | 69 个文件一致，重复应用通过 |
| 三架构构建打包与静态校验（`manage.py verify`） | 已完成，归档位于 `dist/v22.23.5/`（`arm64`、`armv7a`、`x86_64`） |
| 应用沙箱与 HDC 宿主控制检查 | 宿主检查通过；不能替代 OHOS 运行验证 |
| 当前 `v22.23.5` 三架构全系统和应用沙箱运行 | 尚无验收记录（候选构建） |

源码记录见 [source-reproduction.json](test-results/source-reproduction.json)，宿主检查见
[host-organization-checks.json](test-results/host-organization-checks.json)，当前盘点状态见
[release-status.json](test-results/release-status.json)。

## 适用范围

`release-status.json` 将当前三架构归档准确标记为 `current-candidate`（状态为
`needs-build-and-runtime-validation`）。仅有构建完成与静态 ELF 校验不能替代
OHOS 全系统与真实应用 UID/沙箱权限验证。

正式发布必须完成对应的全系统 QEMU 测试并通过 `python3 scripts/verify-release.py`。
