# Node.js OHOS 补丁（v25.x）

[English](README.md) | 简体中文

以官方 **Node.js v25.9.0** 为基线，构建 OpenHarmony 的
ARM64、ARMv7 和 x86_64 三架构发行包（`release/25` 分支）。`v25.9.0` 是 Node.js
v25.x 系列的最终版本（上游已于 2026-06-01 EOL；如需现役 LTS 版本请使用 `main`
(`v26.x`)、`release/24` (`v24.x`) 或 `release/22` (`v22.x`)）。源码提交、补丁
SHA256、SDK 和 QEMU 镜像均固定在 [manifest.json](manifest.json)。

## 当前源码与发行状态

当前 `v25.9.0` 补丁包含 OHOS 三架构移植与下文应用沙箱适配，已通过源码重放（`check-source.py`）、
三架构 Docker 构建（`arm64`、`armv7a`、`x86_64`）与静态 ELF/ABI/npm 打包校验
（`manage.py verify`），归档保存在本地 `dist/v25.9.0/`。`v25.9.0` 尚未执行
QEMU 全系统运行套件与真实应用沙箱验收。

| 内容 | 位置 | 状态 |
|---|---|---|
| 当前适配源码与补丁 | `patch/`、`manifest.json` | `v25.9.0` + 沙箱适配，运行验证待完成 |
| 当前三架构发行归档 | `dist/v25.9.0/` | 已构建并完成静态校验（`arm64`、`armv7a`、`x86_64`），尚未运行验收 |
| 宿主夹具与传输控制检查 | [host-organization-checks.json](docs/test-results/host-organization-checks.json) | 宿主侧检查通过 |
| 源码、证据与归档清单 | [release-status.json](docs/test-results/release-status.json) | 记录实际补丁和二进制身份 |

运行 `python3 scripts/release-status.py` 检查本地产物状态；附加 `--require-current`
时，要求三架构发行包及运行证据均匹配当前补丁。正式发布门槛为
`python3 scripts/verify-release.py`。上传前请阅读[验证说明](docs/VALIDATION.zh-CN.md)
和[维护说明](docs/MAINTAINING.zh-CN.md)。

| 发行包 | Node 架构 | 系统平台 |
|---|---|---|
| `node-v25.9.0-openharmony-arm64.tar.gz` | `arm64` | `openharmony` |
| `node-v25.9.0-openharmony-armv7a.tar.gz` | `arm` | `openharmony` |
| `node-v25.9.0-openharmony-x86_64.tar.gz` | `x64` | `openharmony` |

每个归档包含 `node`、npm 11.12.1、npx、开发头文件、目标 `config.gypi`、
匹配的 SDK C++ 运行库、许可证、构建信息和可复用的补丁/脚本。上游 Node.js 25 默认**不**随包安装
Corepack。`process.platform` 返回 `openharmony`，保留 ICU、OpenSSL、SQLite、inspector、
工作线程、WebAssembly 和 TypeScript 类型擦除等默认功能（`v25.9.0` 默认关闭
`v8_enable_temporal_support`，无需 Rust 工具链）。遵循上游交叉编译默认行为，不嵌入 Node
启动快照和代码缓存；V8 快照保持启用。补丁按顺序覆盖核心移植、npm 适配、ARM V8 浮点 ABI
选择及测试环境适配。npm/npx 入口与安装后命令均使用 OHOS 的 `/system/bin/env`，可直接执行。

OHOS 应用沙箱可能对 `io_uring_setup` 直接发送 `SIGSYS`，而不是返回错误。
本移植沿用 libuv 已有的沙箱兼容路径，使用 epoll 和线程池。
当前 libuv（1.52.1）中 `UV_USE_IO_URING=0` 不能禁用 epoll 批处理，因此在编译时为 OHOS
选择兼容路径。
初始化 V8 前检测其代码分配器需要的匿名可执行内存权限；沙箱拒绝时输出警告并
启用 `--jitless`，允许时保留 JIT。解释器模式会降低性能，且无法使用 WebAssembly
及依赖它的 Node 内置 `fetch` HTTP 解析器。此回退不授予 JIT 权限，也不绕过系统策略。
请在实际使用 Node 的应用沙箱内运行 `node tests/app-sandbox-smoke.js`，检查启动、
异步文件读写、子进程和工作线程。模拟器或高权限设备 shell 的测试不能证明应用
沙箱允许相同的系统调用。

## 在设备上使用

传入匹配设备架构的归档，以下命令在 OHOS 设备上执行：

```sh
tar -xzf node-v25.9.0-openharmony-arm64.tar.gz
cd node-v25.9.0-openharmony-arm64
# 设备启用可执行文件签名检查时执行：
sh sign-installed.sh "$PWD"
. ./env.sh
node --version
npm --version
npx --version
node -p 'process.platform + " " + process.arch'
```

签名脚本使用设备 PATH 中真实的 `binary-sign-tool`，也可通过
`BINARY_SIGN_TOOL=/绝对路径` 指定。签名失败会直接失败。原生扩展需要为目标架构
单独构建，并遵循设备的签名/部署流程。

运行库通过 `$ORIGIN/../lib` 自动定位，发行目录可整体移动，无需设置
`LD_LIBRARY_PATH`。目标机须提供 OHOS 的 musl loader/libc。
`env.sh` 设置 PATH；设备 shell 的 HOME/TMPDIR 不可写时，自动选用发行目录下的
可写路径，兼容 HDC 默认 `HOME=/` 的环境。
同时设置 `npm_package_config_node_gyp_nodedir`，让 node-gyp 使用随包的目标头文件，保持 ARMv7
扩展与本移植版 libuv 的 ABI 一致。

## 复现构建

需要 Git、Python 3.11+、Docker、OHOS native SDK 和用于打包校验的宿主 LLVM
工具。本次使用 SDK 26.0.0.105 和 ARM64 Linux 构建容器；ARMv7 的 V8 宿主生成器
需要 Docker 的 binfmt/QEMU ARM32 执行能力。

```sh
python3 scripts/manage.py prepare
export OHOS_NATIVE_SDK=/绝对路径/openharmony/native
python3 scripts/manage.py build
```

使用 SSH 拉取官方仓库可指定：

```sh
python3 scripts/manage.py prepare --repository git@github.com:nodejs/node.git
```

`build --targets arm64` 可只构建某个架构，另支持 `armv7a` 和 `x86_64`；
`--jobs 4` 控制编译并发。三架构源码、配置和输出独立保存。归档与校验文件位于
`dist/v25.9.0/`，展开目录位于 `.work/v25.9.0/products/`。二进制、缓存、SDK 和系统镜像不纳入 Git。

已有精确版本的官方源码可执行：

```sh
python3 scripts/manage.py --source /path/to/node-v25.9.0 apply
```

构建与 ABI 说明见[中文构建说明](docs/BUILD.zh-CN.md) / [BUILD.md](docs/BUILD.md)，实际验证范围及边界见
[中文验证说明](docs/VALIDATION.zh-CN.md) / [VALIDATION.md](docs/VALIDATION.md)，仓库维护与贡献规范见
[维护说明](docs/MAINTAINING.zh-CN.md) / [MAINTAINING.md](docs/MAINTAINING.md) 与
[贡献指南](CONTRIBUTING.zh-CN.md) / [CONTRIBUTING.md](CONTRIBUTING.md)，源码及工具来源声明见
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。脚本不自动执行远端推送或发布。
