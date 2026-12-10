#!/usr/bin/env bash

set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)
# shellcheck source=./tests/lib/assertions.sh
source "$ROOT/tests/lib/assertions.sh"

fixture=$(mktemp -d)
trap 'rm -rf -- "$fixture"' EXIT
mkdir -p "$fixture/src" "$fixture/assets" "$fixture/public"
printf 'const value: number = 1;\n' >"$fixture/src/main.ts"
printf '# Example\n' >"$fixture/README.md"
printf 'export const page = true;\n' >"$fixture/src/page.tsx"
printf 'const ready = true;\n' >"$fixture/src/client.js"
printf '.page { display: grid; }\n' >"$fixture/src/style.scss"
printf '<!doctype html><title>Example</title>\n' >"$fixture/public/index.html"
printf '<svg></svg>\n' >"$fixture/assets/mark.svg"
printf '\x89PNG\r\n\x1a\n' >"$fixture/assets/mark.png"
printf 'ignored\n' >"$fixture/notes.unknownext"

output=$(bash "$ROOT/scripts/maintenance/gga.sh" "$fixture" --dry-run)
assert::contains "$output" '*.ts text' 'detects TypeScript files'
assert::contains "$output" '*.md text diff=markdown' 'detects Markdown files'
assert::contains "$output" '*.png binary' 'detects binary image extensions'
assert::contains "$output" '*.svg text' 'keeps SVG source editable as text'
assert::contains "$output" 'TypeScript JSX' 'classifies TSX source files'
assert::contains "$output" 'JavaScript' 'distinguishes JavaScript from TypeScript'
assert::contains "$output" 'SCSS' 'detects SCSS files'
assert::contains "$output" 'HTML' 'detects HTML files'
assert::not_contains "$output" '*.py ' 'does not add absent language rules'

bash "$ROOT/scripts/maintenance/gga.sh" "$fixture" --yes >/dev/null
assert::file_contains "$fixture/.gitattributes" '* text=auto eol=lf' 'writes default normalization rule'
assert::file_contains "$fixture/.gitattributes" '*.ts text' 'writes detected source rule'
assert::file_contains "$fixture/.gitattributes" '*.scss text' 'writes detected SCSS rule'

before=$(cat "$fixture/.gitattributes")
bash "$ROOT/scripts/maintenance/gga.sh" "$fixture" --yes >/dev/null
after=$(cat "$fixture/.gitattributes")
[[ "$before" == "$after" ]] || assert::fail 'generation is deterministic'
assert::pass 'generation is deterministic'

# Git-aware scans include staged and visible untracked files, but omit ignored assets.
git_fixture="$fixture/git-project"
mkdir -p "$git_fixture/src" "$git_fixture/node_modules"
printf 'src/ignored.py\nnode_modules/\n' >"$git_fixture/.gitignore"
printf 'print("tracked")\n' >"$git_fixture/src/main.py"
printf 'print("ignored")\n' >"$git_fixture/src/ignored.py"
printf 'generated\n' >"$git_fixture/node_modules/package.js"
git -C "$git_fixture" init -q
git -C "$git_fixture" add .gitignore src/main.py

git_output=$(bash "$ROOT/scripts/maintenance/gga.sh" "$git_fixture/src" --dry-run)
assert::contains "$git_output" "Project: $git_fixture" 'resolves a Git subdirectory to the repository root'
assert::contains "$git_output" '*.py text diff=python' 'detects tracked files in Git repositories'
assert::not_contains "$git_output" '*.js text' 'excludes ignored generated dependencies'
assert::contains "$git_output" 'Python' 'reports detected language counts'
