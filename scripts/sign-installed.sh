#!/bin/sh
# Sign after extracting on an OHOS device that enforces executable signatures.
set -eu
prefix=${1:-$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)}
signer=${BINARY_SIGN_TOOL:-binary-sign-tool}
command -v "$signer" >/dev/null 2>&1 || {
  echo "binary-sign-tool is required; set BINARY_SIGN_TOOL to its path" >&2
  exit 1
}
for path in "$prefix/bin/node" "$prefix/lib/libc++_shared.so"; do
  test -f "$path"
  "$signer" sign -inFile "$path" -outFile "$path" -selfSign 1
  chmod 755 "$path"
done
