# Native ARM64 build driver with Rust 1.90.0; V8 ARMv7 generators run with binfmt/QEMU.
FROM arm64v8/debian:trixie-slim

ARG RUST_VERSION=1.90.0

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
    ca-certificates clang-19 curl git lld-19 llvm-19 make pkg-config python3 \
    gcc-arm-linux-gnueabihf g++-arm-linux-gnueabihf \
    libc6-dev-armhf-cross libstdc++-14-dev-armhf-cross \
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/bin/clang-19 /usr/local/bin/clang \
    && ln -sf /usr/bin/clang++-19 /usr/local/bin/clang++ \
    && ln -sf /usr/bin/lld-19 /usr/local/bin/lld \
    && ln -sf /usr/bin/ld.lld-19 /usr/local/bin/ld.lld \
    && ln -sf /usr/bin/llvm-ar-19 /usr/local/bin/llvm-ar \
    && ln -sf /usr/bin/llvm-ranlib-19 /usr/local/bin/llvm-ranlib \
    && ln -sf /usr/bin/llvm-nm-19 /usr/local/bin/llvm-nm \
    && ln -sf /usr/bin/llvm-strip-19 /usr/local/bin/llvm-strip \
    && ln -sf /usr/bin/llvm-readelf-19 /usr/local/bin/llvm-readelf \
    && ln -sf /usr/local/bin/clang /usr/local/bin/cc \
    && ln -sf /usr/local/bin/clang++ /usr/local/bin/c++

ENV CARGO_HOME=/opt/rust/cargo
ENV RUSTUP_HOME=/opt/rust/rustup
ENV QEMU_LD_PREFIX=/usr/arm-linux-gnueabihf
ENV PATH=/opt/rust/cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \
      | sh -s -- -y --profile minimal --default-toolchain "${RUST_VERSION}" \
    && rustup target add \
       aarch64-unknown-linux-ohos \
       armv7-unknown-linux-ohos \
       x86_64-unknown-linux-ohos \
       armv7-unknown-linux-gnueabihf \
    && rustc -vV && rustup target list --installed

WORKDIR /work
