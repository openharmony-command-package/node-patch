# Native ARM64 build driver; V8 ARMv7 generators run with binfmt/QEMU.
FROM arm64v8/debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
    ca-certificates clang-19 lld-19 llvm-19 make pkg-config python3 git \
    gcc-arm-linux-gnueabihf g++-arm-linux-gnueabihf \
    libc6-dev-armhf-cross libstdc++-14-dev-armhf-cross \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s /usr/bin/clang-19 /usr/local/bin/clang \
    && ln -s /usr/bin/clang++-19 /usr/local/bin/clang++ \
    && ln -s /usr/bin/ld.lld-19 /usr/local/bin/ld.lld \
    && ln -s /usr/bin/llvm-ar-19 /usr/local/bin/llvm-ar \
    && ln -s /usr/bin/llvm-ranlib-19 /usr/local/bin/llvm-ranlib \
    && ln -s /usr/bin/llvm-nm-19 /usr/local/bin/llvm-nm \
    && ln -s /usr/bin/llvm-strip-19 /usr/local/bin/llvm-strip \
    && ln -s /usr/bin/llvm-readelf-19 /usr/local/bin/llvm-readelf
ENV QEMU_LD_PREFIX=/usr/arm-linux-gnueabihf
WORKDIR /work
