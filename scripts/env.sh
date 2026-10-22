# Source from the extracted distribution directory: . ./env.sh
# Or set NODE_HOME explicitly before sourcing this file.
NODE_HOME=${NODE_HOME:-$PWD}
if [ ! -x "$NODE_HOME/bin/node" ]; then
  echo 'Set NODE_HOME to the extracted Node distribution directory.' >&2
  return 1
fi
if [ -z "${HOME:-}" ] || [ ! -d "$HOME" ] || [ ! -w "$HOME" ]; then
  HOME="$NODE_HOME/var/home"
fi
if [ -z "${TMPDIR:-}" ] || [ ! -d "$TMPDIR" ] || [ ! -w "$TMPDIR" ]; then
  TMPDIR="$NODE_HOME/var/tmp"
fi
mkdir -p "$HOME" "$TMPDIR" || return 1
PATH="$NODE_HOME/bin:$PATH"
npm_package_config_node_gyp_nodedir=${npm_package_config_node_gyp_nodedir:-$NODE_HOME}
export NODE_HOME HOME TMPDIR PATH npm_package_config_node_gyp_nodedir
