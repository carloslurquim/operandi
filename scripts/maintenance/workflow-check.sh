#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=./scripts/lib/common.sh
source "$SCRIPT_DIR/../lib/common.sh"

usage() {
	cat <<'EOF'
Usage: workflow-check.sh [PROJECT_DIR] [OPTIONS]

Options:
  --strict   Require actionlint (and a YAML validator) to be installed
  -h, --help Show this help

Uses actionlint and yamllint when available. Ruby's standard YAML parser is
used as a local fallback. Zizmor runs an offline security audit when installed.
No package is installed or downloaded.
EOF
}

project_input=""
strict=false
while (($#)); do
	case "$1" in
		--strict)
			strict=true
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
workflow_dir="$project_dir/.github/workflows"
if [[ ! -d "$workflow_dir" ]]; then
	common::info "No .github/workflows directory in $project_dir; nothing to validate."
	exit 0
fi

workflow_files=()
while IFS= read -r -d '' workflow_file; do
	workflow_files+=("$workflow_file")
done < <(find "$workflow_dir" -maxdepth 1 -type f \( -name '*.yml' -o -name '*.yaml' \) -print0 | sort -z)

if ((${#workflow_files[@]} == 0)); then
	common::info 'No workflow YAML files found.'
	exit 0
fi

has_actionlint=false
has_yamllint=false
has_ruby=false
command -v actionlint >/dev/null 2>&1 && has_actionlint=true
command -v yamllint >/dev/null 2>&1 && has_yamllint=true
command -v ruby >/dev/null 2>&1 && has_ruby=true

errors=0
warnings=0

if [[ "$has_actionlint" != true ]]; then
	if [[ "$strict" == true ]]; then
		common::error 'actionlint is required in strict mode but was not found.'
		((errors += 1))
	else
		common::warn 'actionlint not found; GitHub Actions expression and schema checks are unavailable.'
		((warnings += 1))
	fi
fi

for workflow_file in "${workflow_files[@]}"; do
	printf '\nChecking %s\n' "${workflow_file#"$project_dir"/}"
	file_failed=false
	parser_ran=false

	if [[ "$has_actionlint" == true ]]; then
		parser_ran=true
		if actionlint "$workflow_file"; then
			common::success 'actionlint passed'
		else
			common::error 'actionlint reported an error'
			file_failed=true
		fi
	fi

	if [[ "$has_yamllint" == true ]]; then
		parser_ran=true
		if yamllint -d relaxed "$workflow_file"; then
			common::success 'yamllint passed'
		else
			common::error 'yamllint reported an error'
			file_failed=true
		fi
	elif [[ "$has_ruby" == true && "$has_actionlint" != true ]]; then
		parser_ran=true
		if ruby -e 'require "yaml"; YAML.parse_file(ARGV.fetch(0))' "$workflow_file"; then
			common::success 'Ruby YAML parser passed'
		else
			common::error 'YAML syntax is invalid'
			file_failed=true
		fi
	fi

	if [[ "$parser_ran" != true ]]; then
		common::error 'No YAML validator found. Install actionlint, yamllint or Ruby.'
		file_failed=true
	fi

	if command -v zizmor >/dev/null 2>&1; then
		if zizmor --offline "$workflow_file"; then
			common::success 'zizmor security audit passed'
		else
			common::error 'zizmor reported a security finding'
			file_failed=true
		fi
	fi

	if [[ "$file_failed" == true ]]; then
		((errors += 1))
	else
		common::success 'Workflow passed available checks'
	fi
done

printf '\nWorkflow summary: %d checked, %d error(s), %d warning(s).\n' \
	"${#workflow_files[@]}" "$errors" "$warnings"

((errors == 0))
