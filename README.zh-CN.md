# Node.js OHOS 补丁

[English](README.md) | 简体中文

以官方 **Node.js v26.14.0 LTS（Lithium）** 为基线，构建 OpenHarmony 的
ARM64、ARMv7 和 x86_64 三架构发行包（`main` 分支）。该版本在 2026-12-01 经官方页面确认为
v26.x 最新 Active LTS。源码提交、补丁 SHA256、SDK 和 QEMU 镜像均固定在 [manifest.json](manifest.json)。

## 维护分支列表

| 分支 | Node.js 版本 | 上游状态 | 说明 |
|---|---|---|---|
| `main` | `v26.14.0`（Lithium） | Active LTS | 含 Rust 1.90.0 / Temporal 支持、V8 14.6 原生 `--mfloat-abi`、四层补丁（无 `arm_abi_patch`） |
| `release/25` | `v25.9.0` | 已于 2026-06-01 EOL | v25 最终版本，默认不启用 Rust/Temporal，五层补丁 |
| `release/24` | `v24.23.0`（Krypton） | Active LTS | 含 Corepack 0.36.0，无需 Rust，五层补丁 |
| `release/22` | `v22.23.5`（Jod） | Maintenance LTS | 最早支持 OHOS 的主版本线，含 Corepack 0.36.0，无需 Rust，五层补丁 |

各版本本地构建归档统一保存在 Git 之外的 `dist/v<VERSION>/` 目录中。

## 当前源码与发行状态（`v26.14.0`）

当前 `v26.14.0` 补丁包含 OHOS 三架构移植与下文应用沙箱适配，已通过源码重放（`check-source.py`，
`71` 个文件一致，幂等）、三架构 Docker 构建（`arm64`、`armv7a`、`x86_64`，使用 Rust 1.90.0
启用内置 Temporal）与静态 ELF/ABI/npm 打包校验（`manage.py verify`），归档保存在本地 `dist/v26.14.0/`。
`v26.14.0` 尚未执行 QEMU 全系统运行套件与真实应用沙箱验收。

| 内容 | 位置 | 状态 |
|---|---|---|
| 当前适配源码与补丁 | `patch/`、`manifest.json` | `v26.14.0` + 沙箱适配，运行验证待完成 |
| 当前三架构发行归档 | `dist/v26.14.0/` | 已构建并完成静态校验（`arm64`、`armv7a`、`x86_64`），尚未运行验收 |
| 宿主夹具与传输控制检查 | [host-organization-checks.json](docs/test-results/host-organization-checks.json) | 宿主侧检查通过 |
| 源码、证据与归档清单 | [release-status.json](docs/test-results/release-status.json) | 记录实际补丁和二进制身份 |

运行 `python3 scripts/release-status.py` 检查本地产物状态；附加 `--require-current`
时，要求三架构发行包及运行证据均匹配当前补丁。正式发布门槛为
`python3 scripts/verify-release.py`。上传前请阅读[验证说明](docs/VALIDATION.zh-CN.md)
和[维护说明](docs/MAINTAINING.zh-CN.md)。

| 发行包 | Node 架构 | 系统平台 |
|---|---|---|
| `node-v26.14.0-openharmony-arm64.tar.gz` | `arm64` | `openharmony` |
| `node-v26.14.0-openharmony-armv7a.tar.gz` | `arm` | `openharmony` |
| `node-v26.14.0-openharmony-x86_64.tar.gz` | `x64` | `openharmony` |

每个归档包含 `node`、npm 11.21.3、npx、开发头文件、目标 `config.gypi`、
匹配的 SDK C++ 运行库、许可证、构建信息和可复用的补丁/脚本。上游 Node.js 26 默认**不**随包安装
Corepack。`process.platform` 返回 `openharmony`，保留 ICU、OpenSSL、SQLite、
Temporal（通过 Rust 1.90.0 编译 `deps/crates`，`v8_enable_temporal_support=1`）、inspector、
工作线程、WebAssembly 和 TypeScript 类型擦除等 LTS 默认功能。遵循上游交叉编译默认行为，
不嵌入 Node 启动快照和代码缓存；V8 快照保持启用。四层有序补丁覆盖核心移植、npm 适配
及测试环境适配（V8 14.6 已原生支持 `--mfloat-abi=softfp`，不再需要独立的 ARM ABI 回移植补丁）。
npm/npx 入口与安装后命令均使用 OHOS 的 `/system/bin/env`，可直接执行。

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
tar -xzf node-v26.14.0-openharmony-arm64.tar.gz
cd node-v26.14.0-openharmony-arm64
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
工具。本次使用 SDK 26.0.0.105 和 ARM64 Linux 构建容器（[scripts/Dockerfile](scripts/Dockerfile)，
安装 Clang/LLD 19 与 Rust 1.90.0，预装 `aarch64-unknown-linux-ohos`、
`armv7-unknown-linux-ohos`、`x86_64-unknown-linux-ohos` 及 `armv7-unknown-linux-gnueabihf`）；
ARMv7 的 V8 宿主生成器需要 Docker 的 binfmt/QEMU ARM32 执行能力。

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
`dist/v26.14.0/`，展开目录位于 `.work/v26.14.0/products/`。二进制、缓存、SDK 和系统镜像不纳入 Git。

已有精确版本的官方源码可执行：

```sh
python3 scripts/manage.py --source /path/to/node-v26.14.0 apply
```

构建与 ABI 说明见[中文构建说明](docs/BUILD.zh-CN.md) / [BUILD.md](docs/BUILD.md)，实际验证范围及边界见
[中文验证说明](docs/VALIDATION.zh-CN.md) / [VALIDATION.md](docs/VALIDATION.md)，仓库维护与贡献规范见
[维护说明](docs/MAINTAINING.zh-CN.md) / [MAINTAINING.md](docs/MAINTAINING.md) 与
[贡献指南](CONTRIBUTING.zh-CN.md) / [CONTRIBUTING.md](CONTRIBUTING.md)，源码及工具来源声明见
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。脚本不自动执行远端推送或发布。
