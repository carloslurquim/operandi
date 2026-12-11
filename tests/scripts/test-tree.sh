#!/usr/bin/env bash

set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
# shellcheck source=./tests/lib/assertions.sh
source "$ROOT/tests/lib/assertions.sh"

fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
mkdir -p "$fixture/src/nested" "$fixture/.hidden"
printf 'source\n' >"$fixture/src/main.rs"
printf 'nested\n' >"$fixture/src/nested/module.rs"
printf 'hidden\n' >"$fixture/.hidden/secret.txt"

output=$(bash "$ROOT/scripts/development/tree.sh" "$fixture" --depth 2)
assert::contains "$output" 'src/' 'lists visible directories'
assert::contains "$output" 'main.rs' 'lists files within the requested depth'
assert::not_contains "$output" 'secret.txt' 'hides dot-directories by default'

all_output=$(bash "$ROOT/scripts/development/tree.sh" "$fixture" --all --depth 3)
assert::contains "$all_output" 'secret.txt' 'includes hidden files with --all'
