#!/usr/bin/env bash

set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)

printf 'Running repository script tests\n\n'
count=0
while IFS= read -r -d '' test_file; do
	printf '\n%s\n' "${test_file#"$ROOT"/}"
	bash "$test_file"
	((count += 1))
done < <(find "$ROOT/tests/scripts" -maxdepth 1 -type f -name 'test-*.sh' -print0 | sort -z)

printf '\nAll %d test files passed.\n' "$count"
