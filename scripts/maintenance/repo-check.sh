#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=./scripts/lib/common.sh
source "$SCRIPT_DIR/../lib/common.sh"

usage() {
	cat <<'EOF'
Usage: repo-check.sh [PROJECT_DIR] [OPTIONS]

Options:
  --skip-workflows  Do not inspect .github/workflows/
  -h, --help        Show this help

Checks required repository files, placeholders, shell syntax, license metadata,
SVG XML and Git whitespace. Optional tools are reported when unavailable.
EOF
}

project_input=""
skip_workflows=false
while (($#)); do
	case "$1" in
		--skip-workflows)
			skip_workflows=true
			shift
			;;
		-h | --help)
			usage
			exit 0
			;;
		-*)
			common::die "Unknown option: $1"
			;;
		*)
			[[ -z "$project_input" ]] || common::die "Only one project directory may be supplied"
			project_input=$1
			shift
			;;
	esac
done

project_dir=$(common::resolve_dir "${project_input:-.}")
errors=0
warnings=0

check_file() {
	local relative_path=$1
	if [[ -f "$project_dir/$relative_path" ]]; then
		common::success "$relative_path"
	else
		common::error "Missing required file: $relative_path"
		((errors += 1))
	fi
}

printf 'Repository check\nProject: %s\n\n' "$project_dir"

for required_file in README.md LICENSE .gitignore .gitattributes .editorconfig; do
	check_file "$required_file"
done

if grep -RInE '\{\{[A-Z][A-Z0-9_]*\}\}|\[INSERT [^]]+\]' \
	--include='*.md' --include='LICENSE*' \
	--exclude-dir=.git --exclude-dir=node_modules \
	"$project_dir" >/dev/null 2>&1; then
	common::error 'Unresolved template placeholders found in repository documentation.'
	grep -RInE '\{\{[A-Z][A-Z0-9_]*\}\}|\[INSERT [^]]+\]' \
		--include='*.md' --include='LICENSE*' \
		--exclude-dir=.git --exclude-dir=node_modules \
		"$project_dir" || true
	((errors += 1))
else
	common::success 'No unresolved documentation placeholders'
fi

shell_files=()
while IFS= read -r -d '' shell_file; do
	shell_files+=("$shell_file")
done < <(find "$project_dir" \
	-type d \( -name .git -o -name node_modules -o -name .venv -o -name venv \
	-o -name __pycache__ -o -name target -o -name dist -o -name build \) -prune \
	-o -type f -name '*.sh' -print0)

if ((${#shell_files[@]})); then
	syntax_failed=false
	for shell_file in "${shell_files[@]}"; do
		if ! bash -n "$shell_file"; then
			common::error "Shell syntax failed: ${shell_file#"$project_dir"/}"
			syntax_failed=true
		fi
	done
	if [[ "$syntax_failed" == true ]]; then
		((errors += 1))
	else
		common::success "Shell syntax (${#shell_files[@]} files)"
	fi
else
	common::info 'No shell scripts found.'
fi

if command -v shellcheck >/dev/null 2>&1 && ((${#shell_files[@]})); then
	if shellcheck -x "${shell_files[@]}"; then
		common::success 'ShellCheck'
	else
		common::error 'ShellCheck reported issues.'
		((errors += 1))
	fi
else
	common::warn 'ShellCheck unavailable; static shell analysis skipped.'
	((warnings += 1))
fi

if [[ -f "$project_dir/LICENSE" || -f "$project_dir/LICENSE.txt" ]]; then
	if "$SCRIPT_DIR/license-check.sh" "$project_dir"; then
		:
	else
		((errors += 1))
	fi
fi

if [[ -d "$project_dir/assets/brand" ]]; then
	if command -v python3 >/dev/null 2>&1; then
		if python3 - "$project_dir/assets/brand" <<'PYCODE'
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

brand_dir = Path(sys.argv[1])
files = sorted(brand_dir.glob("*.svg"))
if not files:
    raise SystemExit("No SVG files found in assets/brand")
for path in files:
    ET.parse(path)
    print(f"ok: {path.name}")
PYCODE
		then
			common::success 'SVG assets are well-formed XML'
		else
			common::error 'SVG validation failed.'
			((errors += 1))
		fi
	else
		common::warn 'Python 3 unavailable; SVG validation skipped.'
		((warnings += 1))
	fi
fi

if git -C "$project_dir" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
	if git -C "$project_dir" diff --check && git -C "$project_dir" diff --cached --check; then
		common::success 'Git whitespace checks'
	else
		common::error 'Git diff --check reported whitespace errors.'
		((errors += 1))
	fi
else
	common::warn 'Directory is not a Git worktree; Git diff checks skipped.'
	((warnings += 1))
fi

if [[ "$skip_workflows" != true && -d "$project_dir/.github/workflows" ]]; then
	if "$SCRIPT_DIR/workflow-check.sh" "$project_dir"; then
		:
	else
		((errors += 1))
	fi
fi

printf '\nRepository summary: %d error(s), %d warning(s).\n' "$errors" "$warnings"
((errors == 0))
