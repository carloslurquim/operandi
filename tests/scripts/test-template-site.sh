#!/usr/bin/env bash

set -Eeuo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
SITE_DIR="$ROOT/template-site"

if [[ ! -d "$SITE_DIR" ]]; then
	printf 'Skipping template-site checks: this derived repository removed the site.\n'
	exit 0
fi

for required_file in \
	index.html \
	assets/site.css \
	assets/site.js \
	package.json \
	package-lock.json \
	tests/site.test.mjs; do
	[[ -f "$SITE_DIR/$required_file" ]] || {
		printf 'Missing documentation-site file: %s\n' "$required_file" >&2
		exit 1
	}
done

grep -Fq "const OWNER = 'carloslurquim';" "$SITE_DIR/assets/site.js"
grep -Fq "const REPOSITORY = 'template';" "$SITE_DIR/assets/site.js"
grep -Fq 'api.github.com' "$SITE_DIR/assets/site.js"
grep -Fq 'docs/es' "$SITE_DIR/assets/site.js"

printf 'Documentation-site structure checks passed.\n'
