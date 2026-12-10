#!/usr/bin/env bash

set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
# shellcheck source=./tests/lib/assertions.sh
source "$ROOT/tests/lib/assertions.sh"

fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
cat >"$fixture/LICENSE" <<'EOF'
MIT License

Copyright (c) 2023 Carlos Lurqui

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction.
EOF

bash "$ROOT/scripts/maintenance/license-year.sh" "$fixture" --year 2026
assert::file_contains "$fixture/LICENSE" 'Copyright (c) 2023-2026 Carlos Lurqui' 'preserves the first year and updates the end year'

bash "$ROOT/scripts/maintenance/license-year.sh" "$fixture" --year 2026
assert::file_contains "$fixture/LICENSE" 'Copyright (c) 2023-2026 Carlos Lurqui' 'is idempotent'

sed -i 's/2023-2026/2026-2027/' "$fixture/LICENSE"
bash "$ROOT/scripts/maintenance/license-year.sh" "$fixture" --year 2026
assert::file_contains "$fixture/LICENSE" 'Copyright (c) 2026 Carlos Lurqui' 'avoids a redundant current-year range'

sed -i 's/Copyright (c) 2026 Carlos Lurqui/Copyright (c) 2027 Carlos Lurqui/' "$fixture/LICENSE"
bash "$ROOT/scripts/maintenance/license-year.sh" "$fixture" --year 2026
assert::file_contains "$fixture/LICENSE" 'Copyright (c) 2026 Carlos Lurqui' 'corrects a future-dated year'

cat >>"$fixture/LICENSE" <<'EOF'
Copyright (c) 2019 Third Party
EOF
bash "$ROOT/scripts/maintenance/license-year.sh" "$fixture" --year 2026
assert::file_contains "$fixture/LICENSE" 'Copyright (c) 2019 Third Party' 'preserves other copyright holders'

printf 'MIT License\n' >"$fixture/NO-COPYRIGHT"
if bash "$ROOT/scripts/maintenance/license-year.sh" "$fixture" --file NO-COPYRIGHT --year 2026 >/dev/null 2>&1; then
	assert::fail 'rejects a license without the expected copyright line'
fi
assert::pass 'rejects a license without the expected copyright line'
