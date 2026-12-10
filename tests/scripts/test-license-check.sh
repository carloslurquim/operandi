#!/usr/bin/env bash

set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
# shellcheck source=./tests/lib/assertions.sh
source "$ROOT/tests/lib/assertions.sh"

fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
cp "$ROOT/LICENSE" "$fixture/LICENSE"
bash "$ROOT/scripts/maintenance/license-check.sh" "$fixture" >/dev/null
assert::pass 'accepts the repository MIT license'

sed -i 's/Carlos Lurqui/Other Author/' "$fixture/LICENSE"
if bash "$ROOT/scripts/maintenance/license-check.sh" "$fixture" >/dev/null 2>&1; then
	assert::fail 'rejects a different copyright holder'
fi
assert::pass 'rejects a different copyright holder'
