#!/usr/bin/env bash

set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
# shellcheck source=./tests/lib/assertions.sh
source "$ROOT/tests/lib/assertions.sh"

fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
mkdir -p "$fixture"
printf '# Example project\n' >"$fixture/README.md"
cp "$ROOT/LICENSE" "$fixture/LICENSE"
printf '* text=auto eol=lf\n' >"$fixture/.gitattributes"
printf 'build/\n' >"$fixture/.gitignore"
printf 'root = true\n' >"$fixture/.editorconfig"

bash "$ROOT/scripts/maintenance/repo-check.sh" "$fixture" --skip-workflows >/dev/null 2>&1
assert::pass 'accepts a minimally complete repository'

printf '\n{{PROJECT_NAME}}\n' >>"$fixture/README.md"
if bash "$ROOT/scripts/maintenance/repo-check.sh" "$fixture" --skip-workflows >/dev/null 2>&1; then
	assert::fail 'rejects unresolved placeholders'
fi
assert::pass 'rejects unresolved placeholders'
