# Node.js OHOS LTS 补丁

[English](README.md) | 简体中文

以官方 **Node.js v24.22.1 LTS（Krypton）** 为基线，构建 OpenHarmony 的
ARM64、ARMv7 和 x86_64 三架构发行包。该版本在 2026-10-22 经官方发布索引确认为
最新 LTS。源码提交、补丁 SHA256、SDK 和 QEMU 镜像均固定在 [manifest.json](manifest.json)。

| 发行包 | Node 架构 | 系统平台 |
|---|---|---|
| `node-v24.22.1-openharmony-arm64.tar.gz` | `arm64` | `openharmony` |
| `node-v24.22.1-openharmony-armv7a.tar.gz` | `arm` | `openharmony` |
| `node-v24.22.1-openharmony-x86_64.tar.gz` | `x64` | `openharmony` |

每个归档包含 `node`、npm 11.19.1、npx、Corepack 0.36.0、开发头文件、目标 `config.gypi`、
匹配的 SDK C++ 运行库、许可证、构建信息和可复用的补丁/脚本。保留 ICU、OpenSSL、
SQLite、inspector、工作线程、WebAssembly 和 TypeScript 类型擦除等 LTS 默认功能。
遵循上游交叉编译默认行为，不嵌入 Node 启动快照和代码缓存；V8 快照保持启用。
补丁按顺序覆盖核心移植、npm 适配、ARM V8 浮点 ABI 选择及测试环境适配。
npm/npx 入口、安装后命令以及 Corepack 后续启用的入口均使用 OHOS 的
`/system/bin/env`，可直接执行。

## 在设备上使用

传入匹配设备架构的归档，以下命令在 OHOS 设备上执行：

```sh
tar -xzf node-v24.22.1-openharmony-arm64.tar.gz
cd node-v24.22.1-openharmony-arm64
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
`dist/`，展开目录位于 `.work/products/`。二进制、缓存、SDK 和系统镜像不纳入 Git。

已有精确版本的官方源码可执行：

```sh
python3 scripts/manage.py --source /path/to/node-v24.22.1 apply
```

构建与 ABI 说明见 [BUILD.md](docs/BUILD.md)，实际验证范围及边界见
[VALIDATION.md](docs/VALIDATION.md)。脚本不执行远端推送或发布。
