#!/usr/bin/env bash

set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
# shellcheck source=./tests/lib/assertions.sh
source "$ROOT/tests/lib/assertions.sh"

fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
mkdir -p "$fixture/.github/workflows"
cat >"$fixture/.github/workflows/ci.yml" <<'EOF'
name: CI
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo "ok"
EOF

bash "$ROOT/scripts/maintenance/workflow-check.sh" "$fixture" >/dev/null
assert::pass 'accepts valid workflow YAML with the available parser'

cat >"$fixture/.github/workflows/broken.yml" <<'EOF'
name: Broken
jobs:
  test:
    runs-on: [ubuntu-latest
EOF
if bash "$ROOT/scripts/maintenance/workflow-check.sh" "$fixture" >/dev/null 2>&1; then
	assert::fail 'rejects invalid YAML'
fi
assert::pass 'rejects invalid YAML'
