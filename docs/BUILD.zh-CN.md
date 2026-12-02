# 构建与补丁维护

[English](BUILD.md) | 简体中文 | [使用说明](../README.zh-CN.md)

基线固定为官方 Node.js `v26.14.0`（Lithium Active LTS，`main` 分支），提交为
`193c052e408b17c35a6c867858c16bcdfe89f5da`。当前源码及 `dist/v26.14.0/`
三架构包包含应用沙箱适配及 Rust 驱动的内置 Temporal 支持，构建与分发前请先查看[验证说明](VALIDATION.zh-CN.md)。

## 前置依赖

需要 Git、Python 3.11+、Docker、OpenHarmony native SDK 和宿主 LLVM 工具。
SDK 固定为 `manifest.json` 中的 26.0.0.105 / API 26。构建容器（[scripts/Dockerfile](../scripts/Dockerfile)，镜像
`node-ohos-rust:1.90.0`）使用 ARM64 Linux、Clang/LLD 19、Rust 1.90.0（含
`aarch64-unknown-linux-ohos`、`armv7-unknown-linux-ohos`、`x86_64-unknown-linux-ohos` 和
`armv7-unknown-linux-gnueabihf` 四个目标）以及 SDK 的 sysroot、libc++、compiler-rt、CRT。
ARMv7 的 V8 宿主生成器需要 Docker 的 binfmt/QEMU ARM32 支持；构建配置会实际运行
32 位宿主探针，目标程序使用 softfp，宿主生成器保留 Linux hard-float ABI（Rust 宿主工具链通过
`CARGO_TARGET_ARMV7_UNKNOWN_LINUX_GNUEABIHF_LINKER=arm-linux-gnueabihf-gcc` 链接）。

## 源码与补丁

```sh
python3 scripts/manage.py prepare
python3 scripts/check-source.py
```

可用 `prepare --repository git@github.com:nodejs/node.git` 指定 SSH 地址。
对已有精确上游提交应用补丁：

```sh
python3 scripts/manage.py --source /path/to/node-v26.14.0 apply
```

四层补丁按顺序应用，各层 SHA256 和用途固定在 `manifest.json`（V8 14.6 已原生支持
`--mfloat-abi=softfp`，故无需独立的 `arm_abi_patch`）：

| 补丁 | 范围 | 修改后的验证 |
|---|---|---|
| `node-ohos-26.14.0.patch` | 核心构建、Rust/Temporal 三元组映射、ABI、运行时与沙箱兼容 | 重建并运行受影响架构 |
| `node-npm-ohos-26.14.0.patch` | npm 入口及安装命令 | 重包与 npm/npx 集成 |
| `node-test-ohos-26.14.0.patch` | 测试环境及 HDC 传输 | 对应测试及传输控制 |
| `node-test-tty-ohos-26.14.0.patch` | 终端辅助程序及 PTY 状态 | 重建辅助程序并运行 PTY 测试 |

`check-source.py` 在独立检出中重放补丁、核对清单内文件并验证重复应用。
它只证明源码可复现，不证明生成的程序已在 OHOS 或应用沙箱运行。

## 构建与打包

```sh
python3 scripts/manage.py build --sdk /absolute/path/to/native --jobs 4
python3 scripts/manage.py build --sdk /absolute/path/to/native --targets armv7a --skip-image
```

目标别名包括 `arm64`、`armv7a`、`x86_64`。构建树、输出与配置按架构独立保存。
Node/V8（V8 14.6、libuv 1.52.1）使用 C++20（`-std=gnu++20`），通过随上游打包的
`deps/crates` 离线 crate 与 Rust 1.90.0 默认启用 Temporal（`v8_enable_temporal_support=1`）；
默认不随包安装 Corepack。交叉编译按上游默认省略 Node 启动快照和代码缓存，V8 快照仍启用。
SDK libc++ 缺失的少量能力由随补丁的兼容头提供。

为现有构建树打包时，必须先确认二进制确实由当前生产补丁构建：

```sh
python3 scripts/manage.py package --targets arm64 \
  --build-source /absolute/path/to/built/source --sdk /absolute/path/to/native
python3 scripts/manage.py verify --arch arm64 \
  --prefix .work/v26.14.0/products/node-v26.14.0-openharmony-arm64
```

打包使用上游安装器，携带 npm 11.21.3 / npx、头文件、目标 `config.gypi`、
SDK C++ 运行库和许可证，并修正 OHOS 入口解释器。归档 SHA256 对应未在设备签名的发行文件；
设备签名后 ELF 字节会变化。签名、原生扩展和应用沙箱边界见 README。

## 目录与验收

| 目录 | 内容 |
|---|---|
| `.work/v26.14.0/upstream/node` | 固定上游提交及有序补丁 |
| `.work/v26.14.0/builds/ARCH/source` | 独立源码、配置和编译输出 |
| `.work/v26.14.0/products` | 展开发行目录 |
| `dist/v26.14.0` | 发行归档、校验文件和构建信息 |
| `artifacts` | 本地产物索引与待上传文件；不纳入 Git |

```sh
python3 scripts/release-status.py --output docs/test-results/release-status.json
python3 scripts/release-status.py --require-current
python3 scripts/verify-release.py
```

状态脚本只读检查归档和既有证据；`--require-current` 在发行包或运行记录不匹配当前
补丁时失败，不能替代最后一条严格验收命令。正式验收仍需要源码复现、三架构归档、
对应全系统运行报告、原生扩展及 PTY 测试。

维护补丁与规则见[维护说明](MAINTAINING.zh-CN.md)。
