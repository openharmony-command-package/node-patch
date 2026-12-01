# 仓库维护

[English](MAINTAINING.md) | 简体中文 | [贡献指南](../CONTRIBUTING.zh-CN.md)

本仓库保存固定 Node.js LTS 的可复用 OHOS 适配。构建流程见
[构建说明](BUILD.zh-CN.md)，证据范围见[验证说明](VALIDATION.zh-CN.md)。

| 路径 | 内容 |
|---|---|
| `manifest.json` | 上游、SDK、QEMU 和有序补丁身份 |
| `patch/` | 补丁、SHA256 与各层源码路径清单 |
| `scripts/` | 源码准备、打包、状态审计和验证工具 |
| `tests/` | 运行时、包管理、扩展、沙箱及宿主控制夹具 |
| `docs/test-results/` | 与实际源码、二进制对应的验证记录 |
| `.work/`、`dist/`、`artifacts/` | 本地源码、构建、归档和交付索引，不纳入 Git |

整理前先保存已有未提交改动。修改生产行为时，基于固定上游源码修改相应补丁，
同步源码路径清单、SHA256 和 manifest，再用独立检出重放有序补丁。
改变后的二进制需要对应运行证据，不能复用旧报告认证。

历史报告保留原源码、二进制和日志身份；替换源码重放报告前，将旧记录存入 `history/`。
当前源码仍为候选时，`summary.json` 可以保留为旧版历史汇总。
用 `release-status.py` 比较身份，正式发布门槛始终是 `verify-release.py`。
某一份历史报告的 `status=passed` 不代表当前补丁已经通过。

同步维护中英文文档。打包会将 README 及 `docs/`、`patch/`、`scripts/`、`tests/`
复制到 `ohos-port/`，因此文档变化后需在上传前重包，并保持受测生产二进制内容。

不提交缓存、SDK、QEMU 磁盘、生成归档或设备签名材料。本仓库脚本不自动执行
远端推送、创建 tag 或发布 Release；二进制发行归档独立于 Git 仓库发布。
